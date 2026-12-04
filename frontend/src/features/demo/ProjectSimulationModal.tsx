import { useEffect, useRef, useState } from "react";
import {
  Activity,
  CheckCircle2,
  FileWarning,
  Lock,
  Play,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Unlock,
} from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";

interface SimulationStage {
  id: number;
  title: string;
  subtitle: string;
  actor: string;
  context: string;
  riskScore: number;
  trustScore: number;
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
  responseMode: "ORIGINAL" | "MODIFIED" | "DECOY" | "SANDBOX_BLOCKED" | "UNBLOCKED";
  containmentState: "NORMAL" | "SANDBOXED" | "BLOCKED";
  policy: string;
  filePreviewTitle: string;
  originalSnippet: string;
  deliveredSnippet: string;
  telemetryLog: string[];
}

const SIMULATION_STAGES: SimulationStage[] = [
  {
    id: 1,
    title: "1. Legitimate Access (ORIGINAL)",
    subtitle: "Trusted user, registered device, normal business hours",
    actor: "alice.finance · Finance",
    context: "Device: Corp-Laptop-01 · Location: Corporate-HQ · 10:15 AM",
    riskScore: 0.12,
    trustScore: 0.91,
    riskLevel: "LOW",
    responseMode: "ORIGINAL",
    containmentState: "NORMAL",
    policy: "LOW_RISK_ORIGINAL",
    filePreviewTitle: "q3-financial-report.csv",
    originalSnippet: "EMP-102,Sarah Connor,Finance,$92,000,sarah.connor@company.internal",
    deliveredSnippet: "EMP-102,Sarah Connor,Finance,$92,000,sarah.connor@company.internal",
    telemetryLog: [
      "INTERCEPTOR: Verified static RBAC permission for q3-financial-report.csv",
      "RISK_ENGINE: IsolationForest anomaly=0.08, time_dev=0.04 -> Risk=0.12 (LOW)",
      "DECISION: Served untouched ORIGINAL file. Audit chain updated.",
    ],
  },
  {
    id: 2,
    title: "2. Moderate Anomaly (MODIFIED · Realistic Perturbation)",
    subtitle: "Off-hours access subtly alters sensitive values with zero watermarks or [REDACTED] tags",
    actor: "bob.hr · Human Resources",
    context: "Device: Corp-Laptop-04 · Location: Corporate-HQ · 11:42 PM",
    riskScore: 0.54,
    trustScore: 0.68,
    riskLevel: "MEDIUM",
    responseMode: "MODIFIED",
    containmentState: "NORMAL",
    policy: "SENSITIVE_FIRST_ACCESS",
    filePreviewTitle: "q3-financial-report.csv (Modified)",
    originalSnippet: "EMP-102,Sarah Connor,Finance,$92,000,sarah.connor@company.internal",
    deliveredSnippet: "EMP-102,Sarah Connor,Finance,$81,400,m.vance48@company.internal",
    telemetryLog: [
      "RISK_ENGINE: Off-hours deviation detected -> Effective Risk=0.54 (MEDIUM)",
      "DECEPTION_ENGINE: Switched salary ($92,000 -> $81,400) & email in-place (no [REDACTED], no watermark)",
      "TRUST_ENGINE: Decayed bob.hr trust from 0.78 -> 0.68",
    ],
  },
  {
    id: 3,
    title: "3. High-Risk Threat -> Value-Switched Decoy & Sandbox Trap",
    subtitle: "Unrecognized VPN + burst access switches real values & isolates user",
    actor: "eve.contractor · External",
    context: "Device: Unknown-Linux-CLI · Location: Unrecognized-VPN · 8 req/min",
    riskScore: 0.89,
    trustScore: 0.24,
    riskLevel: "HIGH",
    responseMode: "DECOY",
    containmentState: "SANDBOXED",
    policy: "SENSITIVE_REPEATED_ACCESS",
    filePreviewTitle: "q3-financial-report.csv (Dynamic Decoy)",
    originalSnippet: "EMP-102,Sarah Connor,Finance,$92,000,sarah.connor@company.internal",
    deliveredSnippet: "EMP-102,Sarah Connor,Finance,$67,400,employee4812@example.invalid",
    telemetryLog: [
      "RISK_ENGINE: Burst velocity + unknown VPN -> Effective Risk=0.89 (HIGH)",
      "DECEPTION_ENGINE: Switched salary ($92,000 -> $67,400) & email with NO watermark",
      "SANDBOX_MANAGER: User transitioned to SANDBOXED Controlled Environment",
    ],
  },
  {
    id: 4,
    title: "4. Controlled Sandbox Monitoring & Immediate Auto-Block",
    subtitle: "Trapped user sees synthetic lures; accessing one triggers instant block",
    actor: "eve.contractor · SANDBOXED",
    context: "Sandbox Catalog: aws_prod_root_credentials.txt, vpn_master_keys.json",
    riskScore: 0.99,
    trustScore: 0.05,
    riskLevel: "HIGH",
    responseMode: "SANDBOX_BLOCKED",
    containmentState: "BLOCKED",
    policy: "CONTROLLED_SANDBOX_AUTO_BLOCK",
    filePreviewTitle: "aws_prod_root_credentials.txt (Trap Lure)",
    originalSnippet: "[Real protected files hidden while SANDBOXED]",
    deliveredSnippet: "HTTP 403 Forbidden — Account blocked pending administrator review.",
    telemetryLog: [
      "SANDBOX_ACTIVITY: SANDBOX_FILE_LISTING -> Returned 4 synthetic trap lures",
      "SANDBOX_ACTIVITY: Requested trap lure 'aws_prod_root_credentials.txt' (SUSPICIOUS)",
      "AUTO_BLOCK: Account set to BLOCKED, all active sessions revoked, SIEM alert dispatched",
    ],
  },
  {
    id: 5,
    title: "5. Admin Review & Unblock for Valid Access",
    subtitle: "Admin inspects sandbox telemetry, verifies identity, and restores access",
    actor: "admin · Step-Up MFA Verified",
    context: "Action: POST /users/{id}/unblock · Reason: Verified VPN travel ticket",
    riskScore: 0.15,
    trustScore: 0.75,
    riskLevel: "LOW",
    responseMode: "UNBLOCKED",
    containmentState: "NORMAL",
    policy: "ADMIN_UNBLOCK_RESTORED",
    filePreviewTitle: "Account Status Restored",
    originalSnippet: "account_status=BLOCKED, containment_state=BLOCKED",
    deliveredSnippet: "account_status=ACTIVE, containment_state=NORMAL, trust=0.75",
    telemetryLog: [
      "ADMIN_AUDIT: Reviewed sandbox_activity timeline & verified user identity",
      "UNBLOCK: Cleared BLOCKED state, reset trust baseline to 0.75",
      "AUDIT_CHAIN: Recorded USER_UNBLOCKED in tamper-evident HMAC log",
    ],
  },
];

export function ProjectSimulationModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    if (!open) {
      setIsPlaying(false);
      if (timerRef.current) window.clearTimeout(timerRef.current);
      return;
    }
    if (!isPlaying) return;

    if (activeIndex < SIMULATION_STAGES.length - 1) {
      timerRef.current = window.setTimeout(() => {
        setActiveIndex((prev) => prev + 1);
      }, 2200);
    } else {
      setIsPlaying(false);
    }

    return () => {
      if (timerRef.current) window.clearTimeout(timerRef.current);
    };
  }, [open, isPlaying, activeIndex]);

  const stage = SIMULATION_STAGES[activeIndex];

  function handleRunAll() {
    setActiveIndex(0);
    setIsPlaying(true);
  }

  return (
    <Modal open={open} onClose={onClose} title="ADCS End-to-End Live Pipeline & Sandbox Simulation">
      <div className="flex flex-col gap-4 max-h-[78vh] overflow-y-auto pr-1">
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] p-3">
          <div className="text-xs text-[color:var(--color-text-secondary)]">
            Demonstrates hardcoded access, watermark-free value switching, sandbox trapping, auto-block, and admin unblock.
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="primary" onClick={handleRunAll} disabled={isPlaying}>
              <Play size={13} /> {isPlaying ? "Simulating…" : "Run Full Simulation"}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setIsPlaying(false);
                setActiveIndex(0);
              }}
            >
              <RotateCcw size={13} /> Reset
            </Button>
          </div>
        </div>

        {/* Stage Selector Pills */}
        <div className="grid grid-cols-5 gap-1.5">
          {SIMULATION_STAGES.map((item, idx) => {
            const active = idx === activeIndex;
            const passed = idx < activeIndex;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setIsPlaying(false);
                  setActiveIndex(idx);
                }}
                className={`rounded-md border px-2 py-1.5 text-left text-[11px] font-semibold transition-all ${
                  active
                    ? "border-[color:var(--color-primary-500)] bg-[color:var(--color-primary-500)]/15 text-[color:var(--color-primary-400)]"
                    : passed
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : "border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] text-[color:var(--color-text-muted)]"
                }`}
              >
                Step {item.id}
              </button>
            );
          })}
        </div>

        {/* Active Stage Card */}
        <div className="rounded-xl border border-[color:var(--color-border-default)] bg-[color:var(--color-surface-2)] p-4 space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="flex items-center gap-2 text-sm font-bold text-[color:var(--color-text-primary)]">
                {stage.containmentState === "BLOCKED" ? (
                  <Lock size={15} className="text-red-400" />
                ) : stage.containmentState === "SANDBOXED" ? (
                  <ShieldAlert size={15} className="text-amber-400" />
                ) : stage.responseMode === "UNBLOCKED" ? (
                  <Unlock size={15} className="text-emerald-400" />
                ) : stage.responseMode === "MODIFIED" ? (
                  <FileWarning size={15} className="text-amber-400" />
                ) : (
                  <CheckCircle2 size={15} className="text-emerald-400" />
                )}
                {stage.title}
              </h3>
              <p className="mt-0.5 text-xs text-[color:var(--color-text-muted)]">{stage.subtitle}</p>
            </div>
            <div className="flex items-center gap-1.5">
              <Chip>{stage.responseMode}</Chip>
              <span
                className={`rounded px-2 py-0.5 text-[10px] font-bold border ${
                  stage.containmentState === "BLOCKED"
                    ? "border-red-500/40 bg-red-500/15 text-red-400"
                    : stage.containmentState === "SANDBOXED"
                      ? "border-amber-500/40 bg-amber-500/15 text-amber-400"
                      : "border-emerald-500/40 bg-emerald-500/15 text-emerald-400"
                }`}
              >
                {stage.containmentState}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
            <div className="rounded bg-[color:var(--color-surface-1)] p-2 border border-[color:var(--color-border-subtle)]">
              <div className="text-[10px] text-[color:var(--color-text-muted)]">Risk Score</div>
              <div className="font-mono font-bold text-[color:var(--color-text-primary)]">
                {stage.riskScore.toFixed(2)} ({stage.riskLevel})
              </div>
            </div>
            <div className="rounded bg-[color:var(--color-surface-1)] p-2 border border-[color:var(--color-border-subtle)]">
              <div className="text-[10px] text-[color:var(--color-text-muted)]">User Trust</div>
              <div className="font-mono font-bold text-[color:var(--color-text-primary)]">{stage.trustScore.toFixed(2)}</div>
            </div>
            <div className="col-span-2 rounded bg-[color:var(--color-surface-1)] p-2 border border-[color:var(--color-border-subtle)]">
              <div className="text-[10px] text-[color:var(--color-text-muted)]">Policy Triggered</div>
              <div className="font-mono text-[11px] font-semibold text-[color:var(--color-primary-400)]">{stage.policy}</div>
            </div>
          </div>

          <div className="text-xs text-[color:var(--color-text-secondary)]">
            <span className="font-semibold text-[color:var(--color-text-primary)]">{stage.actor}</span> · {stage.context}
          </div>

          {/* Original vs Delivered Comparison */}
          <div className="grid sm:grid-cols-2 gap-2 text-xs">
            <div className="rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-2.5">
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[color:var(--color-text-muted)]">
                Original Value
              </div>
              <code className="block break-all font-mono text-[11px] text-[color:var(--color-text-secondary)]">
                {stage.originalSnippet}
              </code>
            </div>
            <div className="rounded border border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-1)] p-2.5">
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[color:var(--color-primary-400)]">
                Delivered Output ({stage.filePreviewTitle})
              </div>
              <code className="block break-all font-mono text-[11px] text-[color:var(--color-text-primary)]">
                {stage.deliveredSnippet}
              </code>
            </div>
          </div>

          {/* Pipeline Trace Logs */}
          <div className="rounded border border-[color:var(--color-border-subtle)] bg-[#070b0f] p-2.5">
            <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[color:var(--color-text-muted)]">
              <Activity size={12} className="text-[color:var(--color-primary-400)]" /> Pipeline Execution Trace
            </div>
            <ul className="space-y-1 font-mono text-[11px] text-[color:var(--color-text-secondary)]">
              {stage.telemetryLog.map((line, i) => (
                <li key={i} className="flex items-start gap-1.5">
                  <ShieldCheck size={12} className="mt-0.5 shrink-0 text-[color:var(--color-primary-400)]" />
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </Modal>
  );
}

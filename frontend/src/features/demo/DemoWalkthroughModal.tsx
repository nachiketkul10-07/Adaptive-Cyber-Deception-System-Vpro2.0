import { useState } from "react";
import { Sparkles, CheckCircle2, AlertTriangle, ShieldAlert, FileText, ArrowRight, Play, RefreshCw } from "lucide-react";
import { Link } from "react-router-dom";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { fileAccessApi, traceApi } from "@/api/endpoints";
import { useAuth } from "@/app/AuthContext";
import type { FileAccessHeaders } from "@/types/api";

type ScenarioOutcome = {
  scenarioName: string;
  filename: string;
  headers: FileAccessHeaders;
  content: string;
  notes: string;
  traceMarker?: string;
};

export function DemoWalkthroughModal({ open, onClose, defaultUsername }: { open: boolean; onClose: () => void; defaultUsername?: string }) {
  const auth = useAuth();
  const username = defaultUsername ?? (auth?.session && auth.session.status === "authenticated" ? auth.session.user.username : "demo_user");
  const [activeTab, setActiveTab] = useState<"runner" | "guide">("runner");
  const [running, setRunning] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<ScenarioOutcome | null>(null);
  const [traceAlertResult, setTraceAlertResult] = useState<string | null>(null);

  async function runScenario(scenarioKey: "legit" | "modified" | "decoy") {
    setRunning(scenarioKey);
    setTraceAlertResult(null);
    try {
      if (scenarioKey === "legit") {
        const { blob, headers } = await fileAccessApi.request("demo.txt", username, "Office-Workstation-01");
        const text = await blob.text();
        setOutcome({
          scenarioName: "Scenario 1: Legitimate Authorized Access",
          filename: "demo.txt",
          headers,
          content: text,
          notes: "Low risk and high trust context. Genuine file content is returned untouched (ORIGINAL mode).",
        });
      } else if (scenarioKey === "modified") {
        const { blob, headers } = await fileAccessApi.request("synthetic-personnel-record.txt", username, "Corporate-Laptop-02");
        const text = await blob.text();
        const traceMatch = text.match(/\[ADCS-TRACE-[A-F0-9]+\]/i);
        setOutcome({
          scenarioName: "Scenario 2: First Sensitive Resource Access",
          filename: "synthetic-personnel-record.txt",
          headers,
          content: text,
          notes: "First access to a high-sensitivity resource triggers rule SENSITIVE_FIRST_ACCESS. Salary is masked and a unique cryptographic HMAC watermark is embedded.",
          traceMarker: traceMatch ? traceMatch[0] : (headers.traceId ? `[ADCS-TRACE-${headers.traceId}]` : undefined),
        });
      } else if (scenarioKey === "decoy") {
        // Trigger rapid access to escalate risk
        let lastBlob: Blob | null = null;
        let lastHeaders: FileAccessHeaders | null = null;
        for (let i = 0; i < 5; i++) {
          const res = await fileAccessApi.request("demo.txt", username, "Untrusted-VPN-Endpoint");
          lastBlob = res.blob;
          lastHeaders = res.headers;
        }
        if (lastBlob && lastHeaders) {
          const text = await lastBlob.text();
          const traceMatch = text.match(/\[ADCS-TRACE-[A-F0-9]+\]/i);
          setOutcome({
            scenarioName: "Scenario 3: Repeated Access Threat & Deception",
            filename: "demo.txt",
            headers: lastHeaders,
            content: text,
            notes: "Repeated access burst triggers security policy SENSITIVE_REPEATED_ACCESS. The system returns a synthetic DECOY with unique honeytokens to contain the attacker.",
            traceMarker: traceMatch ? traceMatch[0] : (lastHeaders.traceId ? `[ADCS-TRACE-${lastHeaders.traceId}]` : undefined),
          });
        }
      }
    } catch (err) {
      setOutcome({
        scenarioName: `Scenario Error`,
        filename: "error",
        headers: { riskScore: 0.9, effectiveRisk: 0.9, trust: 0.1, riskLevel: "HIGH", responseMode: "ORIGINAL" },
        content: err instanceof Error ? err.message : "Request failed",
        notes: "Error connecting to ADCS API.",
      });
    } finally {
      setRunning(null);
    }
  }

  async function testWatermarkDetection() {
    if (!outcome?.traceMarker) return;
    setRunning("trace");
    try {
      const res = await traceApi.check(outcome.traceMarker);
      if (res.detected) {
        setTraceAlertResult(`Watermark Detected! Alert created: ${res.message ?? "Watermark recorded in security alerts"}.`);
      } else {
        setTraceAlertResult("Trace marker submitted but no correlation found.");
      }
    } catch {
      setTraceAlertResult("Error submitting trace marker to detection endpoint.");
    } finally {
      setRunning(null);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="ADCS Guided Demo & Presentation Suite">
      <div className="flex flex-col gap-4 max-h-[75vh] overflow-y-auto pr-1">
        {/* Navigation Tabs */}
        <div className="flex border-b border-[color:var(--color-border-subtle)] text-xs font-semibold">
          <button
            onClick={() => setActiveTab("runner")}
            className={`pb-2.5 px-3 border-b-2 flex items-center gap-1.5 transition-colors ${
              activeTab === "runner"
                ? "border-[color:var(--color-primary-400)] text-[color:var(--color-primary-400)] font-bold"
                : "border-transparent text-[color:var(--color-text-muted)] hover:text-[color:var(--color-text-primary)]"
            }`}
          >
            <Play size={13} /> Live Scenario Simulator
          </button>
          <button
            onClick={() => setActiveTab("guide")}
            className={`pb-2.5 px-3 border-b-2 flex items-center gap-1.5 transition-colors ${
              activeTab === "guide"
                ? "border-[color:var(--color-primary-400)] text-[color:var(--color-primary-400)] font-bold"
                : "border-transparent text-[color:var(--color-text-muted)] hover:text-[color:var(--color-text-primary)]"
            }`}
          >
            <FileText size={13} /> Presenter Script & Architecture
          </button>
        </div>

        {activeTab === "runner" ? (
          <div className="flex flex-col gap-4">
            <p className="text-xs text-[color:var(--color-text-muted)]">
              Trigger real-time adaptive access decisions against the live ADCS backend pipeline. Watch the system evaluate risk, calculate trust, and dynamically choose between <strong>ORIGINAL</strong>, <strong>MODIFIED</strong>, and <strong>DECOY</strong> responses.
            </p>

            {/* Scenario Buttons */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <button
                type="button"
                disabled={Boolean(running)}
                onClick={() => void runScenario("legit")}
                className="flex flex-col items-start p-3 rounded-lg border border-[color:var(--color-success-500)]/30 bg-[color:var(--color-success-500)]/5 hover:bg-[color:var(--color-success-500)]/15 text-left transition-all group disabled:opacity-50"
              >
                <div className="flex items-center gap-1.5 text-xs font-bold text-[color:var(--color-success-400)] mb-1">
                  <CheckCircle2 size={14} /> 1. Legitimate Access
                </div>
                <span className="text-[11px] text-[color:var(--color-text-muted)]">Returns genuine file (ORIGINAL mode)</span>
              </button>

              <button
                type="button"
                disabled={Boolean(running)}
                onClick={() => void runScenario("modified")}
                className="flex flex-col items-start p-3 rounded-lg border border-[color:var(--color-warning-500)]/30 bg-[color:var(--color-warning-500)]/5 hover:bg-[color:var(--color-warning-500)]/15 text-left transition-all group disabled:opacity-50"
              >
                <div className="flex items-center gap-1.5 text-xs font-bold text-[color:var(--color-warning-400)] mb-1">
                  <AlertTriangle size={14} /> 2. Sensitive Redaction
                </div>
                <span className="text-[11px] text-[color:var(--color-text-muted)]">Redacts data & embeds watermark (MODIFIED)</span>
              </button>

              <button
                type="button"
                disabled={Boolean(running)}
                onClick={() => void runScenario("decoy")}
                className="flex flex-col items-start p-3 rounded-lg border border-[color:var(--color-critical-500)]/30 bg-[color:var(--color-critical-500)]/5 hover:bg-[color:var(--color-critical-500)]/15 text-left transition-all group disabled:opacity-50"
              >
                <div className="flex items-center gap-1.5 text-xs font-bold text-[color:var(--color-critical-400)] mb-1">
                  <ShieldAlert size={14} /> 3. Deception & Decoy
                </div>
                <span className="text-[11px] text-[color:var(--color-text-muted)]">Generates honeytoken trap (DECOY mode)</span>
              </button>
            </div>

            {running && (
              <div className="flex items-center justify-center gap-2 py-6 text-xs text-[color:var(--color-primary-400)]">
                <RefreshCw size={14} className="animate-spin" /> Evaluating risk and generating adaptive response…
              </div>
            )}

            {/* Live Result View */}
            {outcome && !running && (
              <div className="flex flex-col gap-3 rounded-xl border border-[color:var(--color-border-default)] bg-[color:var(--color-surface-2)] p-4">
                <div className="flex items-center justify-between border-b border-[color:var(--color-border-subtle)] pb-2.5">
                  <span className="text-xs font-bold text-[color:var(--color-text-primary)]">{outcome.scenarioName}</span>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] text-[color:var(--color-text-muted)] font-mono">{outcome.filename}</span>
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-bold font-mono ${
                        outcome.headers.responseMode === "ORIGINAL"
                          ? "bg-[color:var(--color-success-500)]/20 text-[color:var(--color-success-400)] border border-[color:var(--color-success-500)]/40"
                          : outcome.headers.responseMode === "MODIFIED"
                          ? "bg-[color:var(--color-warning-500)]/20 text-[color:var(--color-warning-400)] border border-[color:var(--color-warning-500)]/40"
                          : "bg-[color:var(--color-critical-500)]/20 text-[color:var(--color-critical-400)] border border-[color:var(--color-critical-500)]/40 shadow-[var(--shadow-glow-critical)]"
                      }`}
                    >
                      {outcome.headers.responseMode}
                    </span>
                  </div>
                </div>

                {/* Metrics Grid */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="p-2 rounded bg-[color:var(--color-surface-3)]">
                    <span className="block text-[10px] text-[color:var(--color-text-muted)]">Risk Level</span>
                    <span className="font-bold text-[color:var(--color-text-primary)] font-mono">{outcome.headers.riskLevel ?? "LOW"}</span>
                  </div>
                  <div className="p-2 rounded bg-[color:var(--color-surface-3)]">
                    <span className="block text-[10px] text-[color:var(--color-text-muted)]">Risk Score</span>
                    <span className="font-bold text-[color:var(--color-text-primary)] font-mono">{outcome.headers.riskScore?.toFixed(2) ?? "0.15"}</span>
                  </div>
                  <div className="p-2 rounded bg-[color:var(--color-surface-3)]">
                    <span className="block text-[10px] text-[color:var(--color-text-muted)]">Trust Score</span>
                    <span className="font-bold text-[color:var(--color-text-primary)] font-mono">{outcome.headers.trust?.toFixed(2) ?? "0.95"}</span>
                  </div>
                  <div className="p-2 rounded bg-[color:var(--color-surface-3)]">
                    <span className="block text-[10px] text-[color:var(--color-text-muted)]">Decision Engine</span>
                    <span className="font-bold text-[color:var(--color-text-primary)] font-mono">{outcome.headers.responseMode}</span>
                  </div>
                </div>

                <p className="text-xs text-[color:var(--color-text-secondary)] italic">{outcome.notes}</p>

                {/* Returned File Content Box */}
                <div>
                  <span className="text-[10px] uppercase font-bold text-[color:var(--color-text-muted)] block mb-1">
                    Returned File Content (Client View)
                  </span>
                  <pre className="max-h-36 overflow-y-auto rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-2.5 font-mono text-[11px] text-[color:var(--color-text-primary)] whitespace-pre-wrap">
                    {outcome.content}
                  </pre>
                </div>

                {/* Trace Detection Button if Watermark is present */}
                {outcome.traceMarker && (
                  <div className="mt-1 pt-2 border-t border-[color:var(--color-border-subtle)] flex flex-col gap-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-[color:var(--color-warning-400)] font-semibold flex items-center gap-1.5">
                        <Sparkles size={13} /> Embedded Watermark Detected
                      </span>
                      <Button size="sm" variant="secondary" onClick={() => void testWatermarkDetection()} disabled={running === "trace"}>
                        Simulate Leak Detection in SOC
                      </Button>
                    </div>
                    {traceAlertResult && (
                      <p className="text-xs text-[color:var(--color-critical-400)] font-semibold">{traceAlertResult}</p>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          /* Presenter Script & Architecture Guide */
          <div className="flex flex-col gap-4 text-xs text-[color:var(--color-text-secondary)] leading-relaxed">
            <div className="p-3 rounded-lg border border-[color:var(--color-primary-500)]/30 bg-[color:var(--color-primary-500)]/5">
              <h4 className="font-bold text-xs text-[color:var(--color-primary-400)] mb-1">How to Present ADCS to an Evaluator / Professor</h4>
              <p className="text-[11px] text-[color:var(--color-text-muted)]">
                ADCS is an <strong>Adaptive Cyber Deception System</strong>. Follow these 4 talking points during your presentation:
              </p>
            </div>

            <div className="space-y-3">
              <div>
                <h5 className="font-bold text-[color:var(--color-text-primary)]">1. The Problem with Static Access Controls</h5>
                <p>Traditional firewalls and Access Control Lists (ACLs) only verify permissions once. If an attacker steals legitimate credentials, static controls cannot detect the theft or protect sensitive files.</p>
              </div>

              <div>
                <h5 className="font-bold text-[color:var(--color-text-primary)]">2. The ADCS Core Architecture (The 9-Stage Pipeline)</h5>
                <p>ADCS intercepts protected file access at the API layer. Every request passes through: Identity &rarr; Feature Collection &rarr; Behavioral Anomaly Scoring &rarr; Trust Continuous Verification &rarr; Policy Decision Engine &rarr; Format Deception Engine.</p>
              </div>

              <div>
                <h5 className="font-bold text-[color:var(--color-text-primary)]">3. The Three Dynamic Response Modes</h5>
                <ul className="list-disc pl-4 space-y-1 mt-1">
                  <li><strong className="text-[color:var(--color-success-400)]">ORIGINAL:</strong> Normal user access; legitimate work continues with 0 disruption.</li>
                  <li><strong className="text-[color:var(--color-warning-400)]">MODIFIED:</strong> First-time access to sensitive data; masks high-risk values and embeds a cryptographic watermark trace.</li>
                  <li><strong className="text-[color:var(--color-critical-400)]">DECOY:</strong> Anomalous or repeated access burst; dynamically generates believable honeytoken files to misdirect attackers without exposing real assets.</li>
                </ul>
              </div>

              <div>
                <h5 className="font-bold text-[color:var(--color-text-primary)]">4. Key Screens to Show During Demo</h5>
                <div className="grid grid-cols-2 gap-2 mt-2">
                  <Link to="/admin/files" onClick={onClose} className="p-2 rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] hover:border-[color:var(--color-primary-400)] flex items-center justify-between">
                    <span className="font-semibold text-[color:var(--color-text-primary)]">Protected Files</span>
                    <ArrowRight size={12} />
                  </Link>
                  <Link to="/admin/logs" onClick={onClose} className="p-2 rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] hover:border-[color:var(--color-primary-400)] flex items-center justify-between">
                    <span className="font-semibold text-[color:var(--color-text-primary)]">Access Logs & Traces</span>
                    <ArrowRight size={12} />
                  </Link>
                  <Link to="/admin/alerts" onClick={onClose} className="p-2 rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] hover:border-[color:var(--color-primary-400)] flex items-center justify-between">
                    <span className="font-semibold text-[color:var(--color-text-primary)]">SOC Security Alerts</span>
                    <ArrowRight size={12} />
                  </Link>
                  <Link to="/admin/audit" onClick={onClose} className="p-2 rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] hover:border-[color:var(--color-primary-400)] flex items-center justify-between">
                    <span className="font-semibold text-[color:var(--color-text-primary)]">HMAC Audit Chain</span>
                    <ArrowRight size={12} />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}

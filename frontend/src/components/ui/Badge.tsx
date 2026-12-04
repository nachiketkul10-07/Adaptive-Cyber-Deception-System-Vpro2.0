import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

type Tone = "neutral" | "info" | "success" | "warning" | "critical";

const toneClasses: Record<Tone, string> = {
  neutral: "bg-[color:var(--color-surface-3)] text-[color:var(--color-text-secondary)] border-[color:var(--color-border-default)]",
  info: "bg-[#123a52] text-[color:var(--color-info-400)] border-[#1f5a80]",
  success: "bg-[#0f3a30] text-[color:var(--color-success-400)] border-[#1a5c4a]",
  warning: "bg-[#3d2f10] text-[color:var(--color-secondary-400)] border-[#5c4a1a]",
  critical: "bg-[#3d1414] text-[color:var(--color-critical-400)] border-[#5c1f1f]",
};

function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span
      className={cn(
        "cyber-badge inline-flex items-center rounded-[var(--radius-sm)] border px-2 py-0.5 text-xs font-medium capitalize",
        tone === "critical" && "cyber-badge-critical",
        toneClasses[tone],
      )}
    >
      {children}
    </span>
  );
}

/** Generic neutral-toned chip for plain labels (role, file type, etc). */
export function Chip({ children }: { children: ReactNode }) {
  return <Badge tone="neutral">{children}</Badge>;
}

const riskTone: Record<string, Tone> = { LOW: "success", MEDIUM: "warning", HIGH: "critical" };
export function RiskBadge({ level }: { level: string }) {
  return <Badge tone={riskTone[level] ?? "neutral"}>{level.toLowerCase()}</Badge>;
}

const severityTone: Record<string, Tone> = { LOW: "info", MEDIUM: "warning", HIGH: "critical" };
export function SeverityBadge({ severity }: { severity: string }) {
  return <Badge tone={severityTone[severity] ?? "neutral"}>{severity.toLowerCase()}</Badge>;
}

const statusTone: Record<string, Tone> = {
  OPEN: "critical",
  INVESTIGATING: "warning",
  RESOLVED: "success",
  DISMISSED: "neutral",
  ORIGINAL: "success",
  MODIFIED: "warning",
  DECOY: "critical",
};
export function StatusBadge({ status }: { status: string }) {
  return <Badge tone={statusTone[status] ?? "neutral"}>{status.toLowerCase()}</Badge>;
}

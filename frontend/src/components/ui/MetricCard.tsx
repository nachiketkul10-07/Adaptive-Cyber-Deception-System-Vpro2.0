import type { LucideIcon } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { cn } from "@/lib/cn";

type Tone = "primary" | "secondary" | "critical" | "success";

const iconTone: Record<Tone, string> = {
  primary: "border border-[color:var(--color-primary-500)]/30 bg-[color:var(--color-primary-500)]/10 text-[color:var(--color-primary-400)] shadow-[var(--shadow-glow-primary)]",
  secondary: "border border-[color:var(--color-secondary-500)]/30 bg-[color:var(--color-secondary-500)]/10 text-[color:var(--color-secondary-400)] shadow-[var(--shadow-glow-secondary)]",
  critical: "border border-[color:var(--color-critical-500)]/30 bg-[color:var(--color-critical-500)]/10 text-[color:var(--color-critical-400)] shadow-[var(--shadow-glow-critical)]",
  success: "border border-[color:var(--color-success-400)]/30 bg-[color:var(--color-success-400)]/10 text-[color:var(--color-success-400)]",
};

interface MetricCardProps {
  label: string;
  value: string | number;
  icon: LucideIcon;
  tone?: Tone;
  hint?: string;
  trend?: {
    value: string;
    positive?: boolean;
  };
}

export function MetricCard({ label, value, icon: Icon, tone = "primary", hint, trend }: MetricCardProps) {
  return (
    <Card className="relative overflow-hidden p-5 transition-all duration-200 hover:border-[color:var(--color-border-accent)]">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs font-medium uppercase tracking-wider text-[color:var(--color-text-muted)]">{label}</p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)] font-mono">{value}</p>
          {(hint || trend) && (
            <div className="mt-2 flex items-center gap-2 text-xs">
              {trend && (
                <span
                  className={cn(
                    "inline-flex items-center font-mono font-semibold text-[11px]",
                    trend.positive ? "text-[color:var(--color-primary-400)]" : "text-[color:var(--color-critical-400)]"
                  )}
                >
                  {trend.positive ? "↑" : "↓"} {trend.value}
                </span>
              )}
              {hint && <span className="truncate text-[color:var(--color-text-muted)]">{hint}</span>}
            </div>
          )}
        </div>
        <div className={cn("flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition-transform duration-200 hover:scale-105", iconTone[tone])}>
          <Icon size={20} />
        </div>
      </div>
    </Card>
  );
}

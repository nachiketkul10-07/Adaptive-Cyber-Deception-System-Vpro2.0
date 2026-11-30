import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { AlertTriangle, Inbox, Loader2, ShieldAlert, ShieldOff, TimerOff, WifiOff } from "lucide-react";
import { Button } from "@/components/ui/Button";
import type { ApiErrorKind } from "@/lib/apiError";

function StateShell({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-[var(--radius-lg)] border border-dashed border-[color:var(--color-border-default)] px-6 py-12 text-center">
      <Icon size={28} className="text-[color:var(--color-text-muted)]" />
      <p className="text-sm font-medium text-[color:var(--color-text-primary)]">{title}</p>
      {description && <p className="max-w-sm text-sm text-[color:var(--color-text-muted)]">{description}</p>}
      {action}
    </div>
  );
}

export function EmptyState({ icon = Inbox, title = "No data available", description }: { icon?: LucideIcon; title?: string; description?: string }) {
  return <StateShell icon={icon} title={title} description={description} />;
}

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-12 text-sm text-[color:var(--color-text-muted)]">
      <Loader2 size={16} className="animate-spin" aria-hidden />
      <span>{label}</span>
    </div>
  );
}

const errorCopy: Record<ApiErrorKind, { icon: LucideIcon; title: string; description: string }> = {
  network: { icon: WifiOff, title: "Can't reach ADCS", description: "Check your connection and try again." },
  unauthorized: { icon: TimerOff, title: "Session expired", description: "Sign in again to continue." },
  forbidden: { icon: ShieldOff, title: "Access denied", description: "Your role doesn't permit viewing this." },
  "not-found": { icon: Inbox, title: "Not found", description: "That resource no longer exists." },
  validation: { icon: AlertTriangle, title: "Request rejected", description: "The server rejected this request." },
  server: { icon: ShieldAlert, title: "Server error", description: "ADCS ran into a problem. Try again shortly." },
  unknown: { icon: AlertTriangle, title: "Something went wrong", description: "Please try again." },
};

export function ErrorState({ kind = "unknown", message, onRetry }: { kind?: ApiErrorKind; message?: string; onRetry?: () => void }) {
  const copy = errorCopy[kind];
  return (
    <StateShell
      icon={copy.icon}
      title={copy.title}
      description={message ?? copy.description}
      action={
        onRetry && (
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Retry
          </Button>
        )
      }
    />
  );
}

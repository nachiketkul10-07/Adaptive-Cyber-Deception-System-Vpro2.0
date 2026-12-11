import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Clock, ShieldAlert, X } from "lucide-react";
import { timedFileRequestsApi } from "@/api/endpoints";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";
import { formatCountdown } from "@/features/files/useFileAccessRequest";

export function AdminPendingRequestsPanel() {
  const queryClient = useQueryClient();
  const [tickNow, setTickNow] = useState(() => Date.now());

  const { data } = useQuery({
    queryKey: ["file-requests", "pending"],
    queryFn: () => timedFileRequestsApi.pending(),
    refetchInterval: 3000,
  });

  const pending = data?.requests ?? [];

  useEffect(() => {
    if (pending.length === 0) return;
    const id = window.setInterval(() => setTickNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [pending.length]);

  const decide = useMutation({
    mutationFn: async ({ uuid, action }: { uuid: string; action: "approve" | "deny" }) =>
      action === "approve" ? timedFileRequestsApi.approve(uuid) : timedFileRequestsApi.deny(uuid),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["file-requests", "pending"] });
    },
  });

  if (pending.length === 0) return null;

  return (
    <Card className="mb-5 border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-1)] p-4 sm:p-5">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Clock size={16} className="text-amber-400" />
          <h3 className="text-sm font-semibold text-[color:var(--color-text-primary)]">
            Pending File Access Approvals ({pending.length})
          </h3>
        </div>
        <span className="text-xs text-[color:var(--color-text-muted)]">
          Unanswered requests resolve automatically via ADCS Risk &amp; Deception Engine when timer expires
        </span>
      </div>

      <div className="space-y-2.5">
        {pending.map((req) => {
          const expMs = Date.parse(req.expires_at);
          const remaining = Number.isFinite(expMs)
            ? Math.max(0, Math.ceil((expMs - tickNow) / 1000))
            : req.remaining_seconds;
          return (
            <div
              key={req.request_uuid}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-0)]/70 p-3 text-xs"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-[color:var(--color-text-primary)]">{req.username}</span>
                  <span className="text-[color:var(--color-text-muted)]">({req.user_department})</span>
                  <span>→</span>
                  <span className="font-mono font-semibold text-[color:var(--color-primary-400)]">{req.filename}</span>
                  <span className="text-[color:var(--color-text-muted)]">[{req.file_department}]</span>
                  {req.cross_department && (
                    <span className="inline-flex items-center gap-1 rounded border border-red-500/40 bg-red-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-red-300">
                      <ShieldAlert size={11} /> CROSS-DEPT HIGH RISK
                    </span>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-[color:var(--color-text-muted)]">
                  <span>Timer: <strong className="text-amber-300">{formatCountdown(remaining)}</strong></span>
                  {req.effective_risk !== undefined && (
                    <span>Effective Risk: <strong className={req.effective_risk >= 0.7 ? "text-red-400" : "text-teal-300"}>{req.effective_risk.toFixed(2)}</strong></span>
                  )}
                  {req.trust_score !== undefined && (
                    <span>Trust: <strong>{req.trust_score.toFixed(2)}</strong></span>
                  )}
                  <Chip>{req.request_uuid}</Chip>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="primary"
                  disabled={decide.isPending}
                  onClick={() => decide.mutate({ uuid: req.request_uuid, action: "approve" })}
                >
                  <Check size={13} /> Approve
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  disabled={decide.isPending}
                  onClick={() => decide.mutate({ uuid: req.request_uuid, action: "deny" })}
                >
                  <X size={13} /> Deny
                </Button>
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Clock, ShieldAlert, ShieldCheck, Trash2, X } from "lucide-react";
import { filesApi, preApprovalsApi, timedFileRequestsApi, usersApi } from "@/api/endpoints";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";
import { Input, Select } from "@/components/ui/FormField";
import { formatCountdown } from "@/features/files/useFileAccessRequest";

export function AdminPendingRequestsPanel() {
  const queryClient = useQueryClient();
  const [tickNow, setTickNow] = useState(() => Date.now());
  const [targetUser, setTargetUser] = useState("");
  const [targetFile, setTargetFile] = useState("");
  const [preNote, setPreNote] = useState("");
  const [preMsg, setPreMsg] = useState<string | null>(null);

  const { data } = useQuery({
    queryKey: ["file-requests", "pending"],
    queryFn: () => timedFileRequestsApi.pending(),
    refetchInterval: 3000,
  });

  const preQuery = useQuery({
    queryKey: ["file-pre-approvals"],
    queryFn: () => preApprovalsApi.list(),
    refetchInterval: 5000,
  });

  const usersQuery = useQuery({
    queryKey: ["users"],
    queryFn: () => usersApi.list(),
  });

  const filesQuery = useQuery({
    queryKey: ["files"],
    queryFn: () => filesApi.list(),
  });

  const pending = data?.requests ?? [];
  const preApprovals = preQuery.data?.pre_approvals ?? [];
  const selectableUsers = (usersQuery.data?.users ?? []).filter((u) => u.role !== "ADMIN");
  const selectableFiles = filesQuery.data?.files ?? [];

  useEffect(() => {
    if (!targetUser && selectableUsers.length > 0) setTargetUser(selectableUsers[0].username);
  }, [targetUser, selectableUsers]);

  useEffect(() => {
    if (!targetFile && selectableFiles.length > 0) setTargetFile(selectableFiles[0].filename);
  }, [targetFile, selectableFiles]);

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

  const createPreApproval = useMutation({
    mutationFn: () => preApprovalsApi.create({ username: targetUser, filename: targetFile, note: preNote.trim() || undefined }),
    onSuccess: (created) => {
      setPreNote("");
      setPreMsg(`Granted 1-time pre-approval (${created.pre_approval_uuid}) for ${created.username} -> ${created.filename}.`);
      void queryClient.invalidateQueries({ queryKey: ["file-pre-approvals"] });
    },
    onError: (err) => {
      setPreMsg(err instanceof Error ? err.message : "Could not create pre-approval.");
    },
  });

  const revokePreApproval = useMutation({
    mutationFn: (uuid: string) => preApprovalsApi.revoke(uuid),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["file-pre-approvals"] });
    },
  });

  return (
    <div className="mb-5 space-y-4">
      <Card className="border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-1)] p-4 sm:p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldCheck size={16} className="text-[color:var(--color-primary-400)]" />
            <h3 className="text-sm font-semibold text-[color:var(--color-text-primary)]">
              One-Time File Pre-Approvals
            </h3>
          </div>
          <span className="text-xs text-[color:var(--color-text-muted)]">
            Pre-approve a specific file for a specific user once; after download, normal approval resumes.
          </span>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-4">
          <Select value={targetUser} onChange={(e) => setTargetUser(e.target.value)} aria-label="Select user for pre-approval">
            {selectableUsers.map((u) => (
              <option key={u.username} value={u.username}>
                {u.username} ({u.department})
              </option>
            ))}
          </Select>
          <Select value={targetFile} onChange={(e) => setTargetFile(e.target.value)} aria-label="Select file for pre-approval">
            {selectableFiles.map((f) => (
              <option key={f.filename} value={f.filename}>
                {f.filename} ({f.owner_department})
              </option>
            ))}
          </Select>
          <Input
            value={preNote}
            onChange={(e) => setPreNote(e.target.value)}
            placeholder="Optional note (e.g. Q4 audit)"
          />
          <Button
            size="sm"
            disabled={!targetUser || !targetFile || createPreApproval.isPending}
            onClick={() => {
              setPreMsg(null);
              createPreApproval.mutate();
            }}
          >
            <ShieldCheck size={14} /> {createPreApproval.isPending ? "Granting…" : "Pre-Approve (1-Time)"}
          </Button>
        </div>

        {preMsg && <p className="mt-2 text-xs text-[color:var(--color-primary-400)]">{preMsg}</p>}

        {preApprovals.length > 0 && (
          <div className="mt-3 max-h-40 overflow-auto rounded-lg border border-[color:var(--color-border-subtle)]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[color:var(--color-surface-0)] text-[color:var(--color-text-muted)]">
                <tr>
                  <th className="px-3 py-1.5">User</th>
                  <th className="px-3 py-1.5">File</th>
                  <th className="px-3 py-1.5">Status</th>
                  <th className="px-3 py-1.5">Note</th>
                  <th className="px-3 py-1.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[color:var(--color-border-subtle)]">
                {preApprovals.slice(0, 10).map((p) => (
                  <tr key={p.pre_approval_uuid}>
                    <td className="px-3 py-1.5 font-mono">{p.username}</td>
                    <td className="px-3 py-1.5 font-mono text-[color:var(--color-primary-400)]">{p.filename}</td>
                    <td className="px-3 py-1.5">
                      <Chip>{p.status}</Chip>
                    </td>
                    <td className="px-3 py-1.5 text-[color:var(--color-text-muted)]">{p.note || "—"}</td>
                    <td className="px-3 py-1.5 text-right">
                      {p.status === "ACTIVE" && (
                        <Button
                          size="sm"
                          variant="danger"
                          disabled={revokePreApproval.isPending}
                          onClick={() => revokePreApproval.mutate(p.pre_approval_uuid)}
                        >
                          <Trash2 size={12} /> Revoke
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {pending.length > 0 && (
        <Card className="border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-1)] p-4 sm:p-5">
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
      )}
    </div>
  );
}

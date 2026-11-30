import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Select } from "@/components/ui/FormField";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { SeverityBadge, StatusBadge } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useAlerts } from "@/features/alerts/useAlerts";
import { alertsApi } from "@/api/endpoints";
import { useClientTable } from "@/lib/useClientTable";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { AlertStatus, SecurityAlert } from "@/types/api";

const transitions: Record<AlertStatus, AlertStatus | null> = {
  OPEN: "INVESTIGATING",
  INVESTIGATING: "RESOLVED",
  RESOLVED: null,
  DISMISSED: null,
};

export function AlertsView({ canTransition = false }: { canTransition?: boolean }) {
  const { data, isLoading, isError, error, refetch } = useAlerts();
  const queryClient = useQueryClient();
  const [severity, setSeverity] = useState("ALL");
  const [selected, setSelected] = useState<SecurityAlert | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const historyQuery = useQuery({
    queryKey: ["alert-history", selected?.id],
    queryFn: () => alertsApi.history(selected!.id),
    enabled: selected !== null,
  });

  const mutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: AlertStatus }) => alertsApi.updateStatus(id, status),
    onSuccess: (updated, variables) => {
      setActionError(null);
      setSelected((current) => current?.id === updated.id ? { ...current, ...updated } : current);
      void queryClient.invalidateQueries({ queryKey: ["alerts"] });
      void queryClient.invalidateQueries({ queryKey: ["alert-history", variables.id] });
    },
    onError: (err) => {
      setActionError(
        err instanceof ApiError && err.kind === "network"
          ? "Updating alert status isn't supported by the backend yet."
          : "Could not update alert status.",
      );
    },
  });

  const alerts = useMemo(() => {
    const all = data?.alerts ?? [];
    return severity === "ALL" ? all : all.filter((a) => a.severity === severity);
  }, [data, severity]);

  const table = useClientTable(alerts, (row, q) => row.username.toLowerCase().includes(q) || row.original_filename.toLowerCase().includes(q));

  const columns: Column<SecurityAlert>[] = [
    { key: "time", header: "Detected", render: (r) => formatTimestamp(r.detected_at) },
    { key: "severity", header: "Severity", render: (r) => <SeverityBadge severity={r.severity} /> },
    { key: "type", header: "Type", render: (r) => r.alert_type },
    { key: "user", header: "User", render: (r) => r.username },
    { key: "file", header: "Resource / signal", render: (r) => r.alert_type === "SUSPICIOUS_LOGIN_LOCATION" ? "Unverified login-location change" : r.original_filename },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
  ];

  if (isLoading) return <LoadingState label="Loading alerts…" />;
  if (isError) {
    return <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />;
  }

  return (
    <Card className="p-4 sm:p-5">
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <SearchInput value={table.query} onChange={table.setQuery} placeholder="Search user or file…" />
        <Select value={severity} onChange={(e) => setSeverity(e.target.value)} className="w-full sm:w-40" aria-label="Filter by severity">
          <option value="ALL">All severities</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </Select>
      </div>

      {table.total === 0 ? (
        <EmptyState description="No alerts recorded yet." />
      ) : (
        <>
          <DataTable columns={columns} rows={table.rows} getRowKey={(r) => r.id} onRowClick={setSelected} />
          <Pagination page={table.page} totalPages={table.totalPages} onChange={table.setPage} />
        </>
      )}

      <Modal open={!!selected} onClose={() => setSelected(null)} title="Alert detail">
        {selected && (
          <div className="flex flex-col gap-4">
            {selected.alert_type === "SUSPICIOUS_LOGIN_LOCATION" && <p role="note" className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-[color:var(--color-text-secondary)]">
              This signal compares consented, browser-reported locations. Coordinates may be inaccurate or spoofed; this alert does not establish a person’s actual location. Review with independent evidence before acting.
            </p>}
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-[color:var(--color-text-muted)]">Alert type</dt>
              <dd>{selected.alert_type}</dd>
              <dt className="text-[color:var(--color-text-muted)]">Severity</dt>
              <dd><SeverityBadge severity={selected.severity} /></dd>
              <dt className="text-[color:var(--color-text-muted)]">User</dt>
              <dd>{selected.username}</dd>
              <dt className="text-[color:var(--color-text-muted)]">{selected.alert_type === "SUSPICIOUS_LOGIN_LOCATION" ? "Prior signal" : "Original file"}</dt>
              <dd>{selected.original_filename}</dd>
              <dt className="text-[color:var(--color-text-muted)]">{selected.alert_type === "SUSPICIOUS_LOGIN_LOCATION" ? "Review reason" : "Generated file"}</dt>
              <dd>{selected.generated_filename}</dd>
              <dt className="text-[color:var(--color-text-muted)]">Trace ID</dt>
              <dd className="font-mono text-xs">{selected.trace_id}</dd>
              <dt className="text-[color:var(--color-text-muted)]">Detected</dt>
              <dd>{formatTimestamp(selected.detected_at)}</dd>
              <dt className="text-[color:var(--color-text-muted)]">Status</dt>
              <dd><StatusBadge status={selected.status} /></dd>
            </dl>
            <section aria-label="Status history" className="border-t border-[color:var(--color-border-subtle)] pt-3">
              <h3 className="mb-2 text-sm font-semibold">Status history</h3>
              {historyQuery.isLoading && <p className="text-sm text-[color:var(--color-text-muted)]">Loading history…</p>}
              {historyQuery.isError && <p role="alert" className="text-sm text-[color:var(--color-critical-400)]">Status history could not be verified.</p>}
              {historyQuery.data?.integrity_verified && historyQuery.data.history.length === 0 && (
                <p className="text-sm text-[color:var(--color-text-muted)]">No status changes recorded.</p>
              )}
              {historyQuery.data?.integrity_verified && historyQuery.data.history.length > 0 && (
                <ol className="flex flex-col gap-2 text-sm">
                  {historyQuery.data.history.map((entry) => (
                    <li key={entry.audit_id} className="rounded-md border border-[color:var(--color-border-subtle)] p-2">
                      <p>{entry.detail}</p>
                      <p className="mt-1 text-xs text-[color:var(--color-text-muted)]">
                        {entry.actor} · {formatTimestamp(entry.timestamp)}
                      </p>
                    </li>
                  ))}
                </ol>
              )}
            </section>
            {canTransition && transitions[selected.status] && (
              <div className="flex flex-col gap-2 border-t border-[color:var(--color-border-subtle)] pt-3">
                {actionError && <p className="text-xs text-[color:var(--color-critical-400)]">{actionError}</p>}
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={mutation.isPending}
                  onClick={() => mutation.mutate({ id: selected.id, status: transitions[selected.status]! })}
                >
                  Mark as {transitions[selected.status]!.toLowerCase()}
                </Button>
              </div>
            )}
          </div>
        )}
      </Modal>
    </Card>
  );
}

import { useState } from "react";
import { Info } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Modal } from "@/components/ui/Modal";
import { StatusBadge, SeverityBadge } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useAlerts } from "@/features/alerts/useAlerts";
import { useClientTable } from "@/lib/useClientTable";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { SecurityAlert } from "@/types/api";

export function DeceptionView() {
  const { data, isLoading, isError, error, refetch } = useAlerts();
  const [selected, setSelected] = useState<SecurityAlert | null>(null);
  const table = useClientTable(data?.alerts ?? [], (row, q) => row.trace_id.toLowerCase().includes(q) || row.username.toLowerCase().includes(q));

  const columns: Column<SecurityAlert>[] = [
    { key: "time", header: "Detected", render: (r) => formatTimestamp(r.detected_at) },
    { key: "trace", header: "Trace ID", render: (r) => <span className="font-mono text-xs">{r.trace_id}</span> },
    { key: "user", header: "User", render: (r) => r.username },
    { key: "original", header: "Original file", render: (r) => r.original_filename },
    { key: "generated", header: "Generated file", render: (r) => r.generated_filename },
    { key: "severity", header: "Severity", render: (r) => <SeverityBadge severity={r.severity} /> },
    { key: "status", header: "Investigation", render: (r) => <StatusBadge status={r.status} /> },
  ];

  if (isLoading) return <LoadingState label="Loading deception activity…" />;
  if (isError) {
    return <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />;
  }

  return (
    <div className="flex flex-col gap-4">
      <Card className="flex items-start gap-3 border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-2)] p-4 text-sm text-[color:var(--color-text-secondary)]">
        <Info size={16} className="mt-0.5 shrink-0 text-[color:var(--color-primary-500)]" />
        <p>
          ADCS uses on-demand deception — there is no permanent decoy inventory. This view shows real trace events logged during active cyber deception monitoring.
        </p>
      </Card>

      <Card className="p-4 sm:p-5">
        <div className="mb-4">
          <SearchInput value={table.query} onChange={table.setQuery} placeholder="Search trace ID or user…" />
        </div>
        {table.total === 0 ? (
          <EmptyState description="No trace or deception events recorded yet." />
        ) : (
          <>
            <DataTable columns={columns} rows={table.rows} getRowKey={(r) => r.id} onRowClick={setSelected} />
            <Pagination page={table.page} totalPages={table.totalPages} onChange={table.setPage} />
          </>
        )}
      </Card>

      <Modal open={!!selected} onClose={() => setSelected(null)} title="Trace detail">
        {selected && (
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
            <dt className="text-[color:var(--color-text-muted)]">Trace ID</dt>
            <dd className="font-mono text-xs">{selected.trace_id}</dd>
            <dt className="text-[color:var(--color-text-muted)]">User</dt>
            <dd>{selected.username}</dd>
            <dt className="text-[color:var(--color-text-muted)]">Original file</dt>
            <dd>{selected.original_filename}</dd>
            <dt className="text-[color:var(--color-text-muted)]">Generated file</dt>
            <dd>{selected.generated_filename}</dd>
            <dt className="text-[color:var(--color-text-muted)]">Detected</dt>
            <dd>{formatTimestamp(selected.detected_at)}</dd>
            <dt className="text-[color:var(--color-text-muted)]">Investigation status</dt>
            <dd><StatusBadge status={selected.status} /></dd>
          </dl>
        )}
      </Modal>
    </div>
  );
}

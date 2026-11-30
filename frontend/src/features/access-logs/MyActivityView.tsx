import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { StatusBadge } from "@/components/ui/Badge";
import { useAccessEvents } from "@/features/access-logs/useAccessEvents";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { AccessEvent } from "@/types/api";

const columns: Column<AccessEvent>[] = [
  { key: "time", header: "Time", render: (r) => formatTimestamp(r.timestamp) },
  { key: "file", header: "File", render: (r) => r.filename },
  { key: "outcome", header: "Outcome", render: (r) => r.outcome ?? "Request completed" },
  { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status ?? "COMPLETED"} /> },
  { key: "request", header: "Request reference", render: (r) => <span className="font-mono text-xs">{r.request_id ?? "—"}</span> },
];

export function MyActivityView() {
  const { data, isLoading, isError, error, refetch } = useAccessEvents();
  const own = data?.events ?? [];

  if (isLoading) return <LoadingState label="Loading your activity…" />;
  if (isError) {
    return <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />;
  }

  return (
    <Card className="p-4 sm:p-5">
      {own.length === 0 ? (
        <EmptyState description="No activity recorded yet." />
      ) : (
        <DataTable columns={columns} rows={own} getRowKey={(r) => r.id ?? r.request_id ?? `${r.filename}-${r.timestamp}`} />
      )}
    </Card>
  );
}

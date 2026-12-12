import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { Pagination } from "@/components/ui/SearchInput";
import { auditLogApi } from "@/api/endpoints";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { AuditEntry } from "@/types/api";

export default function AuditLogPage() {
  const [page, setPage] = useState(1);
  const limit = 20;
  const offset = (page - 1) * limit;

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["audit-log", page],
    queryFn: () => auditLogApi.list(limit, offset),
    staleTime: 2_000,
    refetchInterval: 4_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
  });

  const columns: Column<AuditEntry>[] = [
    { key: "time", header: "Timestamp", render: (r) => formatTimestamp(r.timestamp) },
    { key: "actor", header: "Actor", render: (r) => <span className="font-mono text-xs">{r.actor}</span> },
    { key: "action", header: "Action", render: (r) => <span className="font-medium text-xs text-[color:var(--color-primary-400)]">{r.action}</span> },
    { key: "target", header: "Target", render: (r) => r.target || "—" },
    { key: "detail", header: "Detail", render: (r) => <span className="text-xs text-[color:var(--color-text-secondary)]">{r.detail || "—"}</span> },
    { key: "status", header: "Status", render: (r) => (
      <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${r.status === "SUCCESS" ? "bg-[color:var(--color-success-900)] text-[color:var(--color-success-300)]" : "bg-[color:var(--color-critical-900)] text-[color:var(--color-critical-300)]"}`}>
        {r.status}
      </span>
    ) },
  ];

  if (isLoading) return <LoadingState label="Loading audit trail…" />;
  if (isError) {
    return <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />;
  }

  const entries = data?.audit_log ?? [];
  const total = data?.count ?? 0;
  const totalPages = Math.ceil(total / limit) || 1;
  const integrity = data?.integrity;
  const hasUnanchoredHistory = integrity?.anchor?.endsWith("UNANCHORED") ?? false;

  return (
    <>
      <PageHeader title="Audit Log" description="System-level security and administrative audit trail" />
      <Card className={`mb-4 p-4 text-sm ${!integrity?.valid ? "border border-[color:var(--color-critical-500)]" : hasUnanchoredHistory ? "border border-[color:var(--color-warning-500)]" : "border border-[color:var(--color-success-500)]"}`}>
        {!integrity?.valid ? (
          <p role="alert">Audit integrity could not be verified. Stop treating this history as trustworthy and investigate the database and key.</p>
        ) : hasUnanchoredHistory ? (
          <p role="status">The chain verifies from its adoption checkpoint. Earlier audit history was not independently authenticated before adoption.</p>
        ) : (
          <p role="status">Audit chain and keyed tail checkpoint are valid ({integrity.checked} records checked).</p>
        )}
      </Card>
      <Card className="p-4 sm:p-5">
        {entries.length === 0 ? (
          <EmptyState
            title="No security events yet"
            description="Authentication, administrative, and security events will appear here as they occur."
          />
        ) : (
          <>
            <DataTable columns={columns} rows={entries} getRowKey={(r) => r.id} />
            <Pagination page={page} totalPages={totalPages} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}

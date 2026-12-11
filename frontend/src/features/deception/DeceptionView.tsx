import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileSearch, Info, ShieldAlert } from "lucide-react";
import { sandboxApi, traceApi } from "@/api/endpoints";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { Chip, StatusBadge, SeverityBadge } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useAlerts } from "@/features/alerts/useAlerts";
import { useClientTable } from "@/lib/useClientTable";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { SandboxActivityEntry, SecurityAlert } from "@/types/api";

export function DeceptionView() {
  const [tab, setTab] = useState<"traces" | "sandbox">("traces");
  const { data, isLoading, isError, error, refetch } = useAlerts();
  const sandboxQuery = useQuery({
    queryKey: ["sandbox-activity"],
    queryFn: () => sandboxApi.activity(),
    refetchInterval: 10_000,
  });
  const [selected, setSelected] = useState<SecurityAlert | null>(null);
  const [traceCheckResult, setTraceCheckResult] = useState<string | null>(null);

  async function handleInspectLeakedFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setTraceCheckResult("Scanning file metadata & invisible trace markers…");
    try {
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let binary = "";
      for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
      const res = await traceApi.checkFile(file.name, btoa(binary));
      if (res.detected && res.alerts?.length) {
        const hit = res.alerts[0] as unknown as { trace_id: string; username: string; original_filename: string; response_mode?: string };
        setTraceCheckResult(`MATCH FOUND: Trace ${hit.trace_id} → User "${hit.username}" (File: ${hit.original_filename}, Mode: ${hit.response_mode ?? "TRACED"})`);
      } else {
        setTraceCheckResult(res.message ?? "No registered ADCS trace ID found in this file.");
      }
    } catch (err) {
      setTraceCheckResult(err instanceof ApiError ? err.message : "Failed to inspect file.");
    }
  }
  const table = useClientTable(data?.alerts ?? [], (row, q) => row.trace_id.toLowerCase().includes(q) || row.username.toLowerCase().includes(q));
  const sandboxTable = useClientTable(
    sandboxQuery.data?.activity ?? [],
    (row, q) =>
      row.username.toLowerCase().includes(q) ||
      row.event_type.toLowerCase().includes(q) ||
      (row.target_resource ?? "").toLowerCase().includes(q),
  );

  const columns: Column<SecurityAlert>[] = [
    { key: "time", header: "Detected", render: (r) => formatTimestamp(r.detected_at) },
    { key: "trace", header: "Trace ID", render: (r) => <span className="font-mono text-xs">{r.trace_id}</span> },
    { key: "user", header: "User", render: (r) => r.username },
    { key: "original", header: "Original file", render: (r) => r.original_filename },
    { key: "generated", header: "Generated file", render: (r) => r.generated_filename },
    { key: "severity", header: "Severity", render: (r) => <SeverityBadge severity={r.severity} /> },
    { key: "status", header: "Investigation", render: (r) => <StatusBadge status={r.status} /> },
  ];

  const sandboxColumns: Column<SandboxActivityEntry>[] = [
    { key: "time", header: "Time", render: (r) => formatTimestamp(r.created_at) },
    { key: "user", header: "User", render: (r) => <span className="font-semibold">{r.username}</span> },
    { key: "event", header: "Event", render: (r) => <Chip>{r.event_type}</Chip> },
    { key: "target", header: "Target", render: (r) => <span className="font-mono text-xs">{r.target_resource ?? "—"}</span> },
    { key: "detail", header: "Monitored Activity", render: (r) => <span className="text-xs text-[color:var(--color-text-secondary)]">{r.detail ?? "—"}</span> },
    { key: "severity", header: "Severity", render: (r) => <SeverityBadge severity={r.severity} /> },
    {
      key: "suspicious",
      header: "Verdict",
      render: (r) =>
        r.suspicious ? (
          <span className="inline-flex items-center gap-1 rounded bg-red-500/15 px-2 py-0.5 text-xs font-semibold text-red-400 border border-red-500/30">
            BLOCKED
          </span>
        ) : (
          <span className="text-xs text-[color:var(--color-text-muted)]">Monitored</span>
        ),
    },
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
          ADCS uses on-demand deception and a Controlled Sandbox Environment. Trapped users receive synthetic lure files while every action is monitored; suspicious behavior triggers immediate account blocking.
        </p>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-2">
          <Button size="sm" variant={tab === "traces" ? "primary" : "secondary"} onClick={() => setTab("traces")}>
            Deception Traces ({data?.alerts.length ?? 0})
          </Button>
          <Button size="sm" variant={tab === "sandbox" ? "primary" : "secondary"} onClick={() => setTab("sandbox")}>
            <ShieldAlert size={14} /> Controlled Sandbox Activity ({sandboxQuery.data?.activity.length ?? 0})
          </Button>
        </div>
        <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[color:var(--color-primary-500)]/40 bg-[color:var(--color-primary-500)]/10 px-3 py-1.5 text-xs font-semibold text-[color:var(--color-primary-400)] hover:bg-[color:var(--color-primary-500)]/20">
          <FileSearch size={14} />
          <span>Inspect Leaked File (Metadata Trace)</span>
          <input type="file" className="hidden" onChange={(e) => void handleInspectLeakedFile(e)} />
        </label>
      </div>
      {traceCheckResult && (
        <Card className="border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-1)] p-3 text-xs font-mono text-teal-300">
          {traceCheckResult}
        </Card>
      )}

      {tab === "traces" ? (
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
      ) : (
        <Card className="p-4 sm:p-5">
          <div className="mb-4">
            <SearchInput value={sandboxTable.query} onChange={sandboxTable.setQuery} placeholder="Search user, event type, or trap file…" />
          </div>
          {sandboxQuery.isLoading ? (
            <LoadingState label="Loading controlled sandbox telemetry…" />
          ) : sandboxTable.total === 0 ? (
            <EmptyState description="No controlled sandbox activity recorded yet." />
          ) : (
            <>
              <DataTable columns={sandboxColumns} rows={sandboxTable.rows} getRowKey={(r) => r.id} />
              <Pagination page={sandboxTable.page} totalPages={sandboxTable.totalPages} onChange={sandboxTable.setPage} />
            </>
          )}
        </Card>
      )}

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

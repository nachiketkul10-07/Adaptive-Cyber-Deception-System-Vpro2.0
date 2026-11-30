import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ScrollText } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Modal } from "@/components/ui/Modal";
import { RiskBadge, StatusBadge } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useAccessEvents } from "@/features/access-logs/useAccessEvents";
import { useFeedback } from "@/features/access-logs/useFeedback";
import { feedbackApi } from "@/api/endpoints";
import { useClientTable } from "@/lib/useClientTable";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { AccessEvent } from "@/types/api";

const FEATURE_LABELS: Record<string, string> = {
  time_deviation: "Time deviation",
  device_consistency: "Device inconsistency",
  access_frequency: "Recent access frequency",
  file_sensitivity: "Resource sensitivity",
  location_consistency: "Location inconsistency",
  anomaly_score: "Behavioral anomaly",
};

export function AccessLogsView({ allowFeedback = false }: { allowFeedback?: boolean }) {
  const queryClient = useQueryClient();
  const { data, isLoading, isError, error, refetch } = useAccessEvents();
  const feedbackQuery = useFeedback(allowFeedback);
  const [riskFilter, setRiskFilter] = useState("ALL");
  const [selected, setSelected] = useState<AccessEvent | null>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);
  const [feedbackError, setFeedbackError] = useState<string | null>(null);
  const feedbackMutation = useMutation({
    mutationFn: feedbackApi.submit,
    onSuccess: async (result) => {
      setFeedbackError(null);
      setFeedbackMessage(`Assessment recorded. Trust changed from ${result.feedback.old_trust.toFixed(2)} to ${result.feedback.new_trust.toFixed(2)}.`);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["feedback"] }),
        queryClient.invalidateQueries({ queryKey: ["access-events"] }),
      ]);
    },
    onError: (cause) => {
      setFeedbackMessage(null);
      setFeedbackError(cause instanceof ApiError ? cause.message : "Could not record the analyst assessment.");
    },
  });

  const events = useMemo(() => {
    const all = data?.events ?? [];
    return riskFilter === "ALL" ? all : all.filter((e) => e.risk_level === riskFilter);
  }, [data, riskFilter]);

  const table = useClientTable(events, (row, q) => (row.username ?? "").toLowerCase().includes(q) || row.filename.toLowerCase().includes(q));

  const columns: Column<AccessEvent>[] = [
    { key: "timestamp", header: "Timestamp", render: (r) => <span className="font-mono text-xs text-[color:var(--color-text-secondary)]">{formatTimestamp(r.timestamp)}</span> },
    { key: "user", header: "User Account", render: (r) => <span className="font-semibold text-[color:var(--color-text-primary)]">{r.username ?? "—"}</span> },
    { key: "file", header: "Target File", render: (r) => <span className="font-medium text-[color:var(--color-text-primary)]">{r.filename}</span> },
    { key: "risk", header: "Risk Level", render: (r) => <RiskBadge level={r.risk_level ?? "UNKNOWN"} /> },
    { key: "score", header: "Risk Score", render: (r) => <span className="font-mono text-xs font-bold">{r.risk_score?.toFixed(2) ?? "—"}</span> },
    { key: "response", header: "System Response", render: (r) => (r.response_mode ? <StatusBadge status={r.response_mode} /> : <span className="text-xs text-[color:var(--color-text-muted)]">—</span>) },
  ];

  return (
    <div className="flex flex-col gap-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[color:var(--color-border-subtle)] pb-4">
        <div>
          <div className="flex items-center gap-2">
            <ScrollText size={22} className="text-[color:var(--color-primary-400)]" />
            <h1 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">Access Telemetry & Audit Logs</h1>
          </div>
          <p className="text-xs text-[color:var(--color-text-muted)] mt-1">Real-time audit log of file access events and adaptive security decisions.</p>
        </div>
      </div>

      <Card className="p-5">
        {isLoading ? (
          <LoadingState label="Loading access logs…" />
        ) : isError ? (
          <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />
        ) : (
          <>
            <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="w-full sm:w-72">
                <SearchInput value={table.query} onChange={table.setQuery} placeholder="Search username or file…" />
              </div>
              <div className="flex items-center gap-2">
                <label htmlFor="risk-filter" className="text-xs text-[color:var(--color-text-muted)]">Filter Risk:</label>
                <select
                  id="risk-filter"
                  value={riskFilter}
                  onChange={(e) => setRiskFilter(e.target.value)}
                  className="rounded-[var(--radius-md)] border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] px-3 py-1.5 text-xs text-[color:var(--color-text-primary)] focus:border-[color:var(--color-border-accent)] focus:outline-none"
                  aria-label="Filter by risk level"
                >
                  <option value="ALL">All Risk Levels</option>
                  <option value="LOW">Low</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High</option>
                </select>
              </div>
            </div>

            {table.total === 0 ? (
              <EmptyState description="No access events match your criteria." />
            ) : (
              <>
                <DataTable columns={columns} rows={table.rows} getRowKey={(r) => `${r.username}-${r.filename}-${r.timestamp}`} onRowClick={setSelected} />
                <div className="mt-4 flex flex-col sm:flex-row items-center justify-between gap-3">
                  <span className="text-xs text-[color:var(--color-text-muted)]">
                    Showing {table.rows.length} of {table.total} log events
                  </span>
                  <Pagination page={table.page} totalPages={table.totalPages} onChange={table.setPage} />
                </div>
              </>
            )}
          </>
        )}

        <Modal open={!!selected} onClose={() => setSelected(null)} title="Event Telemetry Inspection">
          {selected && (
            <div className="flex flex-col gap-4">
              <div className="grid grid-cols-2 gap-4 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4 text-xs font-mono">
                <div>
                  <span className="block text-[10px] text-[color:var(--color-text-muted)] uppercase">User</span>
                  <span className="font-bold text-[color:var(--color-text-primary)]">{selected.username ?? "—"}</span>
                </div>
                <div>
                  <span className="block text-[10px] text-[color:var(--color-text-muted)] uppercase">Target File</span>
                  <span className="font-bold text-[color:var(--color-text-primary)]">{selected.filename}</span>
                </div>
                <div>
                  <span className="block text-[10px] text-[color:var(--color-text-muted)] uppercase">Device ID</span>
                  <span>{selected.device ?? "—"}</span>
                </div>
                <div>
                  <span className="block text-[10px] text-[color:var(--color-text-muted)] uppercase">Timestamp</span>
                  <span>{formatTimestamp(selected.timestamp)}</span>
                </div>
                <div>
                  <span className="block text-[10px] text-[color:var(--color-text-muted)] uppercase">Risk Score / Level</span>
                  <div className="mt-1 flex items-center gap-2">
                    <RiskBadge level={selected.risk_level ?? "UNKNOWN"} />
                    <span className="font-bold text-[color:var(--color-text-primary)]">{selected.risk_score?.toFixed(2) ?? "—"}</span>
                  </div>
                </div>
                <div>
                  <span className="block text-[10px] text-[color:var(--color-text-muted)] uppercase">Applied Response</span>
                  <div className="mt-1">
                    <StatusBadge status={selected.response_mode ?? "ORIGINAL"} />
                  </div>
                </div>
              </div>
              <section className="rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[color:var(--color-text-primary)]">Decision Feature Evidence</h3>
                {selected.feature_snapshot?.scores ? (
                  <>
                    <p className="mt-1 text-[11px] text-[color:var(--color-text-muted)]">
                      History: {selected.feature_snapshot.history_count ?? "—"} prior events · First access to resource: {selected.feature_snapshot.first_access_to_resource ? "Yes" : "No"}
                    </p>
                    <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {Object.entries(FEATURE_LABELS).map(([key, label]) => {
                        const score = selected.feature_snapshot?.scores?.[key];
                        const available = selected.feature_snapshot?.availability?.[key];
                        return (
                          <div key={key} className="flex items-center justify-between gap-3 rounded border border-[color:var(--color-border-subtle)] px-3 py-2 text-xs">
                            <span className="text-[color:var(--color-text-secondary)]">{label}</span>
                            <span className="font-mono text-[color:var(--color-text-primary)]">
                              {score === undefined ? "—" : score.toFixed(2)} · {available === undefined ? "Not recorded" : available ? "Available" : "Unavailable"}
                            </span>
                          </div>
                        );
                      })}
                    </div>
                    {selected.feature_snapshot?.context && (
                      <div className="mt-3 rounded border border-[color:var(--color-border-subtle)] px-3 py-2 text-xs">
                        <h4 className="font-semibold text-[color:var(--color-text-primary)]">Trusted time context</h4>
                        <p className="mt-1 text-[color:var(--color-text-secondary)]">
                          Zone: {selected.feature_snapshot.context.timezone_name ?? "Not mapped"} · Source: {selected.feature_snapshot.context.timezone_source ?? "Not recorded"} · Local hour: {selected.feature_snapshot.context.local_hour?.toFixed(2) ?? "—"}
                        </p>
                      </div>
                    )}
                    {selected.feature_snapshot?.model && (
                      <div className="mt-3 rounded border border-[color:var(--color-border-subtle)] px-3 py-2 text-xs">
                        <h4 className="font-semibold text-[color:var(--color-text-primary)]">Behavioral model provenance</h4>
                        <p className="mt-1 text-[color:var(--color-text-secondary)]">
                          {selected.feature_snapshot.model.algorithm ?? "Model"} · {selected.feature_snapshot.model.status ?? "Unknown status"} · {selected.feature_snapshot.model.trained_event_count ?? 0} trained of {selected.feature_snapshot.model.eligible_event_count ?? 0} eligible events
                        </p>
                        {selected.feature_snapshot.model.status === "TRAINED_STALE" && (
                          <p className="mt-1 text-[color:var(--color-text-muted)]">This score used the prior baseline while the configured refresh interval was pending.</p>
                        )}
                        {selected.feature_snapshot.model.status === "UNAVAILABLE" && (
                          <p className="mt-1 text-[color:var(--color-text-muted)]">The anomaly score is neutral because a usable model was unavailable.</p>
                        )}
                        {selected.feature_snapshot.model.model_version && (
                          <p className="mt-1 break-all font-mono text-[10px] text-[color:var(--color-text-muted)]" title={selected.feature_snapshot.model.model_version}>
                            Version: {selected.feature_snapshot.model.model_version}
                          </p>
                        )}
                        {selected.feature_snapshot.model.feature_schema && (
                          <p className="mt-1 text-[color:var(--color-text-muted)]">
                            Inputs: {selected.feature_snapshot.model.feature_schema.join(", ")}
                          </p>
                        )}
                      </div>
                    )}
                  </>
                ) : (
                  <p className="mt-2 text-xs text-[color:var(--color-text-muted)]">Feature evidence was not recorded for this historical event.</p>
                )}
              </section>
              {allowFeedback && (
                <section className="rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[color:var(--color-text-primary)]">Analyst assessment</h3>
                  <p className="mt-1 text-xs text-[color:var(--color-text-muted)]">
                    Assess this access event using reviewed evidence. A MODIFIED or DECOY response alone is not evidence of malicious behavior. Each event accepts one manual assessment.
                  </p>
                  {feedbackQuery.isLoading ? (
                    <p className="mt-3 text-xs text-[color:var(--color-text-muted)]">Loading assessment history…</p>
                  ) : feedbackQuery.isError ? (
                    <div className="mt-3 flex items-center gap-3 text-xs text-[color:var(--color-critical-400)]">
                      <span>Assessment history is unavailable; new assessments are disabled.</span>
                      <Button size="sm" variant="secondary" onClick={() => void feedbackQuery.refetch()}>Retry</Button>
                    </div>
                  ) : (
                    <>
                      <div className="mt-3 flex flex-col gap-2">
                        {(feedbackQuery.data?.feedback ?? []).filter((item) => item.event_id === selected.id).map((item) => (
                          <div key={item.id} className="rounded border border-[color:var(--color-border-subtle)] px-3 py-2 text-xs">
                            <span className="font-semibold text-[color:var(--color-text-primary)]">{item.feedback_type.replaceAll("_", " ")}</span>
                            <span className="ml-2 text-[color:var(--color-text-muted)]">{formatTimestamp(item.created_at)}</span>
                            {item.details && <p className="mt-1 text-[color:var(--color-text-secondary)]">{item.details}</p>}
                          </div>
                        ))}
                        {(feedbackQuery.data?.feedback ?? []).filter((item) => item.event_id === selected.id).length === 0 && (
                          <p className="text-xs text-[color:var(--color-text-muted)]">No feedback has been recorded for this event.</p>
                        )}
                      </div>
                      {(() => {
                        const hasAssessment = (feedbackQuery.data?.feedback ?? []).some(
                          (item) => item.event_id === selected.id && ["MANUAL_NORMAL", "MANUAL_SUSPICIOUS"].includes(item.feedback_type),
                        );
                        return selected.id !== undefined && selected.username && !hasAssessment ? (
                          <div className="mt-3 flex flex-wrap gap-2">
                            <Button
                              size="sm"
                              variant="danger"
                              disabled={feedbackMutation.isPending}
                              onClick={() => feedbackMutation.mutate({ event_id: selected.id!, username: selected.username!, feedback_type: "MANUAL_SUSPICIOUS", trace_id: selected.trace_id, details: "Analyst assessment submitted from Access Logs." })}
                            >Mark suspicious</Button>
                            <Button
                              size="sm"
                              variant="secondary"
                              disabled={feedbackMutation.isPending}
                              onClick={() => feedbackMutation.mutate({ event_id: selected.id!, username: selected.username!, feedback_type: "MANUAL_NORMAL", trace_id: selected.trace_id, details: "Analyst assessment submitted from Access Logs." })}
                            >Mark benign</Button>
                          </div>
                        ) : null;
                      })()}
                      {feedbackMessage && <p role="status" className="mt-3 text-xs text-[color:var(--color-success-400)]">{feedbackMessage}</p>}
                      {feedbackError && <p role="alert" className="mt-3 text-xs text-[color:var(--color-critical-400)]">{feedbackError}</p>}
                    </>
                  )}
                </section>
              )}
            </div>
          )}
        </Modal>
      </Card>
    </div>
  );
}

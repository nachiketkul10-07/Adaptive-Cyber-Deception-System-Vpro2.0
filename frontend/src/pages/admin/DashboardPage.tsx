import { useMemo } from "react";
import { Link } from "react-router-dom";
import { Activity, AlertTriangle, FileLock2, Gauge, Users, Settings } from "lucide-react";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SeverityBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useAccessEvents } from "@/features/access-logs/useAccessEvents";
import { useAlerts } from "@/features/alerts/useAlerts";
import { useUsers } from "@/features/users/useUsers";
import { useFiles } from "@/features/files/useFiles";
import { dailyRiskTrend, responseDistribution } from "@/features/access-logs/derive";
import { DonutMetricChart, AreaTrendChart } from "@/components/charts";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { SecurityAlert } from "@/types/api";
import { getDashboardDataStatus } from "./dashboardStatus";

const RESPONSE_COLOR: Record<string, string> = {
  ORIGINAL: "var(--color-success-500)",
  MODIFIED: "var(--color-secondary-500)",
  DECOY: "var(--color-critical-500)",
  DENIED: "var(--color-critical-600)",
  unrecorded: "var(--color-border-strong)",
};

const RESPONSE_DESCRIPTIONS: Record<string, string> = {
  ORIGINAL: "Delivered original file directly without deception",
  MODIFIED: "Masked sensitive fields with cryptographic trace watermark",
  DECOY: "Synthetic honeytoken response served to contain adversary",
  DENIED: "Policy denied access to resource",
  unrecorded: "Pre-decision or unrecorded access request",
};

const alertColumns: Column<SecurityAlert>[] = [
  { key: "time", header: "Detected", render: (r) => <span className="font-mono text-xs">{formatTimestamp(r.detected_at)}</span> },
  { key: "severity", header: "Severity", render: (r) => <SeverityBadge severity={r.severity} /> },
  { key: "user", header: "User", render: (r) => <span className="font-medium">{r.username}</span> },
  { key: "file", header: "Target File", render: (r) => r.original_filename },
];

export default function AdminDashboardPage() {
  const events = useAccessEvents();
  const alerts = useAlerts();
  const users = useUsers();
  const files = useFiles();

  const eventList = events.data?.events ?? [];
  const totalEvents = eventList.length;

  const responseDistRaw = useMemo(() => responseDistribution(eventList), [eventList]);

  const donutData = useMemo(() => {
    return [
      { key: "ORIGINAL", label: "Original", value: responseDistRaw.ORIGINAL, color: RESPONSE_COLOR.ORIGINAL, description: RESPONSE_DESCRIPTIONS.ORIGINAL },
      { key: "MODIFIED", label: "Modified", value: responseDistRaw.MODIFIED, color: RESPONSE_COLOR.MODIFIED, description: RESPONSE_DESCRIPTIONS.MODIFIED },
      { key: "DECOY", label: "Decoy", value: responseDistRaw.DECOY, color: RESPONSE_COLOR.DECOY, description: RESPONSE_DESCRIPTIONS.DECOY },
    ].filter((item) => totalEvents === 0 || item.value > 0);
  }, [responseDistRaw, totalEvents]);

  const trend = useMemo(() => (events.data ? dailyRiskTrend(eventList) : []), [events.data, eventList]);
  const openAlerts = alerts.data?.alerts.filter((a) => a.status === "OPEN").length ?? 0;
  const recentAlerts = alerts.data?.alerts.slice(0, 5) ?? [];
  const dataStatus = getDashboardDataStatus([users, files, events, alerts]);
  const dataStatusClass = dataStatus === "LIVE DATA"
    ? "border-[color:var(--color-success-500)]/30 bg-[color:var(--color-success-500)]/10 text-[color:var(--color-success-400)]"
    : dataStatus === "DATA DEGRADED"
      ? "border-[color:var(--color-critical-500)]/30 bg-[color:var(--color-critical-500)]/10 text-[color:var(--color-critical-400)]"
      : "border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] text-[color:var(--color-text-muted)]";

  const deceptionCount = responseDistRaw.DECOY + responseDistRaw.MODIFIED;
  const containmentPercent = totalEvents > 0 ? Math.round((deceptionCount / totalEvents) * 100) : 0;

  return (
    <div className="flex flex-col gap-6">
      {/* Title & Status Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[color:var(--color-border-subtle)] pb-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">Administrator Overview</h1>
            <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${dataStatusClass}`} aria-label="Dashboard data status">
              <Activity size={13} /> {dataStatus}
            </span>
          </div>
          <p className="text-xs text-[color:var(--color-text-muted)] mt-1">Full system management, file access policies, user roles, and security audit logs.</p>
        </div>
        <div className="flex items-center gap-2">
          <Link to="/admin/settings">
            <Button variant="secondary" size="sm" className="gap-2 text-xs">
              <Settings size={14} /> System Settings
            </Button>
          </Link>
        </div>
      </div>

      {/* 4 Stat Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Total Users" value={users.data?.count ?? "—"} icon={Users} tone="success" hint="Active platform identities" />
        <MetricCard label="Protected Files" value={files.data?.count ?? "—"} icon={FileLock2} tone="secondary" hint="Repository assets" />
        <MetricCard label="Access Requests" value={events.isError ? "—" : (events.data?.count ?? 0)} icon={Gauge} tone="primary" hint="Lifetime access telemetry" />
        <MetricCard label="Open Alerts" value={openAlerts} icon={AlertTriangle} tone="critical" hint="High risk security events" />
      </div>

      {/* Grid: 2-col Trend + Decisions Donut */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>System Request Telemetry</CardTitle>
            <span className="text-xs text-[color:var(--color-text-muted)] font-mono">Real Activity</span>
          </CardHeader>
          <CardBody>
            {events.isLoading ? (
              <LoadingState />
            ) : events.isError ? (
              <ErrorState kind={events.error instanceof ApiError ? events.error.kind : "unknown"} onRetry={() => void events.refetch()} />
            ) : trend.length === 0 ? (
              <EmptyState description="No access events recorded yet." />
            ) : (
              <AreaTrendChart
                data={trend}
                xKey="day"
                height={230}
                series={[
                  { key: "HIGH", name: "High Risk", color: "var(--color-critical-500)" },
                  { key: "MEDIUM", name: "Medium Risk", color: "var(--color-secondary-500)" },
                  { key: "LOW", name: "Low Risk", color: "var(--color-success-500)" },
                ]}
              />
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Access Decisions</CardTitle>
          </CardHeader>
          <CardBody className="flex flex-col items-center justify-center">
            {events.isLoading ? (
              <LoadingState />
            ) : events.isError ? (
              <ErrorState kind={events.error instanceof ApiError ? events.error.kind : "unknown"} onRetry={() => void events.refetch()} />
            ) : totalEvents === 0 ? (
              <EmptyState description="No access events recorded yet." />
            ) : (
              <DonutMetricChart
                data={donutData}
                centerLabel="DECISIONS"
                centerValue={totalEvents}
                height={190}
                insightText={`${containmentPercent}% Contained`}
                insightTone={containmentPercent > 20 ? "critical" : "neutral"}
                descriptions={RESPONSE_DESCRIPTIONS}
              />
            )}
          </CardBody>
        </Card>
      </div>

      {/* Security Alerts Table */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Recent Open Security Alerts</CardTitle>
          <Link to="/admin/alerts" className="text-xs font-semibold text-[color:var(--color-primary-500)] hover:underline">
            View All Alerts →
          </Link>
        </CardHeader>
        <CardBody>
          {alerts.isLoading ? (
            <LoadingState />
          ) : alerts.isError ? (
            <ErrorState kind={alerts.error instanceof ApiError ? alerts.error.kind : "unknown"} onRetry={() => void alerts.refetch()} />
          ) : recentAlerts.length === 0 ? (
            <EmptyState description="No security alerts recorded yet." />
          ) : (
            <DataTable columns={alertColumns} rows={recentAlerts} getRowKey={(r) => r.id} />
          )}
        </CardBody>
      </Card>
    </div>
  );
}

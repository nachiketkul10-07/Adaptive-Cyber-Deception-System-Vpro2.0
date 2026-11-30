import { useMemo } from "react";
import { AlertTriangle, Gauge, RefreshCw, ShieldAlert, Zap } from "lucide-react";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SeverityBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useAccessEvents } from "@/features/access-logs/useAccessEvents";
import { useAlerts } from "@/features/alerts/useAlerts";
import { dailyRiskTrend, riskDistribution } from "@/features/access-logs/derive";
import { DonutMetricChart, AreaTrendChart } from "@/components/charts";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { SecurityAlert } from "@/types/api";

const RISK_COLOR = {
  LOW: "var(--color-success-500)",
  MEDIUM: "var(--color-secondary-500)",
  HIGH: "var(--color-critical-500)",
};

const RISK_DESCRIPTIONS = {
  "Low Risk": "Authorized access within normal behavioral parameters",
  "Medium Risk": "Moderate deviation triggering precautionary monitoring",
  "High Risk": "Severe anomaly or suspicious credential misuse",
};

const alertColumns: Column<SecurityAlert>[] = [
  { key: "time", header: "Detected", render: (r) => <span className="font-mono text-xs">{formatTimestamp(r.detected_at)}</span> },
  { key: "severity", header: "Severity", render: (r) => <SeverityBadge severity={r.severity} /> },
  { key: "user", header: "User", render: (r) => <span className="font-medium">{r.username}</span> },
  { key: "file", header: "Target File", render: (r) => r.original_filename },
];

export default function AnalystDashboardPage() {
  const events = useAccessEvents();
  const alerts = useAlerts();

  const eventList = events.data?.events ?? [];
  const totalEvents = eventList.length;

  const distribution = useMemo(() => (events.data ? riskDistribution(eventList) : null), [events.data, eventList]);
  const trend = useMemo(() => (events.data ? dailyRiskTrend(eventList) : []), [events.data, eventList]);
  const decoyCount = useMemo(() => (events.data ? eventList.filter((e) => e.response_mode === "DECOY").length : 0), [events.data, eventList]);
  const recentAlerts = alerts.data?.alerts.slice(0, 5) ?? [];

  const donutData = useMemo(() => {
    if (!distribution) return [];
    return [
      { key: "LOW", label: "Low Risk", value: distribution.LOW, color: RISK_COLOR.LOW, description: RISK_DESCRIPTIONS["Low Risk"] },
      { key: "MEDIUM", label: "Medium Risk", value: distribution.MEDIUM, color: RISK_COLOR.MEDIUM, description: RISK_DESCRIPTIONS["Medium Risk"] },
      { key: "HIGH", label: "High Risk", value: distribution.HIGH, color: RISK_COLOR.HIGH, description: RISK_DESCRIPTIONS["High Risk"] },
    ].filter((item) => totalEvents === 0 || item.value > 0);
  }, [distribution, totalEvents]);

  const highRiskCount = distribution?.HIGH ?? 0;
  const highRiskRate = totalEvents > 0 ? Math.round((highRiskCount / totalEvents) * 100) : 0;

  return (
    <div className="flex flex-col gap-6">
      {/* Title Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[color:var(--color-border-subtle)] pb-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">Security Analyst Overview</h1>
          <p className="text-xs text-[color:var(--color-text-muted)] mt-1">Real-time deception telemetry, risk evaluation, and active threat containment.</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => { void events.refetch(); void alerts.refetch(); }} className="gap-2 text-xs">
            <RefreshCw size={14} /> Refresh Telemetry
          </Button>
        </div>
      </div>

      {/* 4 Stat Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Total Events" value={events.isError ? "—" : totalEvents} icon={Gauge} tone="primary" hint="Analyzed access attempts" />
        <MetricCard label="High Risk Events" value={distribution?.HIGH ?? "—"} icon={AlertTriangle} tone="critical" hint="Risk score >= 0.70" />
        <MetricCard label="Open Alerts" value={alerts.data?.alerts.filter((a) => a.status === "OPEN").length ?? "—"} icon={ShieldAlert} tone="secondary" hint="Requires investigation" />
        <MetricCard label="Decoys Triggered" value={events.isError ? "—" : decoyCount} icon={Zap} tone="primary" hint="Active honeytoken traps" />
      </div>

      {/* Grid: 2-col Chart + Donut Chart */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Risk Activity Trend</CardTitle>
            <span className="text-xs text-[color:var(--color-text-muted)] font-mono">Real-time Telemetry</span>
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
                height={240}
                series={[
                  { key: "HIGH", name: "High Risk", color: RISK_COLOR.HIGH },
                  { key: "MEDIUM", name: "Medium Risk", color: RISK_COLOR.MEDIUM },
                  { key: "LOW", name: "Low Risk", color: RISK_COLOR.LOW },
                ]}
              />
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Risk Breakdown</CardTitle>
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
                centerLabel="RISK"
                centerValue={totalEvents}
                height={190}
                insightText={highRiskRate > 0 ? `${highRiskRate}% High Risk` : "Nominal Risk"}
                insightTone={highRiskRate > 0 ? "critical" : "success"}
                descriptions={RISK_DESCRIPTIONS}
              />
            )}
          </CardBody>
        </Card>
      </div>

      {/* Security Alerts Table */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Recent Open Security Alerts</CardTitle>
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

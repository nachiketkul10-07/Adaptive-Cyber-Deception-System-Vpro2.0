import { useMemo } from "react";
import { AlertTriangle, Gauge, ShieldCheck, TrendingUp } from "lucide-react";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { RiskBadge } from "@/components/ui/Badge";
import { useAccessEvents } from "@/features/access-logs/useAccessEvents";
import { useTrust } from "@/features/risk/useTrust";
import { dailyRiskTrend, riskDistribution } from "@/features/access-logs/derive";
import { DonutMetricChart, AreaTrendChart } from "@/components/charts";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { AccessEvent } from "@/types/api";

const RISK_COLOR = {
  LOW: "var(--color-success-500)",
  MEDIUM: "var(--color-secondary-500)",
  HIGH: "var(--color-critical-500)",
};

const RISK_DESCRIPTIONS = {
  LOW: "Within nominal behavioral boundaries (<0.40)",
  MEDIUM: "Moderate behavioral or time deviation (0.40-0.69)",
  HIGH: "Severe behavioral deviation or unfamiliar device access (>=0.70)",
};

export function RiskMonitoringView() {
  const events = useAccessEvents();
  const trust = useTrust();

  const eventList = events.data?.events ?? [];
  const distribution = useMemo(() => (events.data ? riskDistribution(eventList) : null), [events.data, eventList]);
  const trend = useMemo(() => (events.data ? dailyRiskTrend(eventList) : []), [events.data, eventList]);
  const highRisk = useMemo(
    () => (events.data ? eventList.filter((e) => e.risk_level === "HIGH").sort((a, b) => b.timestamp.localeCompare(a.timestamp)).slice(0, 10) : []),
    [events.data, eventList],
  );

  const total = eventList.length;

  const donutData = useMemo(() => {
    if (!distribution) return [];
    return [
      { key: "LOW", label: "Low Risk", value: distribution.LOW, color: RISK_COLOR.LOW, description: RISK_DESCRIPTIONS.LOW },
      { key: "MEDIUM", label: "Medium Risk", value: distribution.MEDIUM, color: RISK_COLOR.MEDIUM, description: RISK_DESCRIPTIONS.MEDIUM },
      { key: "HIGH", label: "High Risk", value: distribution.HIGH, color: RISK_COLOR.HIGH, description: RISK_DESCRIPTIONS.HIGH },
    ].filter((item) => total === 0 || item.value > 0);
  }, [distribution, total]);

  const columns: Column<AccessEvent>[] = [
    { key: "time", header: "Time", render: (r) => formatTimestamp(r.timestamp) },
    { key: "user", header: "User", render: (r) => r.username ?? "—" },
    { key: "file", header: "File", render: (r) => r.filename },
    { key: "score", header: "Score", render: (r) => r.risk_score?.toFixed(2) ?? "—" },
    { key: "level", header: "Risk Level", render: (r) => <RiskBadge level={r.risk_level ?? "LOW"} /> },
  ];

  if (events.isLoading || trust.isLoading) return <LoadingState label="Loading risk telemetry…" />;
  if (events.isError) {
    return (
      <ErrorState
        kind={events.error instanceof ApiError ? events.error.kind : "unknown"}
        message={events.error instanceof ApiError ? events.error.message : undefined}
        onRetry={() => void events.refetch()}
      />
    );
  }

  const highRiskCount = distribution?.HIGH ?? 0;
  const highRiskPercent = total > 0 ? Math.round((highRiskCount / total) * 100) : 0;

  return (
    <div className="flex flex-col gap-4">
      {/* Risk Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Total Events" value={total} icon={Gauge} tone="primary" />
        <MetricCard label="High Risk" value={highRiskCount} icon={AlertTriangle} tone="critical" />
        <MetricCard label="Medium Risk" value={distribution?.MEDIUM ?? 0} icon={TrendingUp} tone="secondary" />
        <MetricCard label="Low Risk" value={distribution?.LOW ?? 0} icon={ShieldCheck} tone="success" />
      </div>

      {/* Main Graphs & Diagrams */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Risk Activity Trend Over Time</CardTitle>
          </CardHeader>
          <CardBody>
            {trend.length === 0 ? (
              <EmptyState description="No access events recorded yet." />
            ) : (
              <AreaTrendChart
                data={trend}
                xKey="day"
                height={260}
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
            <CardTitle>Risk Proportion</CardTitle>
          </CardHeader>
          <CardBody>
            {total === 0 ? (
              <EmptyState description="No data available" />
            ) : (
              <DonutMetricChart
                data={donutData}
                centerLabel="TOTAL"
                centerValue={total}
                height={220}
                insightText={
                  highRiskPercent > 0
                    ? `${highRiskPercent}% Critical`
                    : "Zero Critical Risk"
                }
                insightTone={highRiskPercent > 0 ? "critical" : "success"}
                descriptions={RISK_DESCRIPTIONS}
              />
            )}
          </CardBody>
        </Card>
      </div>

      <Card className="p-4 sm:p-5">
        <CardTitle className="mb-3">Recent High-Risk Events</CardTitle>
        {highRisk.length === 0 ? (
          <EmptyState description="No high-risk events recorded." />
        ) : (
          <DataTable columns={columns} rows={highRisk} getRowKey={(r) => `${r.username}-${r.timestamp}`} />
        )}
      </Card>

      <Card className="p-4 sm:p-5">
        <CardTitle className="mb-3">User Continuous Trust Snapshot</CardTitle>
        {!trust.data || trust.data.trust.length === 0 ? (
          <EmptyState description="No trust records yet." />
        ) : (
          <DataTable
            columns={[
              { key: "user", header: "User", render: (r) => r.username },
              { key: "trust", header: "Trust value", render: (r) => r.trust_value.toFixed(2) },
              { key: "lastRisk", header: "Last risk score", render: (r) => <RiskBadgeForScore score={r.last_risk_score} /> },
              { key: "updated", header: "Updated", render: (r) => formatTimestamp(r.updated_at) },
            ]}
            rows={trust.data.trust}
            getRowKey={(r) => r.username}
          />
        )}
      </Card>
    </div>
  );
}

function RiskBadgeForScore({ score }: { score: number }) {
  const level = score >= 0.7 ? "HIGH" : score >= 0.4 ? "MEDIUM" : "LOW";
  return <RiskBadge level={level} />;
}

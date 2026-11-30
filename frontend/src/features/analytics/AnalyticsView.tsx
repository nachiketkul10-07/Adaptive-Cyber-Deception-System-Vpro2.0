import { useState, useMemo } from "react";
import { ShieldAlert, ShieldCheck, FileWarning, Activity, BarChart2, Layers } from "lucide-react";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { MetricCard } from "@/components/ui/MetricCard";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useAccessEvents } from "@/features/access-logs/useAccessEvents";
import { useAlerts } from "@/features/alerts/useAlerts";
import { responseDistribution, riskDistribution, dailyRiskTrend, dailyResponseTrend } from "@/features/access-logs/derive";
import { DonutMetricChart, BarTrendChart, type BarSeriesItem } from "@/components/charts";
import { ApiError } from "@/lib/apiError";

const RISK_COLOR: Record<string, string> = {
  LOW: "var(--color-success-500)",
  MEDIUM: "var(--color-secondary-500)",
  HIGH: "var(--color-critical-500)",
};

const RESPONSE_COLOR: Record<string, string> = {
  ORIGINAL: "var(--color-success-500)",
  MODIFIED: "var(--color-secondary-500)",
  DECOY: "var(--color-critical-500)",
  unrecorded: "var(--color-border-strong)",
};

const ALERT_COLOR: Record<string, string> = {
  LOW: "var(--color-success-500)",
  MEDIUM: "var(--color-secondary-500)",
  HIGH: "var(--color-critical-500)",
  CRITICAL: "#f87171",
};

const RISK_DESCRIPTIONS: Record<string, string> = {
  LOW: "Normal baseline traffic; nominal risk score (<0.40)",
  MEDIUM: "Moderate behavioral deviation or first access (0.40-0.69)",
  HIGH: "Critical behavioral anomaly or high-risk violation (>=0.70)",
};

const RESPONSE_DESCRIPTIONS: Record<string, string> = {
  ORIGINAL: "Authorized original file delivered without alteration",
  MODIFIED: "Content masked/redacted with cryptographic trace watermark",
  DECOY: "Full synthetic honeytoken trap served; adversary contained",
  unrecorded: "Pre-decision or unrecorded access request",
};

function alertsByDay(alerts: { detected_at: string; severity: string }[]) {
  const byDay = new Map<string, { day: string; LOW: number; MEDIUM: number; HIGH: number; CRITICAL: number }>();
  for (const a of alerts) {
    const day = new Date(a.detected_at).toISOString().slice(0, 10);
    if (!byDay.has(day)) byDay.set(day, { day, LOW: 0, MEDIUM: 0, HIGH: 0, CRITICAL: 0 });
    const bucket = byDay.get(day)!;
    const sev = a.severity.toUpperCase();
    if (sev in bucket) {
      (bucket as any)[sev] += 1;
    } else {
      bucket.HIGH += 1;
    }
  }
  return Array.from(byDay.values()).sort((a, b) => a.day.localeCompare(b.day));
}

type MetricViewMode = "risk" | "response" | "alerts";

export function AnalyticsView() {
  const [viewMode, setViewMode] = useState<MetricViewMode>("risk");
  const [isStacked, setIsStacked] = useState(true);

  const events = useAccessEvents();
  const alerts = useAlerts();

  const eventList = events.data?.events ?? [];
  const alertList = alerts.data?.alerts ?? [];
  const totalEvents = eventList.length;

  const riskDistRaw = useMemo(() => riskDistribution(eventList), [eventList]);
  const responseDistRaw = useMemo(() => responseDistribution(eventList), [eventList]);

  const riskChartData = useMemo(() => {
    return [
      { key: "LOW", label: "Low Risk", value: riskDistRaw.LOW, color: RISK_COLOR.LOW, description: RISK_DESCRIPTIONS.LOW },
      { key: "MEDIUM", label: "Medium Risk", value: riskDistRaw.MEDIUM, color: RISK_COLOR.MEDIUM, description: RISK_DESCRIPTIONS.MEDIUM },
      { key: "HIGH", label: "High Risk", value: riskDistRaw.HIGH, color: RISK_COLOR.HIGH, description: RISK_DESCRIPTIONS.HIGH },
    ].filter((item) => totalEvents === 0 || item.value > 0);
  }, [riskDistRaw, totalEvents]);

  const responseChartData = useMemo(() => {
    return [
      { key: "ORIGINAL", label: "Original", value: responseDistRaw.ORIGINAL, color: RESPONSE_COLOR.ORIGINAL, description: RESPONSE_DESCRIPTIONS.ORIGINAL },
      { key: "MODIFIED", label: "Modified", value: responseDistRaw.MODIFIED, color: RESPONSE_COLOR.MODIFIED, description: RESPONSE_DESCRIPTIONS.MODIFIED },
      { key: "DECOY", label: "Decoy", value: responseDistRaw.DECOY, color: RESPONSE_COLOR.DECOY, description: RESPONSE_DESCRIPTIONS.DECOY },
    ].filter((item) => totalEvents === 0 || item.value > 0);
  }, [responseDistRaw, totalEvents]);

  // Daily Trends for access events and alerts
  const dailyRiskData = useMemo(() => dailyRiskTrend(eventList), [eventList]);
  const dailyResponseData = useMemo(() => dailyResponseTrend(eventList), [eventList]);
  const alertTrendData = useMemo(() => (alerts.data ? alertsByDay(alertList) : []), [alerts.data, alertList]);

  // Configure series and dataset based on selected view mode
  const { chartData, chartSeries, chartTitle, chartSubtitle } = useMemo(() => {
    if (viewMode === "response") {
      const series: BarSeriesItem[] = [
        { key: "ORIGINAL", name: "Original", color: RESPONSE_COLOR.ORIGINAL },
        { key: "MODIFIED", name: "Modified", color: RESPONSE_COLOR.MODIFIED },
        { key: "DECOY", name: "Decoy", color: RESPONSE_COLOR.DECOY },
      ];
      return {
        chartData: dailyResponseData,
        chartSeries: series,
        chartTitle: "Daily Deception Responses Trend",
        chartSubtitle: "Daily requests categorized by Original, Modified, and Decoy response modes",
      };
    }

    if (viewMode === "alerts") {
      const series: BarSeriesItem[] = [
        { key: "LOW", name: "Low Severity", color: ALERT_COLOR.LOW },
        { key: "MEDIUM", name: "Medium Severity", color: ALERT_COLOR.MEDIUM },
        { key: "HIGH", name: "High Severity", color: ALERT_COLOR.HIGH },
        { key: "CRITICAL", name: "Critical Severity", color: ALERT_COLOR.CRITICAL },
      ];
      return {
        chartData: alertTrendData,
        chartSeries: series,
        chartTitle: "Security Alert Incidents Trend",
        chartSubtitle: "Aggregated alerts by detection timestamp and threat severity",
      };
    }

    // Default: Risk Activity (Events) showing Low, Medium, and High
    const series: BarSeriesItem[] = [
      { key: "LOW", name: "Low Risk", color: RISK_COLOR.LOW },
      { key: "MEDIUM", name: "Medium Risk", color: RISK_COLOR.MEDIUM },
      { key: "HIGH", name: "High Risk", color: RISK_COLOR.HIGH },
    ];
    return {
      chartData: dailyRiskData,
      chartSeries: series,
      chartTitle: "Daily Risk Activity Trend",
      chartSubtitle: "Daily file access events categorized by Low, Medium, and High risk evaluation",
    };
  }, [viewMode, dailyRiskData, dailyResponseData, alertTrendData]);

  // Derived high-level tactical indicators
  const deceptionInterceptions = responseDistRaw.DECOY + responseDistRaw.MODIFIED;
  const containmentRate = totalEvents > 0 ? Math.round((deceptionInterceptions / totalEvents) * 100) : 0;
  const highRiskRate = totalEvents > 0 ? Math.round((riskDistRaw.HIGH / totalEvents) * 100) : 0;

  if (events.isLoading || alerts.isLoading) return <LoadingState label="Loading analytics…" />;
  if (events.isError) {
    return (
      <ErrorState
        kind={events.error instanceof ApiError ? events.error.kind : "unknown"}
        message={events.error instanceof ApiError ? events.error.message : undefined}
        onRetry={() => void events.refetch()}
      />
    );
  }

  const hasEvents = totalEvents > 0;

  return (
    <div className="flex flex-col gap-4">
      {/* High-Level Executive / Analyst KPI Ribbon */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Total Access Events"
          value={totalEvents}
          icon={Activity}
          tone="primary"
        />
        <MetricCard
          label="Deception Traps (Decoy)"
          value={responseDistRaw.DECOY}
          icon={ShieldAlert}
          tone="critical"
        />
        <MetricCard
          label="Masked Responses"
          value={responseDistRaw.MODIFIED}
          icon={FileWarning}
          tone="secondary"
        />
        <MetricCard
          label="Containment Rate"
          value={`${containmentRate}%`}
          icon={ShieldCheck}
          tone={containmentRate > 20 ? "critical" : "success"}
        />
      </div>

      {/* Meaningful Donut Charts Section */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="flex flex-col justify-between">
          <CardHeader>
            <CardTitle>Risk Level Distribution</CardTitle>
          </CardHeader>
          <CardBody>
            {!hasEvents ? (
              <EmptyState description="No access events recorded yet." />
            ) : (
              <DonutMetricChart
                data={riskChartData}
                centerLabel="TOTAL"
                centerValue={totalEvents}
                height={220}
                insightText={
                  highRiskRate > 0
                    ? `${highRiskRate}% High Risk Rate`
                    : "Zero High Risk Events"
                }
                insightTone={highRiskRate > 0 ? "critical" : "success"}
                descriptions={RISK_DESCRIPTIONS}
              />
            )}
          </CardBody>
        </Card>

        <Card className="flex flex-col justify-between">
          <CardHeader>
            <CardTitle>Deception Response Distribution</CardTitle>
          </CardHeader>
          <CardBody>
            {!hasEvents ? (
              <EmptyState description="No access events recorded yet." />
            ) : (
              <DonutMetricChart
                data={responseChartData}
                centerLabel="CONTAINED"
                centerValue={deceptionInterceptions}
                height={220}
                insightText={`${containmentRate}% Deception Engaged`}
                insightTone={deceptionInterceptions > 0 ? "critical" : "neutral"}
                descriptions={RESPONSE_DESCRIPTIONS}
              />
            )}
          </CardBody>
        </Card>
      </div>

      {/* Main Trend Graph with Mode Selector */}
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <CardTitle>{chartTitle}</CardTitle>
            <p className="mt-0.5 text-xs text-[color:var(--color-text-muted)]">
              {chartSubtitle}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Dimension Switcher (Risk Levels, Deception Responses, Security Alerts) */}
            <div className="flex items-center rounded-lg border border-[color:var(--color-border-default)] bg-[color:var(--color-surface-2)] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setViewMode("risk")}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                  viewMode === "risk"
                    ? "bg-[color:var(--color-primary-500)] text-[#050a0d] shadow-sm"
                    : "text-[color:var(--color-text-secondary)] hover:text-[color:var(--color-text-primary)]"
                }`}
              >
                Risk Levels
              </button>
              <button
                type="button"
                onClick={() => setViewMode("response")}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                  viewMode === "response"
                    ? "bg-[color:var(--color-primary-500)] text-[#050a0d] shadow-sm"
                    : "text-[color:var(--color-text-secondary)] hover:text-[color:var(--color-text-primary)]"
                }`}
              >
                Deception Responses
              </button>
              <button
                type="button"
                onClick={() => setViewMode("alerts")}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                  viewMode === "alerts"
                    ? "bg-[color:var(--color-primary-500)] text-[#050a0d] shadow-sm"
                    : "text-[color:var(--color-text-secondary)] hover:text-[color:var(--color-text-primary)]"
                }`}
              >
                Security Alerts
              </button>
            </div>

            {/* Layout Toggle (Stacked vs Grouped) */}
            <button
              type="button"
              onClick={() => setIsStacked(!isStacked)}
              title={isStacked ? "Switch to Grouped side-by-side bars" : "Switch to Stacked cumulative bars"}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[color:var(--color-border-default)] bg-[color:var(--color-surface-2)] px-2.5 py-1 text-xs font-medium text-[color:var(--color-text-secondary)] transition-colors hover:border-[color:var(--color-border-strong)] hover:text-[color:var(--color-text-primary)]"
            >
              {isStacked ? <Layers size={13} /> : <BarChart2 size={13} />}
              <span>{isStacked ? "Stacked" : "Grouped"}</span>
            </button>
          </div>
        </CardHeader>
        <CardBody>
          {chartData.length === 0 ? (
            <EmptyState description="No timeline events recorded yet." />
          ) : (
            <BarTrendChart
              data={chartData}
              xKey="day"
              height={270}
              series={chartSeries}
              stacked={isStacked}
            />
          )}
        </CardBody>
      </Card>
    </div>
  );
}

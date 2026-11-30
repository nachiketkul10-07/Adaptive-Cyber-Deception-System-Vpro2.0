import { useMemo } from "react";
import {
  AreaChart,
  Area,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CustomChartTooltip } from "./ChartTooltip";

export interface AreaSeriesItem {
  key: string;
  name: string;
  color: string;
  strokeWidth?: number;
}

interface AreaTrendChartProps {
  data: Array<Record<string, any>>;
  xKey?: string;
  series: AreaSeriesItem[];
  title?: string;
  subtitle?: string;
  height?: number;
  emptyMessage?: string;
  formatXAxis?: (val: string) => string;
}

function defaultFormatDate(val: string): string {
  if (!val) return "";
  try {
    const d = new Date(val);
    if (Number.isNaN(d.getTime())) return val;
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  } catch {
    return val;
  }
}

export function AreaTrendChart({
  data,
  xKey = "day",
  series,
  title,
  subtitle,
  height = 250,
  emptyMessage = "No trend telemetry recorded yet",
  formatXAxis = defaultFormatDate,
}: AreaTrendChartProps) {
  const { totalSum, peakValue } = useMemo(() => {
    let sum = 0;
    let peak = 0;
    for (const row of data) {
      let rowTotal = 0;
      for (const s of series) {
        const val = Number(row[s.key]) || 0;
        sum += val;
        rowTotal += val;
      }
      if (rowTotal > peak) peak = rowTotal;
    }
    return { totalSum: sum, peakValue: peak };
  }, [data, series]);

  if (data.length === 0) {
    return (
      <div
        className="flex flex-col items-center justify-center p-6 text-center"
        style={{ minHeight: height }}
      >
        <div className="mb-2 h-10 w-10 rounded-full border border-dashed border-[color:var(--color-border-strong)] p-2 text-[color:var(--color-text-muted)]" />
        <p className="text-xs text-[color:var(--color-text-muted)]">
          {emptyMessage}
        </p>
      </div>
    );
  }

  return (
    <div className="flex w-full flex-col">
      {(title || subtitle || totalSum > 0) && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            {title && (
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[color:var(--color-text-secondary)]">
                {title}
              </h4>
            )}
            {subtitle && (
              <p className="text-[11px] text-[color:var(--color-text-muted)]">
                {subtitle}
              </p>
            )}
          </div>
          <div className="flex items-center gap-3 font-mono text-[11px]">
            <span className="text-[color:var(--color-text-muted)]">
              Total:{" "}
              <strong className="text-[color:var(--color-text-primary)]">
                {totalSum}
              </strong>
            </span>
            {peakValue > 0 && (
              <span className="text-[color:var(--color-text-muted)]">
                Peak Day:{" "}
                <strong className="text-[color:var(--color-primary-400)]">
                  {peakValue}
                </strong>
              </span>
            )}
          </div>
        </div>
      )}

      <div className="w-full">
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <defs>
              {series.map((s) => (
                <linearGradient
                  key={`grad-${s.key}`}
                  id={`area-grad-${s.key}`}
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop offset="5%" stopColor={s.color} stopOpacity={0.45} />
                  <stop offset="95%" stopColor={s.color} stopOpacity={0.0} />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid
              stroke="var(--color-border-subtle)"
              strokeDasharray="3 3"
              vertical={false}
            />
            <XAxis
              dataKey={xKey}
              tickFormatter={formatXAxis}
              stroke="var(--color-text-muted)"
              fontSize={11}
              tickLine={false}
              axisLine={{ stroke: "var(--color-border-default)" }}
            />
            <YAxis
              stroke="var(--color-text-muted)"
              fontSize={11}
              allowDecimals={false}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              content={
                <CustomChartTooltip
                  formatter={(val) => `${val}`}
                />
              }
            />
            {series.map((s) => (
              <Area
                key={s.key}
                type="monotone"
                dataKey={s.key}
                name={s.name}
                stroke={s.color}
                strokeWidth={s.strokeWidth ?? 2}
                fill={`url(#area-grad-${s.key})`}
                stackId="1"
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Legend Row */}
      <div className="mt-2 flex flex-wrap items-center justify-end gap-3 text-xs">
        {series.map((s) => (
          <div key={s.key} className="flex items-center gap-1.5">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: s.color }}
            />
            <span className="text-[color:var(--color-text-secondary)]">
              {s.name}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

import { useMemo } from "react";
import {
  BarChart,
  Bar,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CustomChartTooltip } from "./ChartTooltip";

export interface BarSeriesItem {
  key: string;
  name: string;
  color: string;
}

interface BarTrendChartProps {
  data: Array<Record<string, any>>;
  xKey?: string;
  series: BarSeriesItem[];
  title?: string;
  subtitle?: string;
  height?: number;
  emptyMessage?: string;
  stacked?: boolean;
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

export function BarTrendChart({
  data,
  xKey = "day",
  series,
  title,
  subtitle,
  height = 250,
  emptyMessage = "No alert data recorded",
  stacked = true,
  formatXAxis = defaultFormatDate,
}: BarTrendChartProps) {
  const totalCount = useMemo(() => {
    let sum = 0;
    for (const row of data) {
      for (const s of series) {
        sum += Number(row[s.key]) || 0;
      }
    }
    return sum;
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
      {(title || subtitle || totalCount > 0) && (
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
          {totalCount > 0 && (
            <div className="font-mono text-[11px] text-[color:var(--color-text-muted)]">
              Total Incidents:{" "}
              <strong className="text-[color:var(--color-text-primary)]">
                {totalCount}
              </strong>
            </div>
          )}
        </div>
      )}

      <div className="w-full">
        <ResponsiveContainer width="100%" height={height}>
          <BarChart
            data={data}
            margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
          >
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
              cursor={{ fill: "rgba(25, 211, 197, 0.08)", radius: 6 }}
              content={
                <CustomChartTooltip
                  formatter={(val) => `${val}`}
                />
              }
            />
            {series.map((s, index) => (
              <Bar
                key={s.key}
                dataKey={s.key}
                name={s.name}
                fill={s.color}
                stackId={stacked ? "stack" : undefined}
                radius={
                  index === series.length - 1 || !stacked
                    ? [4, 4, 0, 0]
                    : [0, 0, 0, 0]
                }
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Legend */}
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

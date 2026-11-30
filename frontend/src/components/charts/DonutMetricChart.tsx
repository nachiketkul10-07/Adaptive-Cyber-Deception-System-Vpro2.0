import { useState, useMemo } from "react";
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
  Sector,
} from "recharts";
import { CustomChartTooltip } from "./ChartTooltip";

export interface DonutDataItem {
  key: string;
  label: string;
  value: number;
  color: string;
  description?: string;
}

interface DonutMetricChartProps {
  data: DonutDataItem[];
  title?: string;
  subtitle?: string;
  centerLabel?: string;
  centerValue?: string | number;
  height?: number;
  emptyMessage?: string;
  descriptions?: Record<string, string>;
  insightText?: string;
  insightTone?: "critical" | "warning" | "success" | "info" | "neutral";
}

const renderActiveShape = (props: any) => {
  const {
    cx,
    cy,
    innerRadius,
    outerRadius,
    startAngle,
    endAngle,
    fill,
  } = props;

  return (
    <g>
      <Sector
        cx={cx}
        cy={cy}
        innerRadius={innerRadius - 2}
        outerRadius={outerRadius + 4}
        startAngle={startAngle}
        endAngle={endAngle}
        fill={fill}
        cornerRadius={6}
        style={{ filter: "drop-shadow(0 0 8px rgba(25, 211, 197, 0.35))" }}
      />
    </g>
  );
};

export function DonutMetricChart({
  data,
  title,
  subtitle,
  centerLabel = "TOTAL",
  centerValue,
  height = 230,
  emptyMessage = "No event telemetry available",
  descriptions,
  insightText,
  insightTone = "neutral",
}: DonutMetricChartProps) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);

  const total = useMemo(
    () => data.reduce((acc, item) => acc + (item.value || 0), 0),
    [data]
  );

  const activeItem = activeIndex !== null ? data[activeIndex] : null;

  const displayValue = activeItem
    ? activeItem.value
    : centerValue !== undefined
    ? centerValue
    : total;

  const displayLabel = activeItem ? activeItem.label : centerLabel;

  const displayPercent =
    activeItem && total > 0
      ? `${Math.round((activeItem.value / total) * 100)}%`
      : null;

  if (total === 0) {
    return (
      <div
        className="flex flex-col items-center justify-center p-6 text-center"
        style={{ minHeight: height }}
      >
        <div className="relative mb-3 flex h-24 w-24 items-center justify-center rounded-full border border-dashed border-[color:var(--color-border-strong)] bg-[color:var(--color-surface-2)]/50">
          <span className="font-mono text-xs text-[color:var(--color-text-muted)]">
            0 DATA
          </span>
        </div>
        <p className="text-xs text-[color:var(--color-text-muted)]">
          {emptyMessage}
        </p>
      </div>
    );
  }

  const toneStyles: Record<string, string> = {
    critical: "bg-[color:var(--color-critical-500)]/10 text-[color:var(--color-critical-400)] border-[color:var(--color-critical-500)]/30",
    warning: "bg-[color:var(--color-secondary-500)]/10 text-[color:var(--color-secondary-400)] border-[color:var(--color-secondary-500)]/30",
    success: "bg-[color:var(--color-success-500)]/10 text-[color:var(--color-success-400)] border-[color:var(--color-success-500)]/30",
    info: "bg-[color:var(--color-info-500)]/10 text-[color:var(--color-info-400)] border-[color:var(--color-info-500)]/30",
    neutral: "bg-[color:var(--color-surface-2)] text-[color:var(--color-text-secondary)] border-[color:var(--color-border-default)]",
  };

  return (
    <div className="flex w-full flex-col">
      {(title || subtitle || insightText) && (
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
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
          {insightText && (
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${toneStyles[insightTone]}`}
            >
              {insightText}
            </span>
          )}
        </div>
      )}

      {/* Chart Canvas with Dynamic Center Readout */}
      <div className="relative flex w-full items-center justify-center">
        <ResponsiveContainer width="100%" height={height}>
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="label"
              cx="50%"
              cy="50%"
              innerRadius={55}
              outerRadius={85}
              paddingAngle={3}
              cornerRadius={5}
              stroke="var(--color-surface-1)"
              strokeWidth={2}
              activeShape={renderActiveShape}
              {...({ activeIndex: activeIndex ?? undefined } as any)}
              onMouseEnter={(_, index) => setActiveIndex(index)}
              onMouseLeave={() => setActiveIndex(null)}
            >
              {data.map((entry) => (
                <Cell key={`cell-${entry.key}`} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip
              content={
                <CustomChartTooltip
                  total={total}
                  descriptions={descriptions}
                />
              }
            />
          </PieChart>
        </ResponsiveContainer>

        {/* Center Callout Text */}
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="font-mono text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">
            {displayValue}
          </span>
          {displayPercent && (
            <span className="font-mono text-xs font-semibold text-[color:var(--color-primary-400)]">
              {displayPercent}
            </span>
          )}
          <span className="max-w-[80px] truncate text-[10px] font-medium uppercase tracking-wider text-[color:var(--color-text-muted)]">
            {displayLabel}
          </span>
        </div>
      </div>

      {/* Interactive Legend Badges */}
      <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
        {data.map((item, idx) => {
          const isSelected = activeIndex === idx;
          const percent =
            total > 0 ? Math.round((item.value / total) * 100) : 0;

          return (
            <button
              key={item.key}
              type="button"
              onMouseEnter={() => setActiveIndex(idx)}
              onMouseLeave={() => setActiveIndex(null)}
              onClick={() => setActiveIndex(isSelected ? null : idx)}
              className={`flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs transition-all ${
                isSelected
                  ? "border-[color:var(--color-primary-500)] bg-[color:var(--color-surface-3)] ring-1 ring-[color:var(--color-primary-500)]"
                  : "border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)]/60 hover:border-[color:var(--color-border-strong)]"
              }`}
            >
              <span
                className="h-2 w-2 rounded-full ring-1 ring-white/10"
                style={{ backgroundColor: item.color }}
              />
              <span className="text-[color:var(--color-text-secondary)]">
                {item.label}
              </span>
              <span className="font-mono font-semibold text-[color:var(--color-text-primary)]">
                {item.value}
              </span>
              <span className="font-mono text-[10px] text-[color:var(--color-text-muted)]">
                ({percent}%)
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

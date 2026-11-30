export interface TooltipItem {
  name: string;
  value: number | string;
  color: string;
  percent?: string | number;
  description?: string;
}

interface CustomChartTooltipProps {
  active?: boolean;
  payload?: Array<{
    name: string;
    value: number;
    color?: string;
    payload?: any;
  }>;
  label?: string;
  title?: string;
  formatter?: (value: number) => string;
  total?: number;
  descriptions?: Record<string, string>;
}

export function CustomChartTooltip({
  active,
  payload,
  label,
  title,
  formatter,
  total,
  descriptions,
}: CustomChartTooltipProps) {
  if (!active || !payload || payload.length === 0) {
    return null;
  }

  const currentTotal =
    total ??
    payload.reduce(
      (sum, item) => sum + (typeof item.value === "number" ? item.value : 0),
      0
    );

  return (
    <div className="z-50 min-w-[180px] rounded-lg border border-[color:var(--color-border-strong)] bg-[color:var(--color-surface-2)]/95 p-3 shadow-2xl backdrop-blur-md">
      {(title || label) && (
        <div className="mb-2 flex items-center justify-between border-b border-[color:var(--color-border-default)] pb-1.5 text-xs font-semibold text-[color:var(--color-text-primary)]">
          <span>{title || label}</span>
          {currentTotal > 0 && (
            <span className="font-mono text-[10px] text-[color:var(--color-text-muted)]">
              Total: {currentTotal}
            </span>
          )}
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        {payload.map((item, idx) => {
          const val = item.value ?? 0;
          const color = item.color || item.payload?.fill || "var(--color-primary-500)";
          const name = item.name || item.payload?.name || item.payload?.key || "Value";
          const percent =
            currentTotal > 0
              ? `${Math.round((Number(val) / currentTotal) * 100)}%`
              : null;
          const desc = descriptions?.[name] || item.payload?.description;

          return (
            <div key={`${name}-${idx}`} className="flex flex-col text-xs">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-1.5">
                  <span
                    className="h-2 w-2 rounded-full ring-2 ring-white/10"
                    style={{ backgroundColor: color }}
                  />
                  <span className="font-medium text-[color:var(--color-text-secondary)]">
                    {name}
                  </span>
                </div>
                <div className="flex items-center gap-1.5 font-mono">
                  <span className="font-bold text-[color:var(--color-text-primary)]">
                    {formatter ? formatter(Number(val)) : val}
                  </span>
                  {percent && (
                    <span className="text-[10px] text-[color:var(--color-text-muted)]">
                      ({percent})
                    </span>
                  )}
                </div>
              </div>
              {desc && (
                <span className="mt-0.5 pl-3.5 text-[10px] leading-tight text-[color:var(--color-text-muted)]">
                  {desc}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

import type { AccessEvent } from "@/types/api";

export function riskDistribution(events: AccessEvent[]) {
  const counts = { LOW: 0, MEDIUM: 0, HIGH: 0 };
  for (const e of events) {
    if (e.risk_level) counts[e.risk_level] += 1;
  }
  return counts;
}

export function responseDistribution(events: AccessEvent[]) {
  const counts = { ORIGINAL: 0, MODIFIED: 0, DECOY: 0, unrecorded: 0 };
  for (const e of events) {
    if (e.response_mode) counts[e.response_mode] += 1;
    else counts.unrecorded += 1;
  }
  return counts;
}

/** Buckets events by calendar day using their real timestamps — nothing invented. */
export function dailyRiskTrend(events: AccessEvent[]) {
  const byDay = new Map<string, { day: string; LOW: number; MEDIUM: number; HIGH: number }>();
  for (const e of events) {
    if (!e.risk_level) continue;
    const day = new Date(e.timestamp).toISOString().slice(0, 10);
    if (!byDay.has(day)) byDay.set(day, { day, LOW: 0, MEDIUM: 0, HIGH: 0 });
    byDay.get(day)![e.risk_level] += 1;
  }
  return Array.from(byDay.values()).sort((a, b) => a.day.localeCompare(b.day));
}

export function dailyResponseTrend(events: AccessEvent[]) {
  const byDay = new Map<string, { day: string; ORIGINAL: number; MODIFIED: number; DECOY: number }>();
  for (const e of events) {
    if (!e.response_mode) continue;
    const day = new Date(e.timestamp).toISOString().slice(0, 10);
    if (!byDay.has(day)) byDay.set(day, { day, ORIGINAL: 0, MODIFIED: 0, DECOY: 0 });
    const bucket = byDay.get(day)!;
    if (e.response_mode === "ORIGINAL" || e.response_mode === "MODIFIED" || e.response_mode === "DECOY") {
      bucket[e.response_mode] += 1;
    }
  }
  return Array.from(byDay.values()).sort((a, b) => a.day.localeCompare(b.day));
}

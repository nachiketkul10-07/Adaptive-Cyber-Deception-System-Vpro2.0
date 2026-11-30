import { describe, expect, it } from "vitest";
import { dailyResponseTrend, dailyRiskTrend, responseDistribution, riskDistribution } from "@/features/access-logs/derive";
import type { AccessEvent } from "@/types/api";

function event(overrides: Partial<AccessEvent>): AccessEvent {
  return {
    username: "alice",
    device: "laptop-1",
    filename: "report.docx",
    timestamp: "2026-01-01T10:00:00Z",
    risk_score: 0.2,
    risk_level: "LOW",
    ...overrides,
  };
}

describe("riskDistribution", () => {
  it("counts events per risk level", () => {
    const events = [event({ risk_level: "LOW" }), event({ risk_level: "HIGH" }), event({ risk_level: "HIGH" })];
    expect(riskDistribution(events)).toEqual({ LOW: 1, MEDIUM: 0, HIGH: 2 });
  });

  it("returns all zeros for an empty list", () => {
    expect(riskDistribution([])).toEqual({ LOW: 0, MEDIUM: 0, HIGH: 0 });
  });
});

describe("responseDistribution", () => {
  it("buckets unrecorded response modes honestly instead of guessing", () => {
    const events = [event({ response_mode: "DECOY" }), event({ response_mode: undefined })];
    expect(responseDistribution(events)).toEqual({ ORIGINAL: 0, MODIFIED: 0, DECOY: 1, unrecorded: 1 });
  });
});

describe("dailyRiskTrend", () => {
  it("groups events by calendar day using their real timestamps", () => {
    const events = [
      event({ timestamp: "2026-01-02T09:00:00Z", risk_level: "HIGH" }),
      event({ timestamp: "2026-01-01T09:00:00Z", risk_level: "LOW" }),
      event({ timestamp: "2026-01-01T11:00:00Z", risk_level: "MEDIUM" }),
    ];
    expect(dailyRiskTrend(events)).toEqual([
      { day: "2026-01-01", LOW: 1, MEDIUM: 1, HIGH: 0 },
      { day: "2026-01-02", LOW: 0, MEDIUM: 0, HIGH: 1 },
    ]);
  });
});

describe("dailyResponseTrend", () => {
  it("groups events by calendar day and response mode", () => {
    const events = [
      event({ timestamp: "2026-01-02T09:00:00Z", response_mode: "DECOY" }),
      event({ timestamp: "2026-01-01T09:00:00Z", response_mode: "ORIGINAL" }),
      event({ timestamp: "2026-01-01T11:00:00Z", response_mode: "MODIFIED" }),
    ];
    expect(dailyResponseTrend(events)).toEqual([
      { day: "2026-01-01", ORIGINAL: 1, MODIFIED: 1, DECOY: 0 },
      { day: "2026-01-02", ORIGINAL: 0, MODIFIED: 0, DECOY: 1 },
    ]);
  });
});

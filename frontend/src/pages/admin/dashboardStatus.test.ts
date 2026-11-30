import { describe, expect, it } from "vitest";
import { getDashboardDataStatus } from "./dashboardStatus";

describe("getDashboardDataStatus", () => {
  it("reports connecting until each dashboard query has returned data", () => {
    expect(getDashboardDataStatus([
      { isLoading: false, isError: false, data: { count: 2 } },
      { isLoading: true, isError: false, data: undefined },
    ])).toBe("CONNECTING");
  });

  it("reports live data only after all dashboard queries succeed", () => {
    expect(getDashboardDataStatus([
      { isLoading: false, isError: false, data: { count: 2 } },
      { isLoading: false, isError: false, data: { count: 1 } },
    ])).toBe("LIVE DATA");
  });

  it("reports degraded data when any dashboard query fails", () => {
    expect(getDashboardDataStatus([
      { isLoading: false, isError: false, data: { count: 2 } },
      { isLoading: false, isError: true, data: undefined },
    ])).toBe("DATA DEGRADED");
  });
});

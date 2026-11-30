export type DashboardQueryState = {
  isLoading: boolean;
  isError: boolean;
  data: unknown;
};

export type DashboardDataStatus = "CONNECTING" | "LIVE DATA" | "DATA DEGRADED";

export function getDashboardDataStatus(queries: readonly DashboardQueryState[]): DashboardDataStatus {
  if (queries.some((query) => query.isError)) return "DATA DEGRADED";
  if (queries.every((query) => !query.isLoading && query.data !== undefined)) return "LIVE DATA";
  return "CONNECTING";
}

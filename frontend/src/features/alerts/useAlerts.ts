import { useQuery } from "@tanstack/react-query";
import { alertsApi } from "@/api/endpoints";

export function useAlerts() {
  return useQuery({
    queryKey: ["alerts"],
    queryFn: alertsApi.list,
    staleTime: 2_000,
    refetchInterval: 5_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
  });
}

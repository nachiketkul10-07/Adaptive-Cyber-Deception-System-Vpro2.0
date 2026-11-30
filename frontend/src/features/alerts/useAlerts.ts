import { useQuery } from "@tanstack/react-query";
import { alertsApi } from "@/api/endpoints";

export function useAlerts() {
  return useQuery({
    queryKey: ["alerts"],
    queryFn: alertsApi.list,
    staleTime: 15_000,
  });
}

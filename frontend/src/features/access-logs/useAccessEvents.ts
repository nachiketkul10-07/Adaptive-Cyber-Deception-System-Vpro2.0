import { useQuery } from "@tanstack/react-query";
import { accessEventsApi } from "@/api/endpoints";

export function useAccessEvents() {
  return useQuery({
    queryKey: ["access-events"],
    queryFn: accessEventsApi.list,
    staleTime: 2_000,
    refetchInterval: 4_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    retry: false,
  });
}

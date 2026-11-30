import { useQuery } from "@tanstack/react-query";
import { accessEventsApi } from "@/api/endpoints";

export function useAccessEvents() {
  return useQuery({
    queryKey: ["access-events"],
    queryFn: accessEventsApi.list,
    staleTime: 15_000,
    retry: false,
  });
}

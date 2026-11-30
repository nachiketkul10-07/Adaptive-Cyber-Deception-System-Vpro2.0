import { useQuery } from "@tanstack/react-query";
import { feedbackApi } from "@/api/endpoints";

export function useFeedback(enabled: boolean) {
  return useQuery({
    queryKey: ["feedback"],
    queryFn: feedbackApi.list,
    enabled,
    staleTime: 15_000,
    retry: false,
  });
}

import { useQuery } from "@tanstack/react-query";
import { trustApi } from "@/api/endpoints";

export function useTrust() {
  return useQuery({
    queryKey: ["trust"],
    queryFn: trustApi.list,
    staleTime: 30_000,
  });
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { usersApi } from "@/api/endpoints";
import type { UserCreateInput } from "@/types/api";

export function useUsers() {
  return useQuery({ queryKey: ["users"], queryFn: usersApi.list, staleTime: 15_000 });
}

export function useCreateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: UserCreateInput) => usersApi.create(input),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["users"] }),
  });
}

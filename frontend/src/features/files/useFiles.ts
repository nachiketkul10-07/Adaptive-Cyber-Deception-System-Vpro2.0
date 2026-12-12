import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { filesApi } from "@/api/endpoints";
import type { ProtectedFile } from "@/types/api";

export function useFiles() {
  return useQuery({ queryKey: ["files"], queryFn: filesApi.list, staleTime: 15_000 });
}

export function useRegisterFile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: Omit<ProtectedFile, "id">) => filesApi.create(input),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["files"] }),
  });
}

export function useUploadFile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      filename: string;
      content_base64: string;
      owner_department: string;
      sensitivity: number;
      file_type: string;
      access_scope?: string;
      status?: string;
    }) => filesApi.upload(input),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["files"] }),
  });
}

export function useDeleteFile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => filesApi.delete(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["files"] }),
  });
}

export function sensitivityLabel(value: number): "Low" | "Medium" | "High" {
  if (value >= 0.7) return "High";
  if (value >= 0.4) return "Medium";
  return "Low";
}

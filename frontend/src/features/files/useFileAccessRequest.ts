import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { timedFileRequestsApi } from "@/api/endpoints";
import { downloadBlob } from "@/lib/download";

export function formatCountdown(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function useTimedFileRequests() {
  const queryClient = useQueryClient();
  const [tickNow, setTickNow] = useState(() => Date.now());

  const mineQuery = useQuery({
    queryKey: ["file-requests", "mine"],
    queryFn: () => timedFileRequestsApi.mine(),
    refetchInterval: (query) => {
      const hasPending = query.state.data?.requests.some((r) => r.status === "PENDING_ADMIN");
      return hasPending ? 2500 : false;
    },
  });

  const hasPending = mineQuery.data?.requests.some((r) => r.status === "PENDING_ADMIN") ?? false;

  useEffect(() => {
    if (!hasPending) return;
    const id = window.setInterval(() => setTickNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [hasPending]);

  const createMutation = useMutation({
    mutationFn: (filename: string) => timedFileRequestsApi.create(filename, "Web Browser (ADCS Frontend)"),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["file-requests", "mine"] });
    },
  });

  const downloadMutation = useMutation({
    mutationFn: async ({ uuid, filename }: { uuid: string; filename: string }) => {
      const resp = await timedFileRequestsApi.download(uuid);
      const blob = await resp.blob();
      downloadBlob(blob, filename);
      void queryClient.invalidateQueries({ queryKey: ["file-requests", "mine"] });
      return { filename };
    },
  });

  const requests = (mineQuery.data?.requests ?? []).map((req) => {
    if (req.status !== "PENDING_ADMIN") return req;
    const expMs = Date.parse(req.expires_at);
    const liveRemaining = Number.isFinite(expMs) ? Math.max(0, Math.ceil((expMs - tickNow) / 1000)) : req.remaining_seconds;
    return { ...req, remaining_seconds: liveRemaining };
  });

  return {
    requests,
    isLoading: mineQuery.isLoading,
    refetch: mineQuery.refetch,
    requestAccess: createMutation,
    downloadResolved: downloadMutation,
  };
}

import { useMutation } from "@tanstack/react-query";
import { fileAccessApi } from "@/api/endpoints";
import { downloadBlob } from "@/lib/download";
import { useAuth } from "@/app/AuthContext";

export function useFileAccessRequest() {
  const { session } = useAuth();
  const username = session.status === "authenticated" ? session.user.username : "";

  return useMutation({
    mutationFn: async (filename: string) => {
      const { blob } = await fileAccessApi.request(filename, username, "Web Browser (ADCS Frontend)");
      downloadBlob(blob, filename);
      return { filename };
    },
  });
}

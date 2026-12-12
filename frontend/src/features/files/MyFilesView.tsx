import { useState } from "react";
import { Clock, Download, Send, ShieldAlert } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { fileAccessApi } from "@/api/endpoints";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useFiles } from "@/features/files/useFiles";
import { formatCountdown, useTimedFileRequests } from "@/features/files/useFileAccessRequest";
import { useAuth } from "@/app/AuthContext";
import { downloadBlob } from "@/lib/download";
import { useClientTable } from "@/lib/useClientTable";
import { ApiError } from "@/lib/apiError";
import type { ProtectedFile, TimedFileRequest } from "@/types/api";

// Note: normal users are not shown sensitivity, risk, or trust values —
// they can directly download their own department / ALL files when not suspicious,
// and are switched to per-file approval requests when suspicious.
export function MyFilesView() {
  const queryClient = useQueryClient();
  const { data, isLoading, isError, error, refetch } = useFiles();
  const { session, refresh } = useAuth();
  const { requests, requestAccess, downloadResolved } = useTimedFileRequests();
  const [downloadingFile, setDownloadingFile] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ file: string; ok: boolean; message: string } | null>(null);

  const isSuspicious = Boolean(data?.suspicious_mode);
  const preApprovedFiles = new Set(data?.pre_approved_files ?? []);
  const userDept = session.status === "authenticated" ? (session.user.department ?? "").trim().toLowerCase() : "";
  const username = session.status === "authenticated" ? session.user.username : "";

  const latestByFile = new Map<string, TimedFileRequest>();
  for (const r of requests) {
    if (!latestByFile.has(r.filename)) {
      latestByFile.set(r.filename, r);
    }
  }

  async function handleDirectDownload(file: ProtectedFile) {
    setFeedback(null);
    setDownloadingFile(file.filename);
    try {
      const { blob } = await fileAccessApi.request(file.filename, username, "Web Browser (ADCS Frontend)");
      downloadBlob(blob, file.filename);
      setFeedback({ file: file.filename, ok: true, message: "File downloaded." });
      void queryClient.invalidateQueries({ queryKey: ["files"] });
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setFeedback({ file: file.filename, ok: false, message: err.message });
        void queryClient.invalidateQueries({ queryKey: ["files"] });
        if (err.message.toLowerCase().includes("blocked")) {
          await refresh();
        }
        return;
      }
      setFeedback({ file: file.filename, ok: false, message: err instanceof ApiError ? err.message : "Download failed." });
    } finally {
      setDownloadingFile(null);
    }
  }

  async function handleRequest(file: ProtectedFile) {
    setFeedback(null);
    try {
      const created = await requestAccess.mutateAsync(file.filename);
      setFeedback({
        file: file.filename,
        ok: true,
        message: `Access request submitted (${created.request_uuid}). Waiting for administrator approval (${formatCountdown(created.remaining_seconds)}).`,
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 403 && err.message.toLowerCase().includes("blocked")) {
        setFeedback({ file: file.filename, ok: false, message: err.message });
        await refresh();
        return;
      }
      setFeedback({ file: file.filename, ok: false, message: err instanceof ApiError ? err.message : "Request failed." });
    }
  }

  async function handleDownload(req: TimedFileRequest) {
    setFeedback(null);
    try {
      await downloadResolved.mutateAsync({ uuid: req.request_uuid, filename: req.filename });
      setFeedback({ file: req.filename, ok: true, message: "File downloaded." });
    } catch (err) {
      setFeedback({ file: req.filename, ok: false, message: err instanceof ApiError ? err.message : "Download failed." });
    }
  }

  const columns: Column<ProtectedFile>[] = [
    { key: "filename", header: "File name", render: (r) => r.filename },
    { key: "type", header: "Type", render: (r) => <Chip>{r.file_type}</Chip> },
    { key: "department", header: "Department", render: (r) => r.owner_department },
    {
      key: "action",
      header: "Access Status",
      render: (r) => {
        const scope = (r.access_scope ?? "").trim().toUpperCase();
        const fileDept = (r.owner_department ?? "").trim().toLowerCase();
        const isOwnOrAll = scope === "ALL" || (Boolean(userDept) && fileDept === userDept);
        const isPreApproved = preApprovedFiles.has(r.filename);

        if (isPreApproved) {
          return (
            <Button
              size="sm"
              variant="primary"
              disabled={downloadingFile === r.filename}
              onClick={() => void handleDirectDownload(r)}
              title="One-time administrator pre-approval active"
            >
              <Download size={14} /> {downloadingFile === r.filename ? "Downloading…" : "Pre-Approved · Download"}
            </Button>
          );
        }

        if (!isSuspicious && isOwnOrAll) {
          return (
            <Button
              size="sm"
              variant="primary"
              disabled={downloadingFile === r.filename}
              onClick={() => void handleDirectDownload(r)}
            >
              <Download size={14} /> {downloadingFile === r.filename ? "Downloading…" : "Download"}
            </Button>
          );
        }

        const activeReq = latestByFile.get(r.filename);
        if (activeReq?.status === "PENDING_ADMIN") {
          return (
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 font-mono text-xs text-amber-300">
                <Clock size={12} /> Awaiting Admin ({formatCountdown(activeReq.remaining_seconds)})
              </span>
            </div>
          );
        }
        if (activeReq && (activeReq.status === "APPROVED" || activeReq.status === "TIMED_OUT_RESOLVED") && !activeReq.downloaded) {
          return (
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="primary"
                disabled={downloadResolved.isPending}
                onClick={() => void handleDownload(activeReq)}
              >
                <Download size={14} /> Download File
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={requestAccess.isPending}
                onClick={() => void handleRequest(r)}
              >
                <Send size={13} /> New Request
              </Button>
            </div>
          );
        }
        return (
          <div className="flex items-center gap-2">
            {activeReq?.status === "DENIED" && (
              <span className="text-xs font-medium text-red-400">Denied</span>
            )}
            <Button size="sm" variant="secondary" disabled={requestAccess.isPending} onClick={() => void handleRequest(r)}>
              <Send size={14} /> Request access
            </Button>
          </div>
        );
      },
    },
  ];

  const table = useClientTable(data?.files ?? [], (row, q) => row.filename.toLowerCase().includes(q));

  if (isLoading) return <LoadingState label="Loading files…" />;
  if (isError) {
    return <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />;
  }

  return (
    <Card className="p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <SearchInput value={table.query} onChange={table.setQuery} placeholder="Search files…" />
        {isSuspicious ? (
          <span className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs font-medium text-amber-300">
            <ShieldAlert size={14} /> Security review active — administrator approval required for each file.
          </span>
        ) : (
          <span className="text-xs text-[color:var(--color-text-muted)]">
            Direct download enabled for your department &amp; organization-wide files.
          </span>
        )}
      </div>
      {feedback && (
        <p className={`mb-3 text-sm ${feedback.ok ? "text-[color:var(--color-success-400)]" : "text-[color:var(--color-critical-400)]"}`}>
          {feedback.file}: {feedback.message}
        </p>
      )}
      {table.total === 0 ? (
        <EmptyState description="No files are available to you yet." />
      ) : (
        <>
          <DataTable columns={columns} rows={table.rows} getRowKey={(r) => r.id} />
          <Pagination page={table.page} totalPages={table.totalPages} onChange={table.setPage} />
        </>
      )}
    </Card>
  );
}

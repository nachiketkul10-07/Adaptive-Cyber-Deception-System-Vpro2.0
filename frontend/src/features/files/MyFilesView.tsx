import { useState } from "react";
import { Download } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useFiles } from "@/features/files/useFiles";
import { useFileAccessRequest } from "@/features/files/useFileAccessRequest";
import { useAuth } from "@/app/AuthContext";
import { useClientTable } from "@/lib/useClientTable";
import { ApiError } from "@/lib/apiError";
import type { ProtectedFile } from "@/types/api";

// Note: normal users are not shown sensitivity, risk, or trust values —
// only what they need to decide which file to request.
export function MyFilesView() {
  const { data, isLoading, isError, error, refetch } = useFiles();
  const { refresh } = useAuth();
  const request = useFileAccessRequest();
  const [feedback, setFeedback] = useState<{ file: string; ok: boolean; message: string } | null>(null);

  async function handleRequest(file: ProtectedFile) {
    setFeedback(null);
    try {
      await request.mutateAsync(file.filename);
      setFeedback({ file: file.filename, ok: true, message: "Request processed. Check your downloads." });
    } catch (err) {
      if (err instanceof ApiError && err.status === 403 && err.message.toLowerCase().includes("blocked")) {
        setFeedback({ file: file.filename, ok: false, message: err.message });
        await refresh();
        return;
      }
      setFeedback({ file: file.filename, ok: false, message: err instanceof ApiError ? err.message : "Request failed." });
    }
  }

  const columns: Column<ProtectedFile>[] = [
    { key: "filename", header: "File name", render: (r) => r.filename },
    { key: "type", header: "Type", render: (r) => <Chip>{r.file_type}</Chip> },
    { key: "department", header: "Department", render: (r) => r.owner_department },
    {
      key: "action",
      header: "",
      render: (r) => (
        <Button size="sm" variant="secondary" disabled={request.isPending} onClick={() => void handleRequest(r)}>
          <Download size={14} /> Request access
        </Button>
      ),
    },
  ];

  const table = useClientTable(data?.files ?? [], (row, q) => row.filename.toLowerCase().includes(q));

  if (isLoading) return <LoadingState label="Loading files…" />;
  if (isError) {
    return <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />;
  }

  return (
    <Card className="p-4 sm:p-5">
      <div className="mb-4">
        <SearchInput value={table.query} onChange={table.setQuery} placeholder="Search files…" />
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

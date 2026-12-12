import { useMemo, useState } from "react";
import { Download, Eye, FileLock2, FilePlus2, Play, Trash2 } from "lucide-react";
import { filesApi } from "@/api/endpoints";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useDeleteFile, useFiles, sensitivityLabel } from "@/features/files/useFiles";
import { RegisterFileDialog } from "@/features/files/RegisterFileDialog";
import { ProjectSimulationModal } from "@/features/demo/ProjectSimulationModal";
import { downloadBlob } from "@/lib/download";
import { useClientTable } from "@/lib/useClientTable";
import { ApiError } from "@/lib/apiError";
import type { ProtectedFile } from "@/types/api";

function SensitivityBadge({ score }: { score: number }) {
  const label = sensitivityLabel(score);
  let colorClass = "border-[color:var(--color-primary-500)]/30 bg-[color:var(--color-primary-500)]/10 text-[color:var(--color-primary-400)]";
  if (score >= 0.8) {
    colorClass = "border-[color:var(--color-critical-500)]/30 bg-[color:var(--color-critical-500)]/10 text-[color:var(--color-critical-400)] shadow-[var(--shadow-glow-critical)]";
  } else if (score >= 0.5) {
    colorClass = "border-[color:var(--color-secondary-500)]/30 bg-[color:var(--color-secondary-500)]/10 text-[color:var(--color-secondary-400)]";
  }

  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold font-mono ${colorClass}`}>
      {label} <span className="opacity-75 text-[10px]">({score.toFixed(2)})</span>
    </span>
  );
}

export function ProtectedFilesView() {
  const { data, isLoading, isError, error, refetch } = useFiles();
  const deleteFile = useDeleteFile();
  const [registerOpen, setRegisterOpen] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const [sensitivityFilter, setSensitivityFilter] = useState<string>("ALL");
  const [previewFile, setPreviewFile] = useState<{
    file_id: number;
    filename: string;
    file_type: string;
    owner_department: string;
    sensitivity: number;
    access_scope: string;
    size_bytes: number;
    is_binary: boolean;
    text_preview: string | null;
  } | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ProtectedFile | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  async function handleViewFile(file: ProtectedFile) {
    setPreviewError(null);
    setPreviewLoading(true);
    setPreviewFile({
      file_id: file.id,
      filename: file.filename,
      file_type: file.file_type,
      owner_department: file.owner_department,
      sensitivity: file.sensitivity,
      access_scope: file.access_scope ?? "ALL",
      size_bytes: 0,
      is_binary: false,
      text_preview: null,
    });
    try {
      const details = await filesApi.preview(file.id);
      setPreviewFile(details);
    } catch (err) {
      setPreviewError(err instanceof ApiError ? err.message : "Could not load file preview.");
    } finally {
      setPreviewLoading(false);
    }
  }

  async function handleDownloadOriginal(fileId: number, filename: string) {
    try {
      const res = await filesApi.downloadOriginal(fileId);
      const blob = await res.blob();
      downloadBlob(blob, filename);
    } catch (err) {
      setPreviewError(err instanceof ApiError ? err.message : "Download failed.");
    }
  }

  async function handleConfirmDelete() {
    if (!deleteTarget) return;
    setDeleteError(null);
    try {
      await deleteFile.mutateAsync(deleteTarget.id);
      setDeleteTarget(null);
    } catch (err) {
      setDeleteError(err instanceof ApiError ? err.message : "Could not remove file.");
    }
  }

  const columns: Column<ProtectedFile>[] = [
    {
      key: "filename",
      header: "File Name",
      render: (r) => (
        <div className="flex items-center gap-2.5">
          <FileLock2 size={16} className="text-[color:var(--color-primary-400)] shrink-0" />
          <span className="font-semibold text-[color:var(--color-text-primary)]">{r.filename}</span>
        </div>
      ),
    },
    { key: "type", header: "Format", render: (r) => <Chip>{r.file_type}</Chip> },
    { key: "department", header: "Owner Department", render: (r) => <span className="font-medium text-[color:var(--color-text-secondary)]">{r.owner_department}</span> },
    { key: "scope", header: "Access Scope", render: (r) => <Chip>{r.access_scope ?? "ALL"}</Chip> },
    { key: "sensitivity", header: "Sensitivity Score", render: (r) => <SensitivityBadge score={r.sensitivity} /> },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Button size="sm" variant="secondary" onClick={() => void handleViewFile(r)} title="View uploaded file">
            <Eye size={13} /> View
          </Button>
          <Button
            size="sm"
            variant="danger"
            onClick={() => {
              setDeleteError(null);
              setDeleteTarget(r);
            }}
            title="Remove uploaded file"
          >
            <Trash2 size={13} /> Remove
          </Button>
        </div>
      ),
    },
  ];

  const filteredFiles = useMemo(() => {
    const files = data?.files;
    if (!files) return [];
    if (sensitivityFilter === "ALL") return files;
    if (sensitivityFilter === "HIGH") return files.filter((f) => f.sensitivity >= 0.8);
    if (sensitivityFilter === "MED") return files.filter((f) => f.sensitivity >= 0.5 && f.sensitivity < 0.8);
    if (sensitivityFilter === "LOW") return files.filter((f) => f.sensitivity < 0.5);
    return files;
  }, [data, sensitivityFilter]);

  const table = useClientTable(filteredFiles, (row, q) => row.filename.toLowerCase().includes(q) || row.owner_department.toLowerCase().includes(q));

  return (
    <div className="flex flex-col gap-6">
      {/* View Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[color:var(--color-border-subtle)] pb-4">
        <div>
          <div className="flex items-center gap-2">
            <FileLock2 size={22} className="text-[color:var(--color-primary-400)]" />
            <h1 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">Protected Files</h1>
          </div>
          <p className="text-xs text-[color:var(--color-text-muted)] mt-1">Repository of protected files and deception policy rules.</p>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="secondary" onClick={() => setDemoOpen(true)} className="gap-2">
            <Play size={15} /> Run Simulation
          </Button>
          <Button size="sm" onClick={() => setRegisterOpen(true)} className="gap-2 shadow-[var(--shadow-glow-primary)]">
            <FilePlus2 size={15} /> Upload / Register File
          </Button>
        </div>
      </div>

      <Card className="p-5">
        {isLoading ? (
          <LoadingState label="Loading protected files…" />
        ) : isError ? (
          <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />
        ) : (
          <>
            {/* Table Controls */}
            <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="w-full sm:w-72">
                <SearchInput value={table.query} onChange={table.setQuery} placeholder="Search filename or department…" />
              </div>
              <div className="flex items-center gap-2">
                <label htmlFor="sens-filter" className="text-xs text-[color:var(--color-text-muted)]">Sensitivity:</label>
                <select
                  id="sens-filter"
                  value={sensitivityFilter}
                  onChange={(e) => setSensitivityFilter(e.target.value)}
                  className="rounded-[var(--radius-md)] border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] px-3 py-1.5 text-xs text-[color:var(--color-text-primary)] focus:border-[color:var(--color-border-accent)] focus:outline-none"
                >
                  <option value="ALL">All Sensitivity Levels</option>
                  <option value="HIGH">High (&gt;= 0.8)</option>
                  <option value="MED">Medium (0.5 - 0.79)</option>
                  <option value="LOW">Low (&lt; 0.5)</option>
                </select>
              </div>
            </div>

            {table.total === 0 ? (
              <EmptyState description="No protected files match the search filter." />
            ) : (
              <>
                <DataTable columns={columns} rows={table.rows} getRowKey={(r) => r.id} />
                <div className="mt-4 flex flex-col sm:flex-row items-center justify-between gap-3">
                  <span className="text-xs text-[color:var(--color-text-muted)]">
                    Showing {table.rows.length} of {table.total} files
                  </span>
                  <Pagination page={table.page} totalPages={table.totalPages} onChange={table.setPage} />
                </div>
              </>
            )}
          </>
        )}
      </Card>

      <RegisterFileDialog open={registerOpen} onClose={() => setRegisterOpen(false)} />
      {demoOpen && <ProjectSimulationModal open={demoOpen} onClose={() => setDemoOpen(false)} />}

      <Modal
        open={previewFile !== null}
        onClose={() => setPreviewFile(null)}
        title={previewFile ? `View File: ${previewFile.filename}` : "View File"}
        footer={
          <>
            <Button variant="secondary" size="sm" onClick={() => setPreviewFile(null)}>
              Close
            </Button>
            {previewFile && (
              <Button
                size="sm"
                onClick={() => void handleDownloadOriginal(previewFile.file_id, previewFile.filename)}
              >
                <Download size={14} /> Download Original
              </Button>
            )}
          </>
        }
      >
        {previewFile && (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-3">
              <div><span className="text-[color:var(--color-text-muted)]">Department:</span> <strong>{previewFile.owner_department}</strong></div>
              <div><span className="text-[color:var(--color-text-muted)]">Access Scope:</span> <strong className="font-mono">{previewFile.access_scope}</strong></div>
              <div><span className="text-[color:var(--color-text-muted)]">Format:</span> <strong className="uppercase">{previewFile.file_type}</strong></div>
              <div><span className="text-[color:var(--color-text-muted)]">Size:</span> <strong className="font-mono">{previewFile.size_bytes.toLocaleString()} bytes</strong></div>
            </div>
            {previewLoading ? (
              <LoadingState label="Loading file preview…" />
            ) : previewError ? (
              <p className="text-sm text-[color:var(--color-critical-400)]">{previewError}</p>
            ) : previewFile.is_binary ? (
              <div className="rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4 text-center text-[color:var(--color-text-muted)]">
                Binary document ({previewFile.file_type.toUpperCase()}). Click <strong>Download Original</strong> below to open the uploaded file.
              </div>
            ) : (
              <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-lg border border-[color:var(--color-border-subtle)] bg-black/40 p-3 font-mono text-[11px] text-[color:var(--color-text-primary)]">
                {previewFile.text_preview || "(Empty file)"}
              </pre>
            )}
          </div>
        )}
      </Modal>

      <Modal
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        title="Remove Protected File"
        footer={
          <>
            <Button variant="secondary" size="sm" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              disabled={deleteFile.isPending}
              onClick={() => void handleConfirmDelete()}
            >
              {deleteFile.isPending ? "Removing…" : "Remove File"}
            </Button>
          </>
        }
      >
        {deleteTarget && (
          <div className="space-y-2 text-sm">
            <p className="text-[color:var(--color-text-secondary)]">
              Are you sure you want to remove <strong className="font-mono text-[color:var(--color-text-primary)]">{deleteTarget.filename}</strong> ({deleteTarget.owner_department})?
            </p>
            <p className="text-xs text-[color:var(--color-text-muted)]">
              This removes the protected file registration and deletes the uploaded file from protected storage.
            </p>
            {deleteError && <p className="text-xs text-[color:var(--color-critical-400)]">{deleteError}</p>}
          </div>
        )}
      </Modal>
    </div>
  );
}

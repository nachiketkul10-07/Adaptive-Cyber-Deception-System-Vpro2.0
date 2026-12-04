import { useMemo, useState } from "react";
import { FileLock2, FilePlus2, Play } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useFiles, sensitivityLabel } from "@/features/files/useFiles";
import { RegisterFileDialog } from "@/features/files/RegisterFileDialog";
import { ProjectSimulationModal } from "@/features/demo/ProjectSimulationModal";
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
  { key: "sensitivity", header: "Sensitivity Score", render: (r) => <SensitivityBadge score={r.sensitivity} /> },
];

export function ProtectedFilesView() {
  const { data, isLoading, isError, error, refetch } = useFiles();
  const [registerOpen, setRegisterOpen] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const [sensitivityFilter, setSensitivityFilter] = useState<string>("ALL");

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
    </div>
  );
}

import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Clock, Download, Fingerprint } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormField";
import { formatCountdown, useTimedFileRequests } from "@/features/files/useFileAccessRequest";
import { useAuth } from "@/app/AuthContext";
import { ApiError } from "@/lib/apiError";

export function FileAccessView() {
  const [searchParams] = useSearchParams();
  const { refresh } = useAuth();
  const [filename, setFilename] = useState(searchParams.get("file") ?? "");
  const [result, setResult] = useState<{ ok: boolean; message: string } | null>(null);
  const { requests, requestAccess, downloadResolved } = useTimedFileRequests();

  const matchingReq = requests.find((r) => r.filename === filename.trim()) ?? requests[0] ?? null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setResult(null);
    try {
      const created = await requestAccess.mutateAsync(filename.trim());
      setResult({
        ok: true,
        message: `Access request submitted (${created.request_uuid}). Approval timer started (${formatCountdown(created.remaining_seconds)}).`,
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 403 && err.message.toLowerCase().includes("blocked")) {
        setResult({ ok: false, message: err.message });
        await refresh();
        return;
      }
      setResult({ ok: false, message: err instanceof ApiError ? err.message : "Request failed." });
    }
  }

  return (
    <div className="space-y-5">
      <Card className="max-w-lg p-5">
        <p className="mb-4 text-sm text-[color:var(--color-text-muted)]">
          Enter the name of a protected file. Your request is routed for administrator approval with a live timer; if an administrator is unavailable when the timer ends, ADCS resolves access automatically.
        </p>
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <FormField label="File name" htmlFor="access-filename">
            <Input id="access-filename" value={filename} onChange={(e) => setFilename(e.target.value)} placeholder="e.g. financial_report.xlsx" required />
          </FormField>
          <Button type="submit" disabled={requestAccess.isPending}>
            <Fingerprint size={16} />
            {requestAccess.isPending ? "Submitting…" : "Request Access"}
          </Button>
          {result && (
            <p className={`text-sm ${result.ok ? "text-[color:var(--color-success-400)]" : "text-[color:var(--color-critical-400)]"}`}>{result.message}</p>
          )}
        </form>
      </Card>

      {matchingReq && (
        <Card className="max-w-lg p-5">
          <h3 className="mb-2 text-sm font-semibold text-[color:var(--color-text-primary)]">
            Latest Request: <span className="font-mono text-[color:var(--color-primary-400)]">{matchingReq.filename}</span>
          </h3>
          {matchingReq.status === "PENDING_ADMIN" && (
            <div className="flex items-center gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-300">
              <Clock size={15} />
              <span>Waiting for Administrator approval — Time remaining: <strong className="font-mono">{formatCountdown(matchingReq.remaining_seconds)}</strong></span>
            </div>
          )}
          {(matchingReq.status === "APPROVED" || matchingReq.status === "TIMED_OUT_RESOLVED") && (
            <div className="flex items-center justify-between gap-3 rounded-lg border border-teal-500/40 bg-teal-500/10 p-3 text-xs">
              <span className="text-teal-200">Your file request is ready for download.</span>
              <Button
                size="sm"
                variant="primary"
                disabled={downloadResolved.isPending}
                onClick={() => void downloadResolved.mutateAsync({ uuid: matchingReq.request_uuid, filename: matchingReq.filename })}
              >
                <Download size={14} /> Download
              </Button>
            </div>
          )}
          {matchingReq.status === "DENIED" && (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
              Access request was denied{matchingReq.admin_note ? `: ${matchingReq.admin_note}` : "."}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}

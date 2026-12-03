import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Fingerprint } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormField";
import { useFileAccessRequest } from "@/features/files/useFileAccessRequest";
import { useAuth } from "@/app/AuthContext";
import { ApiError } from "@/lib/apiError";

export function FileAccessView() {
  const [searchParams] = useSearchParams();
  const { refresh } = useAuth();
  const [filename, setFilename] = useState(searchParams.get("file") ?? "");
  const [result, setResult] = useState<{ ok: boolean; message: string } | null>(null);
  const request = useFileAccessRequest();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setResult(null);
    try {
      await request.mutateAsync(filename);
      setResult({ ok: true, message: "Your request was processed. The file has been downloaded." });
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
    <Card className="max-w-lg p-5">
      <p className="mb-4 text-sm text-[color:var(--color-text-muted)]">
        Enter the name of a file you've been granted access to. ADCS mediates every request through its security engine before
        anything is returned to you.
      </p>
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <FormField label="File name" htmlFor="access-filename">
          <Input id="access-filename" value={filename} onChange={(e) => setFilename(e.target.value)} placeholder="e.g. financial_report.xlsx" required />
        </FormField>
        <Button type="submit" disabled={request.isPending}>
          <Fingerprint size={16} />
          {request.isPending ? "Requesting…" : "Request Access"}
        </Button>
        {result && (
          <p className={`text-sm ${result.ok ? "text-[color:var(--color-success-400)]" : "text-[color:var(--color-critical-400)]"}`}>{result.message}</p>
        )}
      </form>
    </Card>
  );
}

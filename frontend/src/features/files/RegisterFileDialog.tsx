import { useState } from "react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormField";
import { useRegisterFile } from "@/features/files/useFiles";
import { ApiError } from "@/lib/apiError";

const initial = { filename: "", owner_department: "", sensitivity: "0.5", file_type: "", access_scope: "ALL" };

export function RegisterFileDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form, setForm] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const registerFile = useRegisterFile();

  function handleClose() {
    setForm(initial);
    setError(null);
    onClose();
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await registerFile.mutateAsync({ ...form, sensitivity: Number(form.sensitivity) });
      handleClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message || "Could not register file." : "Could not register file.");
    }
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Register protected file"
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={handleClose} type="button">
            Cancel
          </Button>
          <Button size="sm" type="submit" form="register-file-form" disabled={registerFile.isPending}>
            {registerFile.isPending ? "Registering…" : "Register"}
          </Button>
        </>
      }
    >
      <form id="register-file-form" onSubmit={handleSubmit} className="flex flex-col gap-4">
        <FormField label="Filename" htmlFor="new-filename">
          <Input id="new-filename" value={form.filename} onChange={(e) => setForm({ ...form, filename: e.target.value })} placeholder="e.g. demo.txt" required />
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-[color:var(--color-text-muted)]">
            <span>Available samples:</span>
            {[
              { name: "demo.txt", dept: "Finance", type: "txt", sens: "0.85" },
              { name: "synthetic-personnel-record.txt", dept: "Human Resources", type: "txt", sens: "0.90" },
              { name: "q3-financial-report.csv", dept: "Finance", type: "csv", sens: "0.70" },
            ].map((sample) => (
              <button
                key={sample.name}
                type="button"
                onClick={() => setForm({ filename: sample.name, owner_department: sample.dept, file_type: sample.type, sensitivity: sample.sens, access_scope: "ALL" })}
                className="rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] px-1.5 py-0.5 text-[11px] font-mono text-[color:var(--color-primary-400)] hover:bg-[color:var(--color-surface-3)]"
              >
                {sample.name}
              </button>
            ))}
          </div>
        </FormField>
        <FormField label="Owner department" htmlFor="new-owner-department">
          <Input id="new-owner-department" value={form.owner_department} onChange={(e) => setForm({ ...form, owner_department: e.target.value })} required />
        </FormField>
        <FormField label="File type" htmlFor="new-file-type">
          <Input id="new-file-type" value={form.file_type} onChange={(e) => setForm({ ...form, file_type: e.target.value })} placeholder="e.g. docx, xlsx, pdf" required />
        </FormField>
        <FormField label="Sensitivity (0.0–1.0)" htmlFor="new-sensitivity">
          <Input
            id="new-sensitivity"
            type="number"
            min={0}
            max={1}
            step={0.05}
            value={form.sensitivity}
            onChange={(e) => setForm({ ...form, sensitivity: e.target.value })}
            required
          />
        </FormField>
        <FormField label="Access scope" htmlFor="new-access-scope">
          <Input id="new-access-scope" value={form.access_scope} onChange={(e) => setForm({ ...form, access_scope: e.target.value })} placeholder="ALL, DEPARTMENT, USER:name, ROLE:ANALYST" required />
        </FormField>
        {error && <p className="text-sm text-[color:var(--color-critical-400)]">{error}</p>}
      </form>
    </Modal>
  );
}

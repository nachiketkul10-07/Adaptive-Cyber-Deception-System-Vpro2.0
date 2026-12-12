import { useState } from "react";
import { Upload } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { FormField, Input, Select } from "@/components/ui/FormField";
import { useRegisterFile, useUploadFile } from "@/features/files/useFiles";
import {
  CORPORATE_DEPARTMENTS,
  FILE_ACCESS_SCOPE_OPTIONS,
  FILE_TYPE_OPTIONS,
} from "@/features/users/userOptions";
import { ApiError } from "@/lib/apiError";

const initial = {
  filename: "",
  owner_department: "Security",
  sensitivity: "0.8",
  file_type: "txt",
  access_scope: "ALL",
  custom_user_scope: "",
};

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

export function RegisterFileDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form, setForm] = useState(initial);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const registerFile = useRegisterFile();
  const uploadFile = useUploadFile();
  const isBusy = registerFile.isPending || uploadFile.isPending;

  function handleClose() {
    setForm(initial);
    setSelectedFile(null);
    setError(null);
    onClose();
  }

  function handleFilePick(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0] ?? null;
    setSelectedFile(file);
    if (file) {
      const ext = file.name.includes(".") ? file.name.split(".").pop()?.toLowerCase() ?? "txt" : "txt";
      setForm((prev) => ({
        ...prev,
        filename: file.name,
        file_type: ext,
        owner_department: prev.owner_department || "Security",
      }));
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const resolvedScope =
      form.access_scope === "CUSTOM_USER"
        ? `USER:${form.custom_user_scope.trim().replace(/^USER:/i, "")}`
        : form.access_scope.trim() || "ALL";
    if (form.access_scope === "CUSTOM_USER" && !form.custom_user_scope.trim()) {
      setError("Please enter a username for the USER:<username> access scope.");
      return;
    }
    try {
      if (selectedFile) {
        const buffer = await selectedFile.arrayBuffer();
        const content_base64 = arrayBufferToBase64(buffer);
        await uploadFile.mutateAsync({
          filename: form.filename.trim() || selectedFile.name,
          content_base64,
          owner_department: form.owner_department.trim(),
          sensitivity: Number(form.sensitivity),
          file_type: form.file_type.trim() || "txt",
          access_scope: resolvedScope,
        });
      } else {
        await registerFile.mutateAsync({
          filename: form.filename.trim(),
          owner_department: form.owner_department.trim(),
          file_type: form.file_type.trim() || "txt",
          sensitivity: Number(form.sensitivity),
          access_scope: resolvedScope,
        });
      }
      handleClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message || "Could not protect file." : "Could not protect file.");
    }
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Upload or register protected file"
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={handleClose} type="button">
            Cancel
          </Button>
          <Button size="sm" type="submit" form="register-file-form" disabled={isBusy}>
            {isBusy ? "Saving…" : selectedFile ? "Upload & Protect" : "Register"}
          </Button>
        </>
      }
    >
      <form id="register-file-form" onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="rounded-lg border border-dashed border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-2)] p-3">
          <label htmlFor="upload-protected-file" className="flex cursor-pointer items-center gap-2.5 text-xs font-medium text-[color:var(--color-text-primary)]">
            <Upload size={16} className="text-[color:var(--color-primary-400)]" />
            <span>{selectedFile ? `Selected: ${selectedFile.name} (${Math.max(1, Math.round(selectedFile.size / 1024))} KB)` : "Choose any file from your computer to upload & protect"}</span>
          </label>
          <input
            id="upload-protected-file"
            type="file"
            onChange={handleFilePick}
            className="mt-2 block w-full text-xs text-[color:var(--color-text-muted)] file:mr-3 file:rounded file:border-0 file:bg-[color:var(--color-primary-500)]/15 file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-[color:var(--color-primary-400)] hover:file:bg-[color:var(--color-primary-500)]/25"
          />
        </div>

        <FormField label="Filename" htmlFor="new-filename">
          <Input id="new-filename" value={form.filename} onChange={(e) => setForm({ ...form, filename: e.target.value })} placeholder="e.g. payroll_2026.csv" required />
          {!selectedFile && (
            <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-[color:var(--color-text-muted)]">
              <span>Or register server sample:</span>
              {[
                { name: "demo.txt", dept: "Finance", type: "txt", sens: "0.85" },
                { name: "synthetic-personnel-record.txt", dept: "Human Resources", type: "txt", sens: "0.90" },
                { name: "q3-financial-report.csv", dept: "Finance", type: "csv", sens: "0.70" },
              ].map((sample) => (
                <button
                  key={sample.name}
                  type="button"
                  onClick={() => setForm({ ...initial, filename: sample.name, owner_department: sample.dept, file_type: sample.type, sensitivity: sample.sens, access_scope: "ALL" })}
                  className="rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-2)] px-1.5 py-0.5 text-[11px] font-mono text-[color:var(--color-primary-400)] hover:bg-[color:var(--color-surface-3)]"
                >
                  {sample.name}
                </button>
              ))}
            </div>
          )}
        </FormField>
        <FormField label="Owner department" htmlFor="new-owner-department">
          <Select
            id="new-owner-department"
            value={form.owner_department}
            onChange={(e) => setForm({ ...form, owner_department: e.target.value })}
            required
          >
            {CORPORATE_DEPARTMENTS.map((dept) => (
              <option key={dept} value={dept}>
                {dept}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField label="File type" htmlFor="new-file-type">
          <Select
            id="new-file-type"
            value={FILE_TYPE_OPTIONS.includes(form.file_type as (typeof FILE_TYPE_OPTIONS)[number]) ? form.file_type : "txt"}
            onChange={(e) => setForm({ ...form, file_type: e.target.value })}
            required
          >
            {FILE_TYPE_OPTIONS.map((ext) => (
              <option key={ext} value={ext}>
                {ext.toUpperCase()} (.{ext})
              </option>
            ))}
          </Select>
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
          <Select
            id="new-access-scope"
            value={form.access_scope}
            onChange={(e) => setForm({ ...form, access_scope: e.target.value })}
            required
          >
            {FILE_ACCESS_SCOPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
        </FormField>
        {form.access_scope === "CUSTOM_USER" && (
          <FormField label="Target username (USER:<username>)" htmlFor="new-custom-user-scope">
            <Input
              id="new-custom-user-scope"
              value={form.custom_user_scope}
              onChange={(e) => setForm({ ...form, custom_user_scope: e.target.value })}
              placeholder="e.g. alice.chen"
              required
            />
          </FormField>
        )}
        {error && <p className="text-sm text-[color:var(--color-critical-400)]">{error}</p>}
      </form>
    </Modal>
  );
}
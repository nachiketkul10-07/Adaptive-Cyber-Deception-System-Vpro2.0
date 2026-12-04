import { useRef, useState } from "react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormField";
import { useRegisterFile, useUploadFile } from "@/features/files/useFiles";
import { ApiError } from "@/lib/apiError";

const MAX_FILE_UPLOAD_BYTES = 25 * 1024 * 1024;
const initial = { filename: "", owner_department: "", sensitivity: "0.5", file_type: "", access_scope: "ALL" };

export function RegisterFileDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form, setForm] = useState(initial);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [mode, setMode] = useState<"upload" | "register">("upload");
  const [error, setError] = useState<string | null>(null);
  const formElementRef = useRef<HTMLFormElement>(null);
  const uploadFile = useUploadFile();
  const registerFile = useRegisterFile();

  function handleClose() {
    setForm(initial);
    setSelectedFile(null);
    setMode("upload");
    formElementRef.current?.reset();
    setError(null);
    onClose();
  }

  function changeMode(nextMode: "upload" | "register") {
    setMode(nextMode);
    setSelectedFile(null);
    setError(null);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      if (mode === "upload") {
        if (!selectedFile) {
          setError("Choose a file to upload.");
          return;
        }
        if (selectedFile.size > MAX_FILE_UPLOAD_BYTES) {
          setError("File exceeds the 25 MiB upload limit.");
          return;
        }
        await uploadFile.mutateAsync({
          file: selectedFile,
          owner_department: form.owner_department,
          sensitivity: Number(form.sensitivity),
          access_scope: form.access_scope,
        });
      } else {
        await registerFile.mutateAsync({
          ...form,
          sensitivity: Number(form.sensitivity),
        });
      }
      handleClose();
    } catch (err) {
      const action = mode === "upload" ? "upload" : "register";
      setError(err instanceof ApiError ? err.message || `Could not ${action} file.` : `Could not ${action} file.`);
    }
  }

  const isPending = uploadFile.isPending || registerFile.isPending;
  return (
    <Modal
      open={open}
      onClose={handleClose}
      title={mode === "upload" ? "Upload protected file" : "Register existing protected file"}
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={handleClose} type="button">
            Cancel
          </Button>
          <Button size="sm" type="submit" form="register-file-form" disabled={isPending}>
            {isPending ? "Working…" : mode === "upload" ? "Upload and register" : "Register"}
          </Button>
        </>
      }
    >
      <form ref={formElementRef} id="register-file-form" onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="flex gap-2">
          <Button
            type="button"
            size="sm"
            variant={mode === "upload" ? "primary" : "secondary"}
            onClick={() => changeMode("upload")}
          >
            Upload from computer
          </Button>
          <Button
            type="button"
            size="sm"
            variant={mode === "register" ? "primary" : "secondary"}
            onClick={() => changeMode("register")}
          >
            Register existing file
          </Button>
        </div>
        {mode === "upload" ? (
          <FormField label="File" htmlFor="new-file">
            <Input
              id="new-file"
              type="file"
              accept=".txt,.csv,.docx,.xlsx,.pdf"
              onChange={(e) => {
                const file = e.target.files?.[0] ?? null;
                setSelectedFile(file);
                if (file) {
                  setForm((current) => ({
                    ...current,
                    filename: file.name,
                    file_type: file.name.split(".").pop()?.toLowerCase() ?? "",
                  }));
                }
              }}
              required
            />
            <p className="text-xs text-[color:var(--color-text-muted)]">
              TXT, CSV, DOCX, XLSX, or PDF. Maximum size: 25 MiB.
            </p>
          </FormField>
        ) : (
          <>
            <FormField label="Filename" htmlFor="new-filename">
              <Input id="new-filename" value={form.filename} onChange={(e) => setForm({ ...form, filename: e.target.value })} required />
            </FormField>
            <FormField label="File type" htmlFor="new-file-type">
              <Input id="new-file-type" value={form.file_type} onChange={(e) => setForm({ ...form, file_type: e.target.value })} placeholder="e.g. txt, csv, docx" required />
            </FormField>
          </>
        )}
        <FormField label="Owner department" htmlFor="new-owner-department">
          <Input id="new-owner-department" value={form.owner_department} onChange={(e) => setForm({ ...form, owner_department: e.target.value })} required />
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

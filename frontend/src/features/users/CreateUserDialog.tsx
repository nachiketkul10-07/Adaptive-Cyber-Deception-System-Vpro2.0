import { useState } from "react";
import { Copy, Check, ShieldCheck, KeyRound, Smartphone } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { FormField, Input, Select } from "@/components/ui/FormField";
import { useCreateUser } from "@/features/users/useUsers";
import { ApiError } from "@/lib/apiError";
import { CORPORATE_DEPARTMENTS, RESOURCE_SCOPE_OPTIONS } from "@/features/users/userOptions";
import { QRCode } from "@/components/qr";

const initial = {
  username: "",
  full_name: "",
  email: "",
  role: "USER",
  department: "",
  device: "",
  location: "",
  sensitivity_ceiling: "1",
  resource_scope: "ALL",
  mfa_required: true,
};

interface CreatedUser {
  user_id: string;
  username: string;
  temporary_password?: string;
  mfa_secret?: string;
  mfa_provisioning_uri?: string;
}

export function CreateUserDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form, setForm] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreatedUser | null>(null);
  const createUser = useCreateUser();

  // Copy-to-clipboard helpers
  const [copiedField, setCopiedField] = useState<string | null>(null);
  function copyText(text: string, field: string) {
    navigator.clipboard.writeText(text).then(() => {
      setCopiedField(field);
      setTimeout(() => setCopiedField(null), 2000);
    }).catch(() => { /* clipboard not available */ });
  }

  function handleClose() {
    setForm(initial);
    setError(null);
    setCreated(null);
    setCopiedField(null);
    onClose();
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const sensitivity = Number(form.sensitivity_ceiling);
    if (!Number.isFinite(sensitivity) || sensitivity < 0 || sensitivity > 1) {
      setError("Sensitivity ceiling must be between 0 and 1.");
      return;
    }
    try {
      const result = await createUser.mutateAsync({
        ...form,
        email: form.email.trim() || undefined,
        sensitivity_ceiling: sensitivity,
      });
      setCreated({
        user_id: result.user_id,
        username: result.username,
        temporary_password: result.temporary_password,
        mfa_secret: result.mfa_secret,
        mfa_provisioning_uri: result.mfa_provisioning_uri,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message || "Could not create user." : "Could not create user.");
    }
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title={created ? "Account created" : "Add user"}
      footer={
        created ? <Button size="sm" onClick={handleClose}>Done</Button> : <>
          <Button variant="secondary" size="sm" onClick={handleClose} type="button">
            Cancel
          </Button>
          <Button size="sm" type="submit" form="create-user-form" disabled={createUser.isPending}>
            {createUser.isPending ? "Adding…" : "Add user"}
          </Button>
        </>
      }
    >
      {created ? (
        <div className="flex flex-col gap-5 text-sm">
          {/* Header */}
          <div className="flex items-center gap-3 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4">
            <ShieldCheck className="shrink-0 text-green-400" size={20} />
            <p>
              Account <strong>{created.username}</strong> created with ID{" "}
              <code className="text-xs">{created.user_id}</code>
            </p>
          </div>

          {/* Warning */}
          <p className="rounded-lg border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-xs text-amber-300">
            <strong>Important:</strong> These credentials are shown only once. Share them with the user through your approved secure channel before closing this dialog.
          </p>

          {/* Temporary Password */}
          <div className="rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4">
            <div className="flex items-center gap-2 text-xs text-[color:var(--color-text-muted)]">
              <KeyRound size={14} />
              <span>Temporary password</span>
            </div>
            <div className="mt-2 flex items-center gap-2">
              <code className="flex-1 select-all break-all rounded bg-[color:var(--color-surface-0)] px-3 py-2 font-mono text-sm">{created.temporary_password}</code>
              <button
                type="button"
                onClick={() => created.temporary_password && copyText(created.temporary_password, "password")}
                className="shrink-0 rounded-md border border-[color:var(--color-border-subtle)] p-2 text-[color:var(--color-text-muted)] transition-colors hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)]"
                title="Copy password"
              >
                {copiedField === "password" ? <Check className="h-4 w-4 text-green-400" /> : <Copy className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {/* MFA QR Code Section */}
          {created.mfa_provisioning_uri && (
            <div className="flex flex-col items-center gap-4 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-5">
              <div className="flex items-center gap-2 text-xs font-medium text-[color:var(--color-text-secondary)]">
                <Smartphone size={14} />
                <span>MFA Setup — Scan with Google Authenticator</span>
              </div>

              {/* QR Code */}
              <div className="rounded-xl bg-white p-4 shadow-lg shadow-black/10">
                <QRCode
                  value={created.mfa_provisioning_uri}
                  size={200}
                  fgColor="#18181b"
                  bgColor="#ffffff"
                  quietZone={2}
                  ariaLabel={`MFA QR code for ${created.username}`}
                />
              </div>

              <p className="text-center text-xs text-[color:var(--color-text-muted)]">
                Open <strong>Google Authenticator</strong> → tap <strong>+</strong> → <strong>Scan a QR code</strong>
              </p>

              {/* Manual key fallback */}
              {created.mfa_secret && (
                <details className="w-full">
                  <summary className="cursor-pointer text-center text-xs text-[color:var(--color-primary-400)] hover:underline">
                    Can't scan? Show manual setup key
                  </summary>
                  <div className="mt-3 flex items-center gap-2">
                    <code className="flex-1 select-all break-all rounded bg-[color:var(--color-surface-0)] px-3 py-2 font-mono text-xs tracking-wider text-[color:var(--color-primary-400)]">{created.mfa_secret}</code>
                    <button
                      type="button"
                      onClick={() => created.mfa_secret && copyText(created.mfa_secret, "mfa")}
                      className="shrink-0 rounded-md border border-[color:var(--color-border-subtle)] p-2 text-[color:var(--color-text-muted)] transition-colors hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)]"
                      title="Copy MFA key"
                    >
                      {copiedField === "mfa" ? <Check className="h-4 w-4 text-green-400" /> : <Copy className="h-4 w-4" />}
                    </button>
                  </div>
                </details>
              )}
            </div>
          )}
        </div>
      ) : <form id="create-user-form" onSubmit={handleSubmit} className="flex flex-col gap-4">
        <FormField label="Username" htmlFor="new-username">
          <Input id="new-username" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required />
        </FormField>
        <FormField label="Full name" htmlFor="new-full-name">
          <Input id="new-full-name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
        </FormField>
        <FormField label="Email (optional)" htmlFor="new-email">
          <Input id="new-email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </FormField>
        <FormField label="Role" htmlFor="new-role">
          <Select id="new-role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            <option value="USER">Employee</option>
            <option value="ANALYST">Security Analyst</option>
            <option value="ADMIN">Administrator</option>
          </Select>
        </FormField>
        <FormField label="Department" htmlFor="new-department">
          <Select id="new-department" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} required>
            <option value="" disabled>Select department…</option>
            {CORPORATE_DEPARTMENTS.map((dept) => (
              <option key={dept} value={dept}>{dept}</option>
            ))}
          </Select>
        </FormField>
        <FormField label="Device" htmlFor="new-device">
          <Input id="new-device" value={form.device} onChange={(e) => setForm({ ...form, device: e.target.value })} required />
        </FormField>
        <FormField label="Location" htmlFor="new-location">
          <Input id="new-location" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} required />
        </FormField>
        <FormField label="Sensitivity ceiling (0–1)" htmlFor="new-sensitivity-ceiling">
          <Input id="new-sensitivity-ceiling" type="number" min="0" max="1" step="0.01" value={form.sensitivity_ceiling} onChange={(e) => setForm({ ...form, sensitivity_ceiling: e.target.value })} required />
        </FormField>
        <FormField label="Permitted resource scope" htmlFor="new-resource-scope">
          <Select id="new-resource-scope" value={form.resource_scope} onChange={(e) => setForm({ ...form, resource_scope: e.target.value })} required>
            {RESOURCE_SCOPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </Select>
          <p className="text-xs text-[color:var(--color-text-muted)]">Controls whether access is allowed across all files, limited to the user's department, or scoped by role.</p>
        </FormField>
        <label className="flex items-start gap-2 text-xs text-[color:var(--color-text-secondary)]">
          <input type="checkbox" checked={form.mfa_required} onChange={(e) => setForm({ ...form, mfa_required: e.target.checked })} />
          Require MFA before protected access (always enforced for administrators)
        </label>
        {error && <p className="text-sm text-[color:var(--color-critical-400)]">{error}</p>}
      </form>}
    </Modal>
  );
}

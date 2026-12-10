import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { usersApi } from "@/api/endpoints";
import { Button } from "@/components/ui/Button";
import { FormField, Input, Select } from "@/components/ui/FormField";
import { Modal } from "@/components/ui/Modal";
import { ApiError } from "@/lib/apiError";
import { CORPORATE_DEPARTMENTS, RESOURCE_SCOPE_OPTIONS } from "@/features/users/userOptions";
import type { SystemUser, UserUpdateInput } from "@/types/api";

type EditableUser = {
  full_name: string;
  email: string;
  role: string;
  department: string;
  device: string;
  location: string;
  sensitivity_ceiling: string;
  resource_scope: string;
  must_change_password: boolean;
};

function toForm(user: SystemUser): EditableUser {
  return {
    full_name: user.full_name ?? user.username,
    email: user.email ?? "",
    role: user.role,
    department: user.department,
    device: user.device ?? "",
    location: user.location ?? "",
    sensitivity_ceiling: String(user.sensitivity_ceiling ?? 1),
    resource_scope: user.resource_scope ?? "ALL",
    must_change_password: user.must_change_password ?? false,
  };
}

export function EditUserDialog({ user, open, onClose }: { user: SystemUser; open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState(() => toForm(user));
  const [error, setError] = useState<string | null>(null);
  const update = useMutation({
    mutationFn: (input: UserUpdateInput) => usersApi.update(user.id, input),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["users"] });
      onClose();
    },
  });

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const sensitivity = Number(form.sensitivity_ceiling);
    if (!Number.isFinite(sensitivity) || sensitivity < 0 || sensitivity > 1) {
      setError("Sensitivity ceiling must be between 0 and 1.");
      return;
    }
    try {
      await update.mutateAsync({
        full_name: form.full_name.trim(),
        email: form.email.trim() || null,
        role: form.role,
        department: form.department.trim(),
        device: form.device.trim(),
        location: form.location.trim(),
        sensitivity_ceiling: sensitivity,
        resource_scope: form.resource_scope.trim(),
        must_change_password: form.must_change_password,
      });
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not update user.");
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Edit ${user.username}`}
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={onClose} type="button" disabled={update.isPending}>Cancel</Button>
          <Button size="sm" type="submit" form="edit-user-form" disabled={update.isPending}>
            {update.isPending ? "Saving…" : "Save changes"}
          </Button>
        </>
      }
    >
      <form id="edit-user-form" onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Immutable user ID" htmlFor="edit-user-id">
            <Input id="edit-user-id" value={user.user_id ?? `ADCS-U-${String(user.id).padStart(6, "0")}`} readOnly />
          </FormField>
          <FormField label="Username" htmlFor="edit-username">
            <Input id="edit-username" value={user.username} readOnly />
          </FormField>
          <FormField label="Full name" htmlFor="edit-full-name">
            <Input id="edit-full-name" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} required />
          </FormField>
          <FormField label="Email" htmlFor="edit-email">
            <Input id="edit-email" type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} />
          </FormField>
          <FormField label="Role" htmlFor="edit-role">
            <Select id="edit-role" value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>
              <option value="USER">Employee</option>
              <option value="ANALYST">Security Analyst</option>
              <option value="ADMIN">Administrator</option>
            </Select>
          </FormField>
          <FormField label="Department" htmlFor="edit-department">
            <Select id="edit-department" value={form.department} onChange={(event) => setForm({ ...form, department: event.target.value })} required>
              {!CORPORATE_DEPARTMENTS.includes(form.department as (typeof CORPORATE_DEPARTMENTS)[number]) && form.department && (
                <option value={form.department}>{form.department}</option>
              )}
              {CORPORATE_DEPARTMENTS.map((dept) => (
                <option key={dept} value={dept}>{dept}</option>
              ))}
            </Select>
          </FormField>
          <FormField label="Device" htmlFor="edit-device">
            <Input id="edit-device" value={form.device} onChange={(event) => setForm({ ...form, device: event.target.value })} required />
          </FormField>
          <FormField label="Location" htmlFor="edit-location">
            <Input id="edit-location" value={form.location} onChange={(event) => setForm({ ...form, location: event.target.value })} required />
          </FormField>
          <FormField label="Sensitivity ceiling (0–1)" htmlFor="edit-sensitivity-ceiling">
            <Input id="edit-sensitivity-ceiling" type="number" min="0" max="1" step="0.01" value={form.sensitivity_ceiling} onChange={(event) => setForm({ ...form, sensitivity_ceiling: event.target.value })} required />
          </FormField>
          <FormField label="Permitted resource scope" htmlFor="edit-resource-scope">
            <Select id="edit-resource-scope" value={form.resource_scope} onChange={(event) => setForm({ ...form, resource_scope: event.target.value })} required>
              {!RESOURCE_SCOPE_OPTIONS.some((opt) => opt.value === form.resource_scope) && form.resource_scope && (
                <option value={form.resource_scope}>{form.resource_scope}</option>
              )}
              {RESOURCE_SCOPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </Select>
          </FormField>
        </div>
        <p className="-mt-2 text-xs text-[color:var(--color-text-muted)]">Controls whether access is allowed across all permitted files, restricted to department, or scoped by role.</p>
        <label className="flex items-start gap-2 text-xs text-[color:var(--color-text-secondary)]">
          <input type="checkbox" checked={form.must_change_password} onChange={(event) => setForm({ ...form, must_change_password: event.target.checked })} />
          Require a password change at next sign-in
        </label>
        {error && <p role="alert" className="text-sm text-[color:var(--color-critical-400)]">{error}</p>}
      </form>
    </Modal>
  );
}

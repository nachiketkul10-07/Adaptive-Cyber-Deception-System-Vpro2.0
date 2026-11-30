import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { KeyRound } from "lucide-react";
import { authApi } from "@/api/auth";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { AuthLayout } from "@/layouts/AuthLayout";
import { Button } from "@/components/ui/Button";
import { FormField, PasswordField } from "@/components/ui/FormField";
import { ApiError } from "@/lib/apiError";

export default function ChangePasswordPage() {
  const { session, refresh } = useAuth();
  const navigate = useNavigate();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (newPassword.length < 12) {
      setError("Use at least 12 characters for the new password.");
      return;
    }
    if (newPassword !== confirmation) {
      setError("The new password and confirmation do not match.");
      return;
    }
    setSaving(true);
    try {
      await authApi.changePassword({
        ...(session.status === "authenticated" && !session.user.mustChangePassword ? { current_password: currentPassword } : {}),
        new_password: newPassword,
      });
      await refresh();
      if (session.status === "authenticated") navigate(homePathForRole(session.user.role), { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Password could not be changed.");
    } finally {
      setSaving(false);
    }
  }

  if (session.status !== "authenticated") return null;
  const forced = Boolean(session.user.mustChangePassword);

  return (
    <AuthLayout title={forced ? "Choose a new password" : "Change password"} subtitle={forced ? "A new password is required before you continue." : "Confirm your current password and choose a new one."}>
      <form onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        {!forced && <FormField label="Current password" htmlFor="current-password"><PasswordField id="current-password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} required /></FormField>}
        <FormField label="New password (at least 12 characters)" htmlFor="new-password"><PasswordField id="new-password" autoComplete="new-password" minLength={12} value={newPassword} onChange={(event) => setNewPassword(event.target.value)} required /></FormField>
        <FormField label="Confirm new password" htmlFor="confirm-password"><PasswordField id="confirm-password" autoComplete="new-password" minLength={12} value={confirmation} onChange={(event) => setConfirmation(event.target.value)} required /></FormField>
        {error && <p role="alert" className="text-sm text-[color:var(--color-critical-400)]">{error}</p>}
        <Button type="submit" disabled={saving} className="gap-2"><KeyRound size={15} />{saving ? "Updating…" : "Update password"}</Button>
      </form>
    </AuthLayout>
  );
}

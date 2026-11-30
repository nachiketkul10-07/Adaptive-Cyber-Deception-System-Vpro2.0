import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { KeyRound } from "lucide-react";
import { authApi } from "@/api/auth";
import { AuthLayout } from "@/layouts/AuthLayout";
import { Button } from "@/components/ui/Button";
import { FormField, PasswordField } from "@/components/ui/FormField";
import { ApiError } from "@/lib/apiError";

export default function StepUpPage() {
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await authApi.stepUp({ password });
      if (res.verified) navigate(-1);
      else setError("Re-authentication failed.");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not verify your identity. Check the server connection and try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Confirm it's you" subtitle="This administrative action requires re-authentication">
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <FormField label="Password" htmlFor="stepup-password">
          <PasswordField id="stepup-password" value={password} onChange={(e) => setPassword(e.target.value)} required autoFocus />
        </FormField>
        {error && <p className="text-sm text-[color:var(--color-critical-400)]">{error}</p>}
        <Button type="submit" disabled={submitting}>
          <KeyRound size={16} />
          {submitting ? "Verifying…" : "Confirm"}
        </Button>
      </form>
    </AuthLayout>
  );
}

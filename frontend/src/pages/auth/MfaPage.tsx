import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { AuthLayout } from "@/layouts/AuthLayout";
import { Button } from "@/components/ui/Button";
import { MFAInput } from "@/components/ui/MFAInput";
import { ApiError } from "@/lib/apiError";

export default function MfaPage() {
  const { verifyMfa } = useAuth();
  const navigate = useNavigate();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleVerify() {
    setError(null);
    setSubmitting(true);
    try {
      const result = await verifyMfa({ code });
      if (result.status === "authenticated") navigate(result.user.mustChangePassword ? "/change-password" : homePathForRole(result.user.role));
    } catch (err) {
      setError(err instanceof ApiError ? err.message || "Invalid code." : "Verification failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Two-Factor Authentication" subtitle="Enter the 6-digit code from your authenticator app">
      <div className="flex flex-col items-center gap-6">
        <div className="flex h-16 w-16 items-center justify-center rounded-full bg-[color:var(--color-primary-500)]/15 border border-[color:var(--color-primary-500)]/40 text-[color:var(--color-primary-400)] shadow-[var(--shadow-glow-primary)]">
          <ShieldCheck size={32} />
        </div>

        <MFAInput value={code} onChange={setCode} disabled={submitting} />

        {error && (
          <div className="w-full rounded-[var(--radius-md)] border border-[color:var(--color-critical-500)]/30 bg-[color:var(--color-critical-500)]/10 p-3 text-center text-xs text-[color:var(--color-critical-400)]">
            {error}
          </div>
        )}

        <Button className="w-full justify-center gap-2 text-sm font-semibold" disabled={code.length !== 6 || submitting} onClick={handleVerify}>
          {submitting ? "Verifying…" : "Verify Code"}
          {!submitting && <ArrowRight size={16} />}
        </Button>
      </div>
    </AuthLayout>
  );
}

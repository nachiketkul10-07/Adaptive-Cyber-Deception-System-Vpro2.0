import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ShieldCheck, Copy, Check, Smartphone } from "lucide-react";
import { authApi } from "@/api/auth";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { AuthLayout } from "@/layouts/AuthLayout";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormField";
import { ApiError } from "@/lib/apiError";
import { QRCode } from "@/components/qr";

export default function MfaEnrollmentPage() {
  const navigate = useNavigate();
  const { completeMfaEnrollment } = useAuth();
  const [secret, setSecret] = useState<string | null>(null);
  const [provisioningUri, setProvisioningUri] = useState<string | null>(null);
  const [qrSvg, setQrSvg] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [copied, setCopied] = useState(false);
  const [showManual, setShowManual] = useState(false);

  useEffect(() => {
    let active = true;
    authApi.enrollMfa().then((result) => {
      if (active) {
        setSecret(result.secret);
        setProvisioningUri(result.provisioning_uri);
        setQrSvg(result.qr_code_svg || null);
      }
    }).catch((err: unknown) => {
      if (active) setError(err instanceof ApiError ? err.message : "Could not start MFA enrollment.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  async function confirm(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result = await authApi.confirmMfa({ code });
      if (result.status !== "authenticated" || !result.user) throw new Error("MFA enrollment did not return a verified session.");
      completeMfaEnrollment(result.user);
      setSecret(null);
      navigate(result.user.mustChangePassword ? "/change-password" : homePathForRole(result.user.role), { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : "Could not verify the code.");
    } finally {
      setSubmitting(false);
    }
  }

  function copySecret() {
    if (!secret) return;
    navigator.clipboard.writeText(secret).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }).catch(() => { /* clipboard not available */ });
  }

  return (
    <AuthLayout title="Set up two-factor authentication" subtitle="Scan the QR code with your authenticator app, then verify with a current code.">
      <div className="flex flex-col gap-5">
        <div className="flex items-center gap-3 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4">
          <ShieldCheck className="shrink-0 text-[color:var(--color-primary-400)]" />
          <p className="text-sm text-[color:var(--color-text-secondary)]">MFA enrollment is required before this account can use protected ADCS features.</p>
        </div>
        {loading ? <p role="status" className="text-sm">Preparing a one-time setup secret…</p> : secret ? (
          <>
            {/* QR Code Section */}
            <div className="flex flex-col items-center gap-4 rounded-xl border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-6">
              <div className="flex items-center gap-2 text-sm font-medium text-[color:var(--color-text-secondary)]">
                <Smartphone className="h-4 w-4" />
                <span>Scan with Google Authenticator</span>
              </div>

              {/* QR code with styled high-contrast container */}
              {(qrSvg || provisioningUri) && (
                <div className="rounded-2xl bg-white p-5 shadow-2xl shadow-black/25 flex items-center justify-center">
                  {qrSvg ? (
                    <div
                      className="qr-code-svg [&_svg]:w-[220px] [&_svg]:h-[220px] [&_svg]:block"
                      aria-label="Scan this QR code with Google Authenticator to set up two-factor authentication"
                      dangerouslySetInnerHTML={{ __html: qrSvg }}
                    />
                  ) : provisioningUri ? (
                    <QRCode
                      value={provisioningUri}
                      size={220}
                      fgColor="#000000"
                      bgColor="#ffffff"
                      quietZone={4}
                      ariaLabel="Scan this QR code with Google Authenticator to set up two-factor authentication"
                    />
                  ) : null}
                </div>
              )}

              <p className="text-center text-xs text-[color:var(--color-text-muted)]">
                Open <strong>Google Authenticator</strong> → tap <strong>+</strong> → <strong>Scan a QR code</strong>
              </p>
            </div>

            {/* Manual Entry Toggle */}
            <button
              type="button"
              onClick={() => setShowManual(!showManual)}
              className="self-center text-xs font-medium text-[color:var(--color-primary-400)] underline-offset-2 hover:underline"
            >
              {showManual ? "Hide manual setup key" : "Can\u2019t scan? Enter key manually"}
            </button>

            {/* Manual Setup Key (collapsible) */}
            {showManual && (
              <div className="rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-4">
                <p className="text-xs text-[color:var(--color-text-muted)]">
                  Enter this setup key in your authenticator app (Type: <strong>Time-based</strong>):
                </p>
                <div className="mt-2 flex items-center gap-2">
                  <code
                    className="flex-1 select-all break-all rounded bg-[color:var(--color-surface-0)] px-3 py-2 font-mono text-sm tracking-widest text-[color:var(--color-primary-400)]"
                    title="Click to select all"
                  >
                    {secret.match(/.{1,4}/g)?.join(" ") || secret}
                  </code>
                  <button
                    type="button"
                    onClick={copySecret}
                    className="shrink-0 rounded-md border border-[color:var(--color-border-subtle)] p-2 text-[color:var(--color-text-muted)] transition-colors hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)]"
                    title="Copy to clipboard"
                  >
                    {copied ? <Check className="h-4 w-4 text-green-400" /> : <Copy className="h-4 w-4" />}
                  </button>
                </div>
              </div>
            )}

            {/* Verification Form */}
            <form onSubmit={(event) => void confirm(event)} className="flex flex-col gap-4">
              <FormField label="6-digit authenticator code" htmlFor="mfa-enroll-code">
                <Input id="mfa-enroll-code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))} required />
              </FormField>
              {error && <p role="alert" className="text-sm text-[color:var(--color-critical-400)]">{error}</p>}
              <Button type="submit" disabled={code.length !== 6 || submitting}>{submitting ? "Verifying…" : "Verify and enable MFA"}</Button>
            </form>
          </>
        ) : <p role="alert" className="text-sm text-[color:var(--color-critical-400)]">{error ?? "MFA setup could not be started. Sign in again or contact an administrator."}</p>}
      </div>
    </AuthLayout>
  );
}

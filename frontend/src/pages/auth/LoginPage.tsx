import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Lock, User } from "lucide-react";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { AuthLayout } from "@/layouts/AuthLayout";
import { Button } from "@/components/ui/Button";
import { FormField, Input, PasswordField } from "@/components/ui/FormField";
import { ApiError } from "@/lib/apiError";
import type { LoginLocationContext } from "@/types/auth";

function getUserLocation(): Promise<LoginLocationContext | null> {
  if (!navigator.geolocation) return Promise.resolve(null);

  return new Promise((resolve) => {
    try {
      navigator.geolocation.getCurrentPosition(
        ({ coords, timestamp }) => resolve({
          latitude: coords.latitude,
          longitude: coords.longitude,
          accuracy_meters: coords.accuracy,
          timestamp: new Date(timestamp).toISOString(),
        }),
        () => resolve(null),
        { enableHighAccuracy: true, timeout: 15_000, maximumAge: 0 },
      );
    } catch {
      resolve(null);
    }
  });
}

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [shareLocation, setShareLocation] = useState(false);
  const [locationNotice, setLocationNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLocationNotice(null);
    setSubmitting(true);
    try {
      let locationContext: LoginLocationContext | null = null;
      if (shareLocation) {
        locationContext = await getUserLocation();
        if (!locationContext) {
          setLocationNotice("Location was unavailable. You can continue signing in without it.");
        }
      }
      const result = await login({
        username,
        password,
        ...(shareLocation ? { location_consent: true, location_context: locationContext } : {}),
      });
      if (result.status === "mfa-required") {
        navigate("/mfa");
      } else if (result.status === "mfa-enrollment-required") {
        navigate("/mfa-enroll");
      } else if (result.status === "authenticated") {
        navigate(result.user.mustChangePassword ? "/change-password" : homePathForRole(result.user.role));
      }
    } catch (err) {
      if (err instanceof ApiError && err.kind === "network") {
        setError("Could not reach the ADCS authentication service. Check the server connection.");
      } else if (err instanceof ApiError) {
        setError(err.message || "Invalid username or password.");
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Sign In" subtitle="Sign in to your secure account">
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <FormField label="Username" htmlFor="username">
          <div className="relative flex items-center">
            <User size={16} className="absolute left-3 text-[color:var(--color-text-muted)] pointer-events-none" />
            <Input
              id="username"
              autoComplete="username"
              placeholder="e.g. admin or analyst"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="pl-9"
              required
            />
          </div>
        </FormField>

        <FormField label="Password" htmlFor="password">
          <div className="relative flex items-center">
            <Lock size={16} className="absolute left-3 text-[color:var(--color-text-muted)] pointer-events-none z-10" />
            <div className="w-full relative">
              <PasswordField
                id="password"
                autoComplete="current-password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="pl-9"
                required
              />
            </div>
          </div>
        </FormField>

        <label className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[color:var(--color-border)] p-3 text-xs text-[color:var(--color-text-muted)]">
          <input
            type="checkbox"
            checked={shareLocation}
            onChange={(event) => setShareLocation(event.target.checked)}
            className="mt-0.5 accent-[color:var(--color-primary-500)]"
          />
          <span>
            <span className="font-medium text-[color:var(--color-text)]">Share precise location for this login (optional)</span>
            <br />
            If you opt in, your browser sends its location estimate and accuracy to ADCS for security telemetry. Coordinates are encrypted at rest and retained for 30 days; expired records are pruned at startup or on a later login. Location can be inaccurate or spoofed and is not used by itself to authenticate you.
          </span>
        </label>

        {locationNotice && (
          <p role="status" className="text-xs text-[color:var(--color-text-muted)]">{locationNotice}</p>
        )}

        {error && (
          <div className="rounded-[var(--radius-md)] border border-[color:var(--color-critical-500)]/30 bg-[color:var(--color-critical-500)]/10 p-3 text-xs text-[color:var(--color-critical-400)]">
            {error}
          </div>
        )}

        <Button type="submit" disabled={submitting} className="mt-2 w-full justify-center gap-2 text-sm font-semibold">
          {submitting ? "Signing in…" : "Sign In"}
          {!submitting && <ArrowRight size={16} />}
        </Button>
      </form>
    </AuthLayout>
  );
}

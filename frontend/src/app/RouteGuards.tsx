import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { LoadingState } from "@/components/ui/States";
import type { AppRole } from "@/types/auth";

export function RequireAuth({ children }: { children: ReactNode }) {
  const { session, isResolving } = useAuth();
  const location = useLocation();

  if (isResolving) return <LoadingState label="Checking your session…" />;

  if (session.status === "session-expired") return <Navigate to="/session-expired" replace />;
  if (session.status === "mfa-required") return <Navigate to="/mfa" replace />;
  if (session.status === "mfa-enrollment-required") return <Navigate to="/mfa-enroll" replace />;
  if (session.status === "unauthenticated") {
    return <Navigate to="/unauthorized" replace state={{ from: location.pathname }} />;
  }
  if (session.status === "authenticated" && session.user.mustChangePassword && location.pathname !== "/change-password") {
    return <Navigate to="/change-password" replace />;
  }
  return <>{children}</>;
}

export function RequireRole({ roles, children }: { roles: AppRole[]; children: ReactNode }) {
  const { session } = useAuth();
  if (session.status !== "authenticated") return null; // RequireAuth above already handles this
  if (!roles.includes(session.user.role)) return <Navigate to="/forbidden" replace />;
  return <>{children}</>;
}

/** Redirects an already-authenticated user away from public auth pages. */
export function RedirectIfAuthenticated({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  if (session.status === "authenticated") {
    if (session.user.mustChangePassword) return <Navigate to="/change-password" replace />;
    return <Navigate to={homePathForRole(session.user.role)} replace />;
  }
  return <>{children}</>;
}

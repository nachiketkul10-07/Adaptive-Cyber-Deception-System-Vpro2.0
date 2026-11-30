import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "@/app/AuthContext";

export function RequireMfaPending({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  if (session.status === "authenticated") return <Navigate to="/" replace />;
  if (session.status !== "mfa-required" && session.status !== "mfa-enrollment-required") return <Navigate to="/login" replace />;
  return <>{children}</>;
}

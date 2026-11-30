import { Navigate } from "react-router-dom";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { LoadingState } from "@/components/ui/States";

export default function RootRedirect() {
  const { session, isResolving } = useAuth();
  if (isResolving) return <LoadingState label="Loading ADCS…" />;
  if (session.status === "authenticated") return <Navigate to={homePathForRole(session.user.role)} replace />;
  if (session.status === "mfa-required") return <Navigate to="/mfa" replace />;
  if (session.status === "mfa-enrollment-required") return <Navigate to="/mfa-enroll" replace />;
  if (session.status === "session-expired") return <Navigate to="/session-expired" replace />;
  return <Navigate to="/login" replace />;
}

import { createContext, useContext } from "react";
import type { LoginRequest, MfaVerifyRequest, SessionState } from "@/types/auth";

export interface AuthContextValue {
  session: SessionState;
  isResolving: boolean;
  login: (input: LoginRequest) => Promise<SessionState>;
  verifyMfa: (input: MfaVerifyRequest) => Promise<SessionState>;
  completeMfaEnrollment: (user: import("@/types/auth").AuthenticatedIdentity) => void;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

export { AuthProvider } from "./AuthContext.tsx";

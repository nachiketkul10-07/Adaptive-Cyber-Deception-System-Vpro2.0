import { apiRequest } from "@/api/client";
import type { AuthenticatedIdentity, LoginRequest, MfaVerifyRequest, StepUpRequest } from "@/types/auth";

// The backend decides session state; the frontend only reflects it.
// No token is ever read from or written to these response shapes.
interface SessionResponse {
  status: "authenticated" | "mfa-required" | "mfa-enrollment-required";
  user?: AuthenticatedIdentity;
}

export const authApi = {
  login: (input: LoginRequest) => apiRequest<SessionResponse>("/auth/login", { method: "POST", body: input }),

  verifyMfa: (input: MfaVerifyRequest) =>
    apiRequest<SessionResponse>("/auth/mfa/verify", { method: "POST", body: input }),

  enrollMfa: () =>
    apiRequest<{ secret: string; provisioning_uri: string; qr_code_svg?: string }>("/auth/mfa/enroll", {
      method: "POST",
    }),

  confirmMfa: (input: MfaVerifyRequest) =>
    apiRequest<SessionResponse>("/auth/mfa/confirm", { method: "POST", body: input }),

  changePassword: (input: { current_password?: string; new_password: string }) =>
    apiRequest<{ message: string }>("/auth/change-password", { method: "POST", body: input }),

  stepUp: (input: StepUpRequest) =>
    apiRequest<{ verified: boolean }>("/auth/step-up", { method: "POST", body: input }),

  me: () => apiRequest<AuthenticatedIdentity>("/auth/me"),

  logout: () => apiRequest<void>("/auth/logout", { method: "POST" }),
};

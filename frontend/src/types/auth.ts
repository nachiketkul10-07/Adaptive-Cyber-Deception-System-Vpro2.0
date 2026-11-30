export type AppRole = "USER" | "ANALYST" | "ADMIN";

export interface AuthenticatedIdentity {
  id: number;
  username: string;
  role: AppRole;
  department: string;
  mfaVerified: boolean;
  mustChangePassword?: boolean;
}

// Discriminated union covering every state the login/session flow can be
// in. The API layer maps whatever the backend returns onto this shape;
// components only ever branch on `status`.
export type SessionState =
  | { status: "unauthenticated" }
  | { status: "mfa-required" }
  | { status: "mfa-enrollment-required" }
  | { status: "step-up-required" }
  | { status: "authenticated"; user: AuthenticatedIdentity }
  | { status: "session-expired" };

export interface LoginRequest {
  username: string;
  password: string;
  location_consent?: boolean;
  location_context?: LoginLocationContext | null;
}

export interface LoginLocationContext {
  latitude: number;
  longitude: number;
  accuracy_meters: number;
  timestamp: string;
}

export interface MfaVerifyRequest {
  code: string;
}

export interface StepUpRequest {
  password?: string;
  code?: string;
}

import { useMemo, useState } from "react";
import type { ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { authApi } from "@/api/auth";
import { ApiError } from "@/lib/apiError";
import type { LoginRequest, MfaVerifyRequest, SessionState } from "@/types/auth";
import { AuthContext, type AuthContextValue } from "./AuthContext";

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  // Tracks whether this browser session was ever authenticated, so a 401
  // that arrives *after* a successful login is treated as expiry rather
  // than as "never signed in" — the two get different pages.
  const [wasAuthenticated, setWasAuthenticated] = useState(false);
  const [pendingMfa, setPendingMfa] = useState<"mfa-required" | "mfa-enrollment-required" | null>(null);

  const meQuery = useQuery({
    queryKey: ["auth", "me"],
    queryFn: authApi.me,
    retry: false,
    staleTime: 60_000,
  });

  const effectiveWasAuth = wasAuthenticated || Boolean(meQuery.data);

  const session: SessionState = useMemo(() => {
    if (meQuery.data) return { status: "authenticated", user: meQuery.data };
    if (pendingMfa) return { status: pendingMfa };
    if (meQuery.isError) {
      return effectiveWasAuth ? { status: "session-expired" } : { status: "unauthenticated" };
    }
    return { status: "unauthenticated" };
  }, [meQuery.data, meQuery.isError, pendingMfa, effectiveWasAuth]);

  const loginMutation = useMutation({
    mutationFn: authApi.login,
    onSuccess: (res) => {
      if (res.status === "mfa-required") {
        setPendingMfa("mfa-required");
      } else if (res.status === "mfa-enrollment-required") {
        setPendingMfa("mfa-enrollment-required");
      } else if (res.user) {
        setWasAuthenticated(true);
        queryClient.setQueryData(["auth", "me"], res.user);
      }
    },
  });

  const mfaMutation = useMutation({
    mutationFn: authApi.verifyMfa,
    onSuccess: (res) => {
      if (res.user) {
        setPendingMfa(null);
        setWasAuthenticated(true);
        queryClient.setQueryData(["auth", "me"], res.user);
      }
    },
  });

  const logoutMutation = useMutation({
    mutationFn: authApi.logout,
    onSettled: () => {
      setWasAuthenticated(false);
      setPendingMfa(null);
      queryClient.setQueryData(["auth", "me"], undefined);
      queryClient.clear();
    },
  });

  async function login(input: LoginRequest): Promise<SessionState> {
    const res = await loginMutation.mutateAsync(input);
    if (res.status === "mfa-required") return { status: "mfa-required" };
    if (res.status === "mfa-enrollment-required") return { status: "mfa-enrollment-required" };
    return { status: "authenticated", user: res.user! };
  }

  async function verifyMfa(input: MfaVerifyRequest): Promise<SessionState> {
    const res = await mfaMutation.mutateAsync(input);
    return { status: "authenticated", user: res.user! };
  }

  function completeMfaEnrollment(user: import("@/types/auth").AuthenticatedIdentity) {
    setPendingMfa(null);
    setWasAuthenticated(true);
    queryClient.setQueryData(["auth", "me"], user);
  }

  async function logout() {
    try {
      await logoutMutation.mutateAsync();
    } catch (err) {
      // Logging out is best-effort from the UI's perspective: even if the
      // network call fails, drop local session state so the UI reflects
      // "signed out" rather than getting stuck.
      if (!(err instanceof ApiError)) throw err;
    }
  }

  const value: AuthContextValue = {
    session,
    isResolving: meQuery.isLoading,
    login,
    verifyMfa,
    completeMfaEnrollment,
    logout,
    refresh: async () => { await meQuery.refetch(); },
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}


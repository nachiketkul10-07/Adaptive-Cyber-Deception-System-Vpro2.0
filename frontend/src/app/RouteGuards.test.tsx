import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { RequireAuth, RequireRole } from "@/app/RouteGuards";
import type { SessionState } from "@/types/auth";

const mockUseAuth = vi.fn();
vi.mock("@/app/AuthContext", () => ({
  useAuth: () => mockUseAuth(),
}));

function renderWithSession(session: SessionState, ui: ReactNode) {
  mockUseAuth.mockReturnValue({ session, isResolving: false });
  return render(
    <MemoryRouter initialEntries={["/admin"]}>
      <Routes>
        <Route path="/admin" element={ui} />
        <Route path="/unauthorized" element={<div>unauthorized-page</div>} />
        <Route path="/forbidden" element={<div>forbidden-page</div>} />
        <Route path="/session-expired" element={<div>expired-page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("RequireAuth", () => {
  it("redirects an unauthenticated visitor to /unauthorized, not the protected page", () => {
    renderWithSession({ status: "unauthenticated" }, (
      <RequireAuth>
        <div>secret admin content</div>
      </RequireAuth>
    ));
    expect(screen.getByText("unauthorized-page")).toBeInTheDocument();
    expect(screen.queryByText("secret admin content")).not.toBeInTheDocument();
  });

  it("redirects an expired session to /session-expired", () => {
    renderWithSession({ status: "session-expired" }, (
      <RequireAuth>
        <div>secret admin content</div>
      </RequireAuth>
    ));
    expect(screen.getByText("expired-page")).toBeInTheDocument();
  });

  it("renders protected content for an authenticated session", () => {
    renderWithSession({ status: "authenticated", user: { id: 1, username: "alex", role: "ADMIN", department: "IT", mfaVerified: true } }, (
      <RequireAuth>
        <div>secret admin content</div>
      </RequireAuth>
    ));
    expect(screen.getByText("secret admin content")).toBeInTheDocument();
  });
});

describe("RequireRole", () => {
  it("blocks a mismatched role even when authenticated", () => {
    renderWithSession({ status: "authenticated", user: { id: 1, username: "alex", role: "USER", department: "IT", mfaVerified: true } }, (
      <RequireRole roles={["ADMIN"]}>
        <div>secret admin content</div>
      </RequireRole>
    ));
    expect(screen.getByText("forbidden-page")).toBeInTheDocument();
    expect(screen.queryByText("secret admin content")).not.toBeInTheDocument();
  });
});

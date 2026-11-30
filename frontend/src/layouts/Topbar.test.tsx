import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Topbar } from "./Topbar";
import type { AppRole } from "@/types/auth";

const { logout, useAlertsMock } = vi.hoisted(() => ({ logout: vi.fn(), useAlertsMock: vi.fn() }));
vi.mock("@/app/AuthContext", () => ({ useAuth: () => ({ logout }) }));
vi.mock("@/features/alerts/useAlerts", () => ({ useAlerts: useAlertsMock }));

function openProfileMenu(role: AppRole) {
  useAlertsMock.mockReturnValue({ data: { alerts: [] } });
  render(
    <MemoryRouter>
      <Topbar
        user={{ id: 7, username: "demo-user", role, department: "Research", mfaVerified: true }}
        onOpenMobileNav={vi.fn()}
      />
    </MemoryRouter>,
  );
  fireEvent.click(screen.getByRole("button", { name: new RegExp(`demo-user.*${role === "USER" ? "Employee" : role === "ANALYST" ? "Security Analyst" : "Administrator"}`) }));
  return within(screen.getByRole("menu"));
}

describe("Topbar profile navigation", () => {
  beforeEach(() => useAlertsMock.mockReset());

  it.each([
    ["USER", "/user/security"],
    ["ANALYST", "/analyst/security"],
    ["ADMIN", "/admin/security"],
  ] as const)("routes %s to its own security page", (role, securityPath) => {
    const menu = openProfileMenu(role);
    expect(menu.getByRole("link", { name: /account security/i })).toHaveAttribute("href", securityPath);
    expect(menu.queryByRole("link", { name: /profile settings|session management/i })).not.toBeInTheDocument();
  });

  it("shows My Activity only to USER accounts", () => {
    const menu = openProfileMenu("USER");
    expect(menu.getByRole("link", { name: "My Activity" })).toHaveAttribute("href", "/user/activity");
  });

  it.each(["ANALYST", "ADMIN"] as const)("does not route %s to the USER activity page", (role) => {
    const menu = openProfileMenu(role);
    expect(menu.queryByRole("link", { name: "My Activity" })).not.toBeInTheDocument();
  });

  it.each([
    ["ANALYST", "/analyst/alerts"],
    ["ADMIN", "/admin/alerts"],
  ] as const)("routes %s alert indicator to its role-specific alert page", (role, alertPath) => {
    useAlertsMock.mockReturnValue({ data: { alerts: [] } });
    render(
      <MemoryRouter>
        <Topbar
          user={{ id: 7, username: "demo-user", role, department: "Research", mfaVerified: true }}
          onOpenMobileNav={vi.fn()}
        />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Alerts" })).toHaveAttribute("href", alertPath);
  });
});

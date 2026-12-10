import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "@/pages/auth/LoginPage";

const { login } = vi.hoisted(() => ({ login: vi.fn() }));
vi.mock("@/app/AuthContext", () => ({ useAuth: () => ({ login }) }));

describe("LoginPage", () => {
  beforeEach(() => login.mockReset());
  const originalGeolocation = Object.getOwnPropertyDescriptor(navigator, "geolocation");
  afterEach(() => {
    if (originalGeolocation) Object.defineProperty(navigator, "geolocation", originalGeolocation);
    else Reflect.deleteProperty(navigator, "geolocation");
  });

  it("submits credentials with mandatory location and routes by the server-returned role", async () => {
    login.mockResolvedValue({
      status: "authenticated",
      user: { id: 7, username: "sample-user", role: "USER", department: "Research", mfaVerified: true },
    });
    const capturedAt = Date.parse("2026-10-21T10:00:00.000Z");
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: (success: (position: unknown) => void) => success({
          coords: { latitude: 43.6532, longitude: -79.3832, accuracy: 70 },
          timestamp: capturedAt,
        }),
      },
    });
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/user" element={<div>User portal</div>} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "sample-user" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "synthetic-password" } });
    expect(screen.queryByLabelText(/remember me/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => expect(login).toHaveBeenCalledWith({
      username: "sample-user",
      password: "synthetic-password",
      location_consent: true,
      location_context: {
        latitude: 43.6532,
        longitude: -79.3832,
        accuracy_meters: 70,
        timestamp: "2026-10-21T10:00:00.000Z",
      },
    }));
    expect(await screen.findByText("User portal")).toBeInTheDocument();
  });

  it("blocks login when browser location is denied or unavailable", async () => {
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: { getCurrentPosition: (_success: unknown, denied: (error: unknown) => void) => denied(new Error("denied")) },
    });
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/user" element={<div>User portal</div>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.queryByRole("checkbox", { name: /share precise location/i })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "sample-user" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "synthetic-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    expect(await screen.findByText(/Location access is mandatory for all roles/i)).toBeInTheDocument();
    expect(login).not.toHaveBeenCalled();
  });
});

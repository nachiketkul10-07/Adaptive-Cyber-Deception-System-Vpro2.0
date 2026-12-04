import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { UsersView } from "@/features/users/UsersView";
import { ApiError } from "@/lib/apiError";
import type { LoginLocation, SystemUser } from "@/types/api";

const { useUsersMock, locationListMock, unblockMock } = vi.hoisted(() => ({
  useUsersMock: vi.fn(),
  locationListMock: vi.fn(),
  unblockMock: vi.fn(),
}));

vi.mock("@/features/users/useUsers", () => ({
  useUsers: useUsersMock,
  useCreateUser: () => ({ isPending: false, mutateAsync: vi.fn() }),
}));
vi.mock("@/api/endpoints", () => ({
  usersApi: {
    loginLocations: locationListMock,
    unblock: unblockMock,
    disable: vi.fn(), enable: vi.fn(), resetPassword: vi.fn(), resetMfa: vi.fn(),
  },
}));

const user: SystemUser = {
  id: 7, username: "sample-user", role: "USER", department: "Security",
  account_status: "ACTIVE", location: "HQ",
};

const reportedLocation: LoginLocation = {
  event_id: 28,
  username: "sample-user",
  latitude: 43.6532,
  longitude: -79.3832,
  accuracy_meters: 70,
  captured_at: "2026-10-21T10:00:00Z",
  source: "BROWSER_REPORTED_UNVERIFIED",
  suspicious: true,
  alert_id: 12,
};

function renderUsers(testUser: SystemUser = user) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  useUsersMock.mockReturnValue({
    data: { users: [testUser] }, isLoading: false, isError: false, refetch: vi.fn(),
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/users"]}>
        <UsersView />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  useUsersMock.mockReset();
  locationListMock.mockReset();
  unblockMock.mockReset();
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = true; },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = false; },
  });
});

describe("user login-location view", () => {
  it("shows consented coordinates and clearly labels a review signal as unverified", async () => {
    locationListMock.mockResolvedValue({ count: 1, locations: [reportedLocation] });
    renderUsers();

    expect(await screen.findByText("43.65320, -79.38320")).toBeInTheDocument();
    expect(screen.getByText("Browser reported · unverified")).toBeInTheDocument();
    expect(screen.getByText("Review alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("do not establish a person’s actual location");
  });

  it("distinguishes no consent from unavailable telemetry", async () => {
    locationListMock.mockResolvedValue({ count: 0, locations: [] });
    renderUsers();
    expect(await screen.findByText("No consented login location")).toBeInTheDocument();
  });

  it("shows step-up failures and a re-authentication link in the unblock dialog", async () => {
    locationListMock.mockResolvedValue({ count: 0, locations: [] });
    unblockMock.mockRejectedValue(
      new ApiError("forbidden", "Step-up session expired. Re-authenticate.", 403),
    );
    renderUsers({
      ...user,
      account_status: "BLOCKED",
      blocked_reason: "Suspicious activity",
    });

    fireEvent.click(await screen.findByRole("button", { name: "Unblock" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm Unblock" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Step-up session expired.");
    expect(screen.getByRole("link", { name: "Re-authenticate and retry" })).toHaveAttribute("href", "/step-up");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("lets an admin restore an active sandboxed account", async () => {
    locationListMock.mockResolvedValue({ count: 0, locations: [] });
    unblockMock.mockResolvedValue({
      message: "User restored from sandbox successfully",
      user_id: user.id,
      username: user.username,
    });
    renderUsers({
      ...user,
      containment_state: "SANDBOXED",
    });

    fireEvent.click(await screen.findByRole("button", { name: "Restore access" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm Restore access" }));

    await waitFor(() => {
      expect(unblockMock).toHaveBeenCalledWith(user.id, "Admin verified valid access");
    });
    expect(await screen.findByText("User removed from the sandbox and restored to valid access.")).toBeInTheDocument();
  });
});

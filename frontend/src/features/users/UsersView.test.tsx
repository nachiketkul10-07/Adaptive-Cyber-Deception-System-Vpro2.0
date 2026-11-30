import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { UsersView } from "@/features/users/UsersView";
import type { LoginLocation, SystemUser } from "@/types/api";

const { useUsersMock, locationListMock } = vi.hoisted(() => ({
  useUsersMock: vi.fn(),
  locationListMock: vi.fn(),
}));

vi.mock("@/features/users/useUsers", () => ({
  useUsers: useUsersMock,
  useCreateUser: () => ({ isPending: false, mutateAsync: vi.fn() }),
}));
vi.mock("@/api/endpoints", () => ({
  usersApi: {
    loginLocations: locationListMock,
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

function renderUsers() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}><UsersView /></QueryClientProvider>);
}

beforeEach(() => {
  useUsersMock.mockReset();
  locationListMock.mockReset();
  useUsersMock.mockReturnValue({
    data: { users: [user] }, isLoading: false, isError: false, refetch: vi.fn(),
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
});

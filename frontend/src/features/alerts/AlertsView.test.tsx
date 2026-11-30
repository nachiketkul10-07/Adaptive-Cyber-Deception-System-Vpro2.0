import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AlertsView } from "@/features/alerts/AlertsView";
import type { SecurityAlert } from "@/types/api";

const { useAlertsMock, historyMock, updateStatusMock } = vi.hoisted(() => ({
  useAlertsMock: vi.fn(),
  historyMock: vi.fn(),
  updateStatusMock: vi.fn(),
}));

vi.mock("@/features/alerts/useAlerts", () => ({ useAlerts: useAlertsMock }));
vi.mock("@/api/endpoints", () => ({
  alertsApi: { history: historyMock, updateStatus: updateStatusMock },
}));

const alert: SecurityAlert = {
  id: 18,
  alert_type: "DECEPTION_TRACE_DETECTED",
  trace_id: "ADCS-" + "A".repeat(32),
  username: "analyst-target",
  original_filename: "personnel.txt",
  generated_filename: "personnel_DECOY.txt",
  detected_at: "2026-10-20T10:00:00Z",
  severity: "HIGH",
  status: "RESOLVED",
};

beforeEach(() => {
  useAlertsMock.mockReset();
  historyMock.mockReset();
  updateStatusMock.mockReset();
  useAlertsMock.mockReturnValue({ data: { alerts: [alert] }, isLoading: false, isError: false, refetch: vi.fn() });
  historyMock.mockResolvedValue({
    alert_id: alert.id,
    count: 2,
    integrity_verified: true,
    history: [
      { audit_id: 41, timestamp: "2026-10-20T10:01:00Z", actor: "analyst-a", detail: "Alert status transition OPEN -> INVESTIGATING" },
      { audit_id: 42, timestamp: "2026-10-20T10:02:00Z", actor: "analyst-b", detail: "Alert status transition INVESTIGATING -> RESOLVED" },
    ],
  });
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = true; },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = false; },
  });
});

describe("alert status history", () => {
  it("labels browser-location alerts as unverified review signals", async () => {
    useAlertsMock.mockReturnValueOnce({
      data: { alerts: [{
        ...alert,
        id: 19,
        alert_type: "SUSPICIOUS_LOGIN_LOCATION",
        trace_id: "login-location-44",
        original_filename: "Previous consented browser location",
        generated_filename: "Unverified location jump requires review",
      }] },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <AlertsView />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByText("Unverified login-location change").closest("tr")!);

    expect(screen.getByText(/does not establish a person’s actual location/i)).toBeInTheDocument();
    expect(screen.getByText("Prior signal")).toBeInTheDocument();
    expect(screen.getByText("Review reason")).toBeInTheDocument();
  });

  it("loads and renders integrity-verified transitions for the selected alert", async () => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <AlertsView canTransition />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByText("personnel.txt").closest("tr")!);

    expect(await screen.findByText("Alert status transition OPEN -> INVESTIGATING")).toBeInTheDocument();
    expect(screen.getByText("Alert status transition INVESTIGATING -> RESOLVED")).toBeInTheDocument();
    expect(screen.getByText(/analyst-a ·/)).toBeInTheDocument();
    expect(historyMock).toHaveBeenCalledWith(alert.id);
    expect(screen.getByRole("heading", { name: "Status history" })).toBeInTheDocument();
  });

  it("does not present transition history when backend integrity verification fails", async () => {
    historyMock.mockRejectedValueOnce(new Error("Audit chain unavailable"));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <AlertsView />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByText("personnel.txt").closest("tr")!);

    expect(await screen.findByRole("alert")).toHaveTextContent("Status history could not be verified.");
    expect(screen.queryByText("Alert status transition OPEN -> INVESTIGATING")).not.toBeInTheDocument();
  });
});

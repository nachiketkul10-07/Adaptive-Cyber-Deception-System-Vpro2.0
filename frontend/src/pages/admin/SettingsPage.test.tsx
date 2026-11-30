import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SettingsPage from "@/pages/admin/SettingsPage";

const { getSettingsMock, updateSettingsMock } = vi.hoisted(() => ({
  getSettingsMock: vi.fn(),
  updateSettingsMock: vi.fn(),
}));

vi.mock("@/api/endpoints", () => ({
  settingsApi: { get: getSettingsMock, update: updateSettingsMock },
}));

beforeEach(() => {
  getSettingsMock.mockReset();
  updateSettingsMock.mockReset();
  getSettingsMock.mockResolvedValue({ settings: {
    risk_threshold_moderate: { value: "0.40", category: "risk" },
    risk_threshold_high: { value: "0.70", category: "risk" },
    suspicious_anomaly_threshold: { value: "0.95", category: "behavior" },
    high_anomaly_threshold: { value: "0.99", category: "behavior" },
  } });
  updateSettingsMock.mockResolvedValue({ settings: {} });
});

describe("admin policy settings", () => {
  it("loads and persists the risk and anomaly thresholds together", async () => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <SettingsPage />
      </QueryClientProvider>,
    );

    expect(await screen.findByLabelText("Suspicious anomaly threshold")).toHaveValue(0.95);
    expect(screen.getByLabelText("High anomaly threshold")).toHaveValue(0.99);
    fireEvent.change(screen.getByLabelText("Suspicious anomaly threshold"), { target: { value: "0.65" } });
    fireEvent.click(screen.getByRole("button", { name: "Save policy" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Policy saved.");
    expect(updateSettingsMock).toHaveBeenCalledWith({
      risk_threshold_moderate: { value: "0.40", category: "risk" },
      risk_threshold_high: { value: "0.70", category: "risk" },
      suspicious_anomaly_threshold: { value: "0.65", category: "behavior" },
      high_anomaly_threshold: { value: "0.99", category: "behavior" },
    });
  });

  it("displays step-up re-authentication prompt when step-up is required", async () => {
    updateSettingsMock.mockRejectedValue(new (await import("@/lib/apiError")).ApiError("forbidden", "Step-up authentication required.", 403));
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <SettingsPage />
      </QueryClientProvider>,
    );

    fireEvent.click(await screen.findByRole("button", { name: "Save policy" }));

    const errorAlert = await screen.findByRole("alert");
    expect(errorAlert).toHaveTextContent("Step-up authentication required.");
    expect(screen.getByRole("link", { name: /re-authenticate/i })).toHaveAttribute("href", "/step-up");
  });
});

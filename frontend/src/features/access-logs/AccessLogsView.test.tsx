import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { AccessLogsView } from "@/features/access-logs/AccessLogsView";
import type { AccessEvent } from "@/types/api";

const { useAccessEventsMock, useFeedbackMock, submitFeedbackMock } = vi.hoisted(() => ({ useAccessEventsMock: vi.fn(), useFeedbackMock: vi.fn(), submitFeedbackMock: vi.fn() }));
vi.mock("@/features/access-logs/useAccessEvents", () => ({ useAccessEvents: useAccessEventsMock }));
vi.mock("@/features/access-logs/useFeedback", () => ({ useFeedback: useFeedbackMock }));
vi.mock("@/api/endpoints", () => ({ feedbackApi: { submit: submitFeedbackMock } }));

beforeAll(() => {
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = true; },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = false; },
  });
});

const event: AccessEvent = {
  id: 14,
  username: "analyst-demo",
  device: "managed-device",
  filename: "sensitive-record.txt",
  timestamp: "2026-10-20T10:30:00Z",
  risk_score: 0.51,
  risk_level: "MEDIUM",
  response_mode: "MODIFIED",
  feature_snapshot: {
    scores: { anomaly_score: 0.87 },
    availability: { anomaly_score: true },
    history_count: 42,
    first_access_to_resource: false,
    context: {
      timezone_name: "Asia/Kolkata",
      timezone_source: "network_location",
      local_hour: 15.5,
    },
    model: {
      status: "TRAINED_STALE",
      algorithm: "IsolationForest",
      model_version: "a".repeat(64),
      eligible_event_count: 42,
      trained_event_count: 40,
      feature_schema: ["local_hour_sin", "local_hour_cos", "access_frequency", "file_sensitivity"],
    },
  },
};

function renderView(allowFeedback = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(<QueryClientProvider client={client}><AccessLogsView allowFeedback={allowFeedback} /></QueryClientProvider>);
}

describe("access event model provenance", () => {
  beforeEach(() => {
    useAccessEventsMock.mockReset();
    useAccessEventsMock.mockReturnValue({
      data: { events: [event] },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });
    useFeedbackMock.mockReturnValue({ data: { feedback: [] }, isLoading: false, isError: false, refetch: vi.fn() });
    submitFeedbackMock.mockReset().mockResolvedValue({ feedback: { old_trust: 0.5, new_trust: 0.42 } });
  });

  it("shows trusted context and the exact model baseline version to analysts", () => {
    renderView();

    fireEvent.click(screen.getByText("sensitive-record.txt").closest("tr")!);

    expect(screen.getByRole("heading", { name: "Trusted time context" })).toBeInTheDocument();
    expect(screen.getByText(/Asia\/Kolkata · Source: network_location · Local hour: 15\.50/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Behavioral model provenance" })).toBeInTheDocument();
    expect(screen.getByText(/IsolationForest · TRAINED_STALE · 40 trained of 42 eligible events/)).toBeInTheDocument();
    expect(screen.getByText("Version: " + "a".repeat(64))).toBeInTheDocument();
    expect(screen.getByText(/Inputs: local_hour_sin, local_hour_cos, access_frequency, file_sensitivity/)).toBeInTheDocument();
    expect(screen.getByText(/prior baseline while the configured refresh interval was pending/)).toBeInTheDocument();
  });

  it("lets analysts record one event-bound assessment and reports the trust update", async () => {
    renderView(true);
    fireEvent.click(screen.getByText("sensitive-record.txt").closest("tr")!);
    fireEvent.click(screen.getByRole("button", { name: "Mark suspicious" }));

    await waitFor(() => expect(submitFeedbackMock).toHaveBeenCalled());
    expect(submitFeedbackMock.mock.calls[0][0]).toEqual({
      event_id: 14,
      username: "analyst-demo",
      feedback_type: "MANUAL_SUSPICIOUS",
      trace_id: undefined,
      details: "Analyst assessment submitted from Access Logs.",
    });
    expect(await screen.findByRole("status")).toHaveTextContent("Trust changed from 0.50 to 0.42.");
  });

  it("does not offer another manual assessment when one is already recorded", () => {
    useFeedbackMock.mockReturnValue({
      data: { feedback: [{ id: 6, event_id: 14, username: "analyst-demo", feedback_type: "MANUAL_NORMAL", feedback_score: 0.9, created_at: "2026-10-20T11:00:00Z" }] },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });
    renderView(true);
    fireEvent.click(screen.getByText("sensitive-record.txt").closest("tr")!);
    expect(screen.getByText("MANUAL NORMAL")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mark suspicious" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mark benign" })).not.toBeInTheDocument();
  });
});

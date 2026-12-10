import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LiveSimulatorView } from "@/features/simulation/LiveSimulatorView";

const { runMock } = vi.hoisted(() => ({
  runMock: vi.fn(),
}));

vi.mock("@/api/endpoints", async () => {
  const actual = await vi.importActual<typeof import("@/api/endpoints")>("@/api/endpoints");
  return {
    ...actual,
    simulationApi: {
      run: runMock,
    },
  };
});

describe("LiveSimulatorView", () => {
  it("runs a single selected situation and the full demo suite", async () => {
    runMock.mockResolvedValue({
      count: 1,
      scenarios: [
        {
          id: "anomaly_decoy_sandbox",
          title: "Isolation Forest Anomaly → Decoy & Sandbox",
          subtitle: "High-frequency burst + unfamiliar device triggers DECOY & silent sandbox",
          category: "DECOY",
          user_context: {
            username: "rahul.mehta",
            role: "ANALYST",
            department: "Finance",
            device: "tor-exit-node",
            location: "Unknown-Proxy",
            target_file: "prod_api_keys.txt",
            file_sensitivity: 0.95,
          },
          stages: [
            { name: "Auth & Geo", status: "WARN", detail: "Anomalous proxy IP" },
            { name: "Static RBAC", status: "PASS", detail: "Authorized" },
            { name: "Feature & IF", status: "BLOCK", detail: "Isolation Forest anomaly 0.97" },
            { name: "Risk & Trust", status: "BLOCK", detail: "Effective risk 0.91" },
            { name: "Policy Engine", status: "TRAP", detail: "DECOY" },
            { name: "Containment", status: "TRAP", detail: "Moved to SANDBOXED" },
          ],
          metrics: {
            raw_risk: 0.88,
            anomaly_score: 0.97,
            trust_score: 0.42,
            effective_risk: 0.91,
            unblock_multiplier: 1.0,
            decision: "DECOY",
          },
          preview: "API_KEY=fake_decoy_token_8812",
          summary: "High effective risk serves synthetic decoy data and traps the session.",
        },
      ],
    });

    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <LiveSimulatorView />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: /4\. Anomaly → Sandbox/i }));
    await waitFor(() => expect(runMock).toHaveBeenCalledWith("anomaly_decoy_sandbox"));
    expect(await screen.findByText(/API_KEY=fake_decoy_token_8812/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Run Full Demo/i }));
    await waitFor(() => expect(runMock).toHaveBeenCalledWith("ALL"));
  });
});

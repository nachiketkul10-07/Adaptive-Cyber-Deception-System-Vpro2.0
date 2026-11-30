import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RiskBadge, SeverityBadge, StatusBadge } from "@/components/ui/Badge";

describe("RiskBadge", () => {
  it("renders the risk level as readable text", () => {
    render(<RiskBadge level="HIGH" />);
    expect(screen.getByText("high")).toBeInTheDocument();
  });
});

describe("SeverityBadge", () => {
  it("renders the severity as readable text", () => {
    render(<SeverityBadge severity="MEDIUM" />);
    expect(screen.getByText("medium")).toBeInTheDocument();
  });
});

describe("StatusBadge", () => {
  it("renders decoy responses distinctly from originals", () => {
    render(<StatusBadge status="DECOY" />);
    expect(screen.getByText("decoy")).toBeInTheDocument();
  });
});

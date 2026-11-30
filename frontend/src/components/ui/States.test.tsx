import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";

describe("EmptyState", () => {
  it("shows an honest empty message by default", () => {
    render(<EmptyState />);
    expect(screen.getByText("No data available")).toBeInTheDocument();
  });
});

describe("LoadingState", () => {
  it("shows a loading label", () => {
    render(<LoadingState label="Loading things…" />);
    expect(screen.getByText("Loading things…")).toBeInTheDocument();
  });
});

describe("ErrorState", () => {
  it("maps an unauthorized error to a session-expired message and offers retry", () => {
    const onRetry = vi.fn();
    render(<ErrorState kind="unauthorized" onRetry={onRetry} />);
    expect(screen.getByText("Session expired")).toBeInTheDocument();
    screen.getByText("Retry").click();
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

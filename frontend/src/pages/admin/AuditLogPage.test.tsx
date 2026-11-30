import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AuditLogPage from "@/pages/admin/AuditLogPage";

const { useQueryMock } = vi.hoisted(() => ({ useQueryMock: vi.fn() }));
vi.mock("@tanstack/react-query", () => ({ useQuery: useQueryMock }));

describe("AuditLogPage integrity state", () => {
  beforeEach(() => useQueryMock.mockReset());

  it("shows the authenticated native chain checkpoint", () => {
    useQueryMock.mockReturnValue({
      data: {
        count: 0,
        audit_log: [],
        integrity: { valid: true, status: "VALID", checked: 4, first_invalid_id: null, anchor: "NATIVE" },
      },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });

    render(<AuditLogPage />);

    expect(screen.getByRole("status")).toHaveTextContent("Audit chain and keyed tail checkpoint are valid (4 records checked).");
  });

  it("warns when the pre-adoption legacy history was not independently verified", () => {
    useQueryMock.mockReturnValue({
      data: {
        count: 1,
        audit_log: [],
        integrity: {
          valid: true,
          status: "VALID",
          checked: 1,
          first_invalid_id: null,
          anchor: "LEGACY_BACKFILL_UNANCHORED",
        },
      },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });

    render(<AuditLogPage />);

    expect(screen.getByRole("status")).toHaveTextContent("Earlier audit history was not independently authenticated before adoption.");
  });

  it("marks a failed integrity check as an alert", () => {
    useQueryMock.mockReturnValue({
      data: {
        count: 0,
        audit_log: [],
        integrity: { valid: false, status: "INVALID", checked: 4, first_invalid_id: 4 },
      },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });

    render(<AuditLogPage />);

    expect(screen.getByRole("alert")).toHaveTextContent("Audit integrity could not be verified.");
  });
});

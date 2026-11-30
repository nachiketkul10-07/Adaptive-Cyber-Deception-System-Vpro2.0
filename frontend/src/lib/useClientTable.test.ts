import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { useClientTable } from "@/lib/useClientTable";

const rows = Array.from({ length: 12 }, (_, i) => ({ name: `user-${i}` }));

describe("useClientTable", () => {
  it("paginates with the given page size", () => {
    const { result } = renderHook(() => useClientTable(rows, (row, q) => row.name.includes(q), 5));
    expect(result.current.rows).toHaveLength(5);
    expect(result.current.totalPages).toBe(3);
  });

  it("filters rows by query and resets to page 1", () => {
    const { result } = renderHook(() => useClientTable(rows, (row, q) => row.name.includes(q), 5));
    act(() => result.current.setPage(2));
    act(() => result.current.setQuery("user-1"));
    expect(result.current.page).toBe(1);
    // matches user-1, user-10, user-11
    expect(result.current.total).toBe(3);
  });
});

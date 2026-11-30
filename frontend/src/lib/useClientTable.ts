import { useMemo, useState } from "react";

export function useClientTable<T>(rows: T[], matches: (row: T, query: string) => boolean, pageSize = 8) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    if (!query.trim()) return rows;
    const q = query.toLowerCase();
    return rows.filter((row) => matches(row, q));
  }, [rows, query, matches]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const paged = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);

  return {
    query,
    setQuery: (q: string) => {
      setQuery(q);
      setPage(1);
    },
    page: safePage,
    setPage,
    totalPages,
    rows: paged,
    total: filtered.length,
  };
}

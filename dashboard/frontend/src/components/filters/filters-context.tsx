"use client";

import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import type { Filters } from "@/lib/api/types";

type FiltersContextValue = {
  filters: Filters;
  setFilter: <K extends keyof Filters>(key: K, value: Filters[K] | undefined) => void;
  resetFilters: () => void;
};

const FiltersContext = createContext<FiltersContextValue | null>(null);

/** Keeps the filter selection shared across views, so it survives navigation. */
export function FiltersProvider({ children }: { children: ReactNode }) {
  const [filters, setFilters] = useState<Filters>({});

  const value = useMemo<FiltersContextValue>(
    () => ({
      filters,
      setFilter: (key, next) =>
        setFilters((current) => {
          const updated = { ...current, [key]: next || undefined };
          // A municipality belongs to one state, so changing the state clears it.
          if (key === "uf") updated.municipality = undefined;
          return updated;
        }),
      resetFilters: () => setFilters({}),
    }),
    [filters],
  );

  return <FiltersContext.Provider value={value}>{children}</FiltersContext.Provider>;
}

export function useFilters() {
  const context = useContext(FiltersContext);
  if (!context) throw new Error("useFilters must be used within a FiltersProvider");
  return context;
}

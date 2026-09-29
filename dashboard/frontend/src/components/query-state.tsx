"use client";

import type { ReactNode } from "react";
import type { UseQueryResult } from "@tanstack/react-query";

/**
 * Renders the loading and error states of a query in one consistent way, and the
 * children only once the data is available.
 */
export function QueryState<T>({
  query,
  label,
  compact = false,
  children,
}: {
  query: UseQueryResult<T>;
  label: string;
  compact?: boolean;
  children: (data: T) => ReactNode;
}) {
  if (query.isPending) {
    return (
      <div role="status" aria-live="polite" className="flex flex-col gap-2">
        <span className="sr-only">Loading {label}</span>
        <div className={`animate-pulse rounded-md bg-slate-100 ${compact ? "h-9" : "h-24"}`} />
      </div>
    );
  }

  if (query.isError) {
    return (
      <div
        role="alert"
        className="flex flex-col gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between"
      >
        <span>
          Could not load {label}. {query.error instanceof Error ? query.error.message : ""}
        </span>
        <button
          type="button"
          onClick={() => query.refetch()}
          className="self-start rounded-md border border-red-300 bg-white px-3 py-1 text-xs font-medium text-red-800 hover:bg-red-100 sm:self-auto"
        >
          Try again
        </button>
      </div>
    );
  }

  return <>{children(query.data)}</>;
}

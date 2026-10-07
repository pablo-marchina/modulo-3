"use client";

import type { ReactNode } from "react";
import type { UseQueryResult } from "@tanstack/react-query";

function ErrorMessage({ label, error, onRetry }: { label: string; error: unknown; onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between"
    >
      <span>
        Could not load {label}. {error instanceof Error ? error.message : ""}
      </span>
      <button
        type="button"
        onClick={onRetry}
        className="self-start rounded-md border border-red-300 bg-white px-3 py-1 text-xs font-medium text-red-800 hover:bg-red-100 sm:self-auto"
      >
        Try again
      </button>
    </div>
  );
}

/**
 * Renders the loading and error states of a query in one consistent way, and the
 * children only once the data is available.
 *
 * `dependsOn` is a query this one waits for, such as the metadata that resolves the reference
 * period. When it fails, this query never starts, so its error is shown here instead of an
 * endless loading state.
 */
export function QueryState<T>({
  query,
  label,
  compact = false,
  dependsOn,
  children,
}: {
  query: UseQueryResult<T>;
  label: string;
  compact?: boolean;
  dependsOn?: UseQueryResult<unknown>;
  children: (data: T) => ReactNode;
}) {
  if (query.isPending && dependsOn?.isError) {
    return <ErrorMessage label={label} error={dependsOn.error} onRetry={() => void dependsOn.refetch()} />;
  }

  if (query.isPending) {
    return (
      <div role="status" aria-live="polite" className="flex flex-col gap-2">
        <span className="sr-only">Loading {label}</span>
        <div className={`animate-pulse rounded-md bg-slate-100 ${compact ? "h-9" : "h-24"}`} />
      </div>
    );
  }

  if (query.isError) {
    return <ErrorMessage label={label} error={query.error} onRetry={() => void query.refetch()} />;
  }

  return <>{children(query.data)}</>;
}

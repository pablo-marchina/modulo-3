import type { ReactNode } from "react";

/** A summary tile: a label, one headline value and a short caption explaining it. */
export function StatTile({
  label,
  children,
  caption,
  muted = false,
}: {
  label: string;
  children: ReactNode;
  caption?: ReactNode;
  muted?: boolean;
}) {
  return (
    <div
      className={`flex min-w-0 flex-col gap-2 rounded-lg border border-t-4 border-slate-200 border-t-brand-700 bg-white p-4 shadow-sm ${
        muted ? "opacity-60" : ""
      }`}
    >
      <p className="text-xs font-semibold uppercase tracking-wide text-brand-800">{label}</p>
      <div className="min-w-0 text-slate-900">{children}</div>
      {caption && <div className="mt-auto text-xs text-slate-500">{caption}</div>}
    </div>
  );
}

export function TileSkeleton() {
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-2">
      <span className="sr-only">Loading</span>
      <div className="h-7 w-24 animate-pulse rounded bg-slate-100" />
      <div className="h-3 w-32 animate-pulse rounded bg-slate-100" />
    </div>
  );
}

export function TileEmpty({ children = "No data for this selection." }: { children?: ReactNode }) {
  return <p className="text-sm text-slate-500">{children}</p>;
}

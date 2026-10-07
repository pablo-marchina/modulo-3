import type { ReactNode } from "react";

/**
 * A summary tile: a label, one headline value and a short caption explaining it.
 *
 * `primary` tiles carry the figures a reader comes for, set large; `secondary` tiles carry context
 * (the period, the model version), set smaller, so the size of the number tells its importance.
 */
export function StatTile({
  label,
  children,
  caption,
  muted = false,
  emphasis = "primary",
}: {
  label: string;
  children: ReactNode;
  caption?: ReactNode;
  muted?: boolean;
  emphasis?: "primary" | "secondary";
}) {
  const value =
    emphasis === "primary"
      ? "text-[2rem] font-semibold leading-tight tracking-tight text-brand-900"
      : "text-lg font-medium text-slate-800";
  return (
    <div className={`surface flex min-w-0 flex-col gap-2 ${emphasis === "primary" ? "p-5" : "p-4"} ${muted ? "opacity-60" : ""}`}>
      <p className="text-[0.7rem] font-medium uppercase tracking-[0.08em] text-slate-500">{label}</p>
      <div className={`min-w-0 ${value}`}>{children}</div>
      {caption && <div className="mt-auto text-xs leading-relaxed text-slate-500">{caption}</div>}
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

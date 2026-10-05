import type { ReactNode } from "react";

/**
 * A block whose data the dashboard API does not serve yet. It says what will appear and why it is
 * missing, instead of showing invented numbers.
 */
export function PendingBlock({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
        <span className="rounded border border-slate-300 bg-slate-50 px-1.5 py-px text-[0.65rem] font-semibold uppercase tracking-wide text-slate-600">
          Pending
        </span>
      </div>
      <div className="text-sm text-slate-600">{children}</div>
    </div>
  );
}

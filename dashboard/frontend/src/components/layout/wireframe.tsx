import type { ReactNode } from "react";

export function PageHeader({ title, description }: { title: string; description: string }) {
  return (
    <header className="flex flex-col gap-1">
      <h1 className="font-display text-3xl font-bold tracking-tight text-brand-900">{title}</h1>
      <p className="max-w-3xl text-base text-slate-600">{description}</p>
    </header>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-brand-700">
        <span aria-hidden="true" className="h-4 w-1 rounded-full bg-brand-700" />
        {title}
      </h2>
      {children}
    </section>
  );
}

/** Shown in place of a data layer the quality gate does not allow, with the reason. */
export function UnavailableNotice({ title, reason, status }: { title: string; reason: string; status: string }) {
  return (
    <div role="status" className="flex flex-col gap-1 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-950">
      <p className="text-sm font-semibold">
        {title} <span className="font-normal text-amber-800">(gate status: {status})</span>
      </p>
      <p className="text-sm">{reason}</p>
    </div>
  );
}

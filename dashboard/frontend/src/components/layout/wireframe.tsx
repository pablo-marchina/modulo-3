import type { ReactNode } from "react";

export function PageHeader({ title, description }: { title: string; description: string }) {
  return (
    <header className="flex flex-col gap-2 border-b border-slate-200/80 pb-5">
      <h1 className="font-display text-[2rem] font-semibold leading-tight tracking-tight text-brand-900">{title}</h1>
      <p className="max-w-3xl text-[0.95rem] leading-relaxed text-slate-600">{description}</p>
    </header>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4">
      <h2 className="font-display text-xl font-semibold tracking-tight text-brand-900">{title}</h2>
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

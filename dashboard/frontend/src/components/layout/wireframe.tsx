import type { ReactNode } from "react";

type BlockKind = "tile" | "chart" | "table" | "map" | "text" | "form";

const KIND_LABELS: Record<BlockKind, string> = {
  tile: "Tile",
  chart: "Chart",
  table: "Table",
  map: "Map",
  text: "Text",
  form: "Form",
};

const KIND_HEIGHTS: Record<BlockKind, string> = {
  tile: "min-h-24",
  chart: "min-h-56",
  table: "min-h-48",
  map: "min-h-64",
  text: "min-h-20",
  form: "min-h-40",
};

/**
 * A placeholder for a part of a view that is not built yet. It names what will sit
 * there and which data it reads, so the layout can be reviewed before the content exists.
 */
export function WireframeBlock({
  kind,
  title,
  description,
  source,
  className = "",
  children,
}: {
  kind: BlockKind;
  title: string;
  description?: string;
  source?: string;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <div
      className={`flex min-w-0 flex-col gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50/70 p-3 ${KIND_HEIGHTS[kind]} ${className}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded bg-slate-200 px-1.5 py-px text-[0.65rem] font-semibold uppercase tracking-wide text-slate-600">
          {KIND_LABELS[kind]}
        </span>
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      </div>
      {description && <p className="text-sm text-slate-600">{description}</p>}
      {children}
      {source && <p className="mt-auto text-xs text-slate-500">Data: {source}</p>}
    </div>
  );
}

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
        <span aria-hidden="true" className="h-4 w-1 rounded-full bg-accent-700" />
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

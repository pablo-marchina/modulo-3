"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { EvidenceLegend } from "@/components/evidence/evidence-badge";
import { PageHeader, Section, WireframeBlock } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { useModels } from "@/lib/api/hooks";
import type { ModelCard } from "@/lib/api/types";

function ComparisonChart({ models }: { models: ModelCard[] }) {
  const data = models.map((model) => ({
    name: model.display_name,
    development: model.development_exposure_weighted_mae,
    sealed: model.sealed_exposure_weighted_mae,
  }));

  return (
    <figure className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <figcaption className="text-sm font-semibold text-slate-800">
        Exposure-weighted MAE per model (lower is better)
      </figcaption>
      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e2e8f0" />
            <XAxis type="number" tick={{ fontSize: 12, fill: "#475569" }} />
            <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11, fill: "#475569" }} />
            <Tooltip formatter={(value) => Number(value).toFixed(4)} />
            <Bar dataKey="development" name="Development (grouped folds)" fill="#0f766e" radius={[0, 3, 3, 0]} />
            <Bar dataKey="sealed" name="Sealed municipality holdout" fill="#94a3b8" radius={[0, 3, 3, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-slate-500">
        Teal: development folds grouped by municipality. Grey: the sealed municipality holdout, scored once.
      </p>
    </figure>
  );
}

export function ModelView() {
  const models = useModels();

  return (
    <>
      <PageHeader
        title="Model and method"
        description="Which model produces the estimates, how it was chosen, and what the system can and cannot observe."
      />

      <Section title="Model comparison">
        <QueryState query={models} label="model comparison">
          {(data) => (
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
              <div className="min-w-0 lg:col-span-2">
                <ComparisonChart models={data} />
              </div>
              <WireframeBlock
                kind="text"
                title="Selected model"
                description={`Recommended: ${data.find((model) => model.recommended)?.display_name ?? "n/a"}. Card with the selection rule, the out-of-time test and the operational version.`}
                source="/model"
              />
            </div>
          )}
        </QueryState>
      </Section>

      <Section title="Method">
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <WireframeBlock
            kind="text"
            title="From claims to potential"
            description="Layers from municipality potential to plans by city, each with its grain and evidence type."
          />
          <WireframeBlock
            kind="text"
            title="What the system cannot observe"
            description="Unique people, HER2 status, cancer stage and hospital capacity are not in the data."
          />
        </div>
      </Section>

      <Section title="Evidence types">
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
          <EvidenceLegend />
        </div>
      </Section>
    </>
  );
}

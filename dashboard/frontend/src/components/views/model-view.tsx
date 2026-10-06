"use client";

import type { ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { COLORS } from "@/lib/colors";
import { BadgeKey, EvidenceLegend, MeasureValue } from "@/components/evidence/evidence-badge";
import { PageHeader, Section } from "@/components/layout/wireframe";
import { PendingBlock } from "@/components/pending-block";
import { QueryState } from "@/components/query-state";
import { TileEmpty } from "@/components/stat-tile";
import { useModels } from "@/lib/api/hooks";
import type { Measure, ModelCard } from "@/lib/api/types";

/** Error metrics are measured by comparing predictions with observed rates on held-out data. */
function metric(value: number | null): Measure {
  return { value, evidence_type: "OBSERVED_DERIVED" };
}

const METRIC_DIGITS = 4;

function ComparisonChart({ models }: { models: ModelCard[] }) {
  const data = models.map((model) => ({
    name: model.display_name,
    development: model.cv_test_mae,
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
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke={COLORS.grid} />
            <XAxis type="number" tick={{ fontSize: 12, fill: COLORS.axis }} />
            <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11, fill: COLORS.axis }} />
            <Tooltip formatter={(value) => Number(value).toFixed(METRIC_DIGITS)} />
            <Bar isAnimationActive={false} dataKey="development" name="Development (grouped folds)" fill={COLORS.predicted} radius={[0, 3, 3, 0]} />
            <Bar isAnimationActive={false} dataKey="sealed" name="Sealed municipality holdout" fill={COLORS.neutral} radius={[0, 3, 3, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-slate-500">
        Blue: development folds grouped by municipality. Grey: the sealed municipality holdout, scored once.
      </p>
    </figure>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="text-sm text-slate-900">{children}</dd>
    </div>
  );
}

function SelectedModel({ model }: { model: ModelCard }) {
  const params = Object.entries(model.params);
  return (
    <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
      <div className="flex min-w-0 flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-800">Estimator</h3>
        <dl className="flex flex-col gap-3">
          <Fact label="Model">{model.display_name}</Fact>
          <Fact label="Family">{model.family}</Fact>
          <Fact label="Role in the comparison">{model.role}</Fact>
          <Fact label="Settings">
            {params.length === 0
              ? "No tuned settings: a rate per state, service, age bucket and sex."
              : params.map(([key, value]) => `${key} = ${String(value)}`).join(", ")}
          </Fact>
          <Fact label="Configuration version">
            <span className="font-mono">{model.config_version}</span>
          </Fact>
        </dl>
      </div>

      <div className="flex min-w-0 flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-800">Development folds</h3>
        <p className="text-sm text-slate-600">
          Five folds grouped by municipality: every score comes from municipalities the model did not train on.
        </p>
        <dl className="flex flex-col gap-3">
          <Fact label="Validation MAE per 1,000">
            <MeasureValue measure={metric(model.cv_test_mae)} digits={METRIC_DIGITS} />
          </Fact>
          <Fact label="Spread across folds">
            <MeasureValue measure={metric(model.cv_mae_std)} digits={METRIC_DIGITS} />
          </Fact>
          <Fact label="Training MAE per 1,000">
            <MeasureValue measure={metric(model.cv_train_mae)} digits={METRIC_DIGITS} />
          </Fact>
          <Fact label="Train to validation gap">
            <MeasureValue measure={metric(model.train_validation_gap)} digits={METRIC_DIGITS} />
          </Fact>
        </dl>
      </div>

      <div className="flex min-w-0 flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-800">Sealed holdout</h3>
        <p className="text-sm text-slate-600">
          Municipalities set aside before any model was fitted and scored only once, after the choice was made.
        </p>
        <dl className="flex flex-col gap-3">
          <Fact label="Exposure-weighted MAE per 1,000">
            <MeasureValue measure={metric(model.sealed_exposure_weighted_mae)} digits={METRIC_DIGITS} />
          </Fact>
          <Fact label="Event count MAE">
            <MeasureValue measure={metric(model.sealed_event_count_mae)} digits={METRIC_DIGITS} />
          </Fact>
          <Fact label="RMSE per 1,000">
            <MeasureValue measure={metric(model.sealed_rmse)} digits={METRIC_DIGITS} />
          </Fact>
          <Fact label="R²">
            <MeasureValue measure={metric(model.sealed_r2)} digits={METRIC_DIGITS} />
          </Fact>
        </dl>
      </div>
    </div>
  );
}

function ComparisonTable({ models }: { models: ModelCard[] }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="relative overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full min-w-[720px] text-left text-sm">
          <caption className="sr-only">Model comparison</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">Model</th>
              <th scope="col" className="px-3 py-2 font-medium">Role</th>
              <th scope="col" className="px-3 py-2 font-medium">Validation MAE</th>
              <th scope="col" className="px-3 py-2 font-medium">Spread</th>
              <th scope="col" className="px-3 py-2 font-medium">Sealed holdout MAE</th>
              <th scope="col" className="px-3 py-2 font-medium">Recommended</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {models.map((model) => (
              <tr key={model.model_id}>
                <td className="px-3 py-2">{model.display_name}</td>
                <td className="px-3 py-2">{model.role}</td>
                <td className="px-3 py-2">
                  <MeasureValue measure={metric(model.cv_test_mae)} digits={METRIC_DIGITS} compact />
                </td>
                <td className="px-3 py-2">
                  <MeasureValue measure={metric(model.cv_mae_std)} digits={METRIC_DIGITS} compact />
                </td>
                <td className="px-3 py-2">
                  <MeasureValue measure={metric(model.sealed_exposure_weighted_mae)} digits={METRIC_DIGITS} compact />
                </td>
                <td className="px-3 py-2">{model.recommended ? "Yes" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <BadgeKey types={["OBSERVED_DERIVED"]} />
    </div>
  );
}

const LIMITATIONS = [
  "The figures count service events in claims, not people. One person can account for several events, so a total is never a number of patients.",
  "Only beneficiaries of private health plans are covered. Care paid by the public health system (SUS) is not in this data.",
  "Cancer stage, HER2 status and hospital capacity are not in the data, so the estimates cannot reflect them.",
  "The model is a rate per state, service, age bucket and sex. Municipalities in the same state share those rates, so local differences show up only through who lives there.",
  "Plan behavior is not modeled. A figure by operator or plan splits the municipality estimate in proportion to each plan's beneficiaries.",
  "The rates were fitted on one reference month, July 2025.",
];

export function ModelView() {
  const models = useModels();

  return (
    <>
      <PageHeader
        title="Model and method"
        description="Which model produces the estimates, how it was chosen and tested, and what the system can and cannot see."
      />

      <Section title="Selected model">
        <QueryState query={models} label="model cards">
          {(data) => {
            const selected = data.find((model) => model.recommended);
            return selected ? <SelectedModel model={selected} /> : <TileEmpty>No model is marked as recommended.</TileEmpty>;
          }}
        </QueryState>
        <p className="text-xs text-slate-500">
          Metrics compare predictions with observed rates on municipalities the model did not train on, so they carry the
          Observed badge. They describe the model, not the utilization itself.
        </p>
      </Section>

      <Section title="Model comparison">
        <QueryState query={models} label="model comparison">
          {(data) =>
            data.length === 0 ? (
              <TileEmpty>No model cards are loaded.</TileEmpty>
            ) : (
              <div className="flex flex-col gap-3">
                <ComparisonChart models={data} />
                <ComparisonTable models={data} />
              </div>
            )
          }
        </QueryState>
      </Section>

      <Section title="Further results">
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <PendingBlock title="Out-of-time result">
            The pre-registered test on August to December 2025, scored once. It appears here when the dashboard API serves
            the locked result.
          </PendingBlock>
          <PendingBlock title="Metrics by service">
            Validation error for each of the five services, from the same out-of-fold predictions. It appears here when the
            dashboard API serves it.
          </PendingBlock>
        </div>
      </Section>

      <Section title="What the dispersion range means">
        <div className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-700 shadow-sm">
          <p>
            Each estimate can carry a low and a high value. They come from refitting the rate table on many resampled sets
            of municipalities and keeping the 5th and 95th percentile of each rate.
          </p>
          <p>
            The range shows how much an estimate would move if a different set of municipalities had been observed. It is
            not a confidence interval, and a range of zero width means every resampled table gave the same rate, usually
            because the stratum had no observed claims.
          </p>
        </div>
      </Section>

      <Section title="Limitations">
        <ul className="flex list-disc flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 pl-8 text-sm text-slate-700 shadow-sm">
          {LIMITATIONS.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
      </Section>

      <Section title="Who the estimates cannot see">
        <PendingBlock title="Private-plan coverage by state">
          The share of each state&apos;s population with a private health plan, from the ANS Caderno de Informação da Saúde
          Suplementar. Everyone outside that share is outside these estimates. It appears here when the dashboard API serves
          the table.
        </PendingBlock>
      </Section>

      <Section title="From claims to potential">
        <ol className="flex list-decimal flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 pl-8 text-sm text-slate-700 shadow-sm">
          <li>Claims and active beneficiaries come from ANS open data for the seven North states.</li>
          <li>The model turns them into a rate per 1,000 beneficiaries for each state, service, age bucket and sex.</li>
          <li>Each municipality cell gets expected events: its predicted rate times its beneficiaries.</li>
          <li>Plans by city splits those expected events across operators and plans by their share of beneficiaries.</li>
        </ol>
      </Section>

      <Section title="Evidence types">
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
          <EvidenceLegend />
        </div>
      </Section>
    </>
  );
}

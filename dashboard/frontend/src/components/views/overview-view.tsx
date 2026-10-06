"use client";

import type { ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { EvidenceBadge, EvidenceLegend, MeasureValue, formatNumber, formatTick } from "@/components/evidence/evidence-badge";
import { PageHeader, Section } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { StatTile, TileEmpty, TileSkeleton } from "@/components/stat-tile";
import { useMeta, useModels, usePotential, useResolvedFilters } from "@/lib/api/hooks";
import { exposureMeasure } from "@/lib/api/measures";
import type { Filters, GateStatus, Meta } from "@/lib/api/types";
import { COLORS } from "@/lib/colors";
import { overviewDistributions, summarizeOverview } from "@/lib/overview";
import { showsBadge } from "@/lib/visibility";
import {
  BADGE_OF,
  CROSS_SERVICE_UNIT,
  UF_NAMES,
  sentence,
  serviceLabel,
  sexLabel,
  type EvidenceType,
  type Uf,
} from "@/lib/domain";

/** True when the "Values shown" filter hides a value backed by these evidence types. */
function hiddenByEvidenceFilter(filters: Filters, types: EvidenceType[]): boolean {
  const selected = filters.evidence_type;
  return selected !== undefined && !types.some((type) => BADGE_OF[type] === BADGE_OF[selected]);
}

function selectionSummary(filters: Filters, meta: Meta): string {
  const period = meta.periods.find((item) => item.period_code === filters.period);
  return [
    period?.label ?? filters.period,
    filters.uf ? (UF_NAMES[filters.uf as Uf] ?? filters.uf) : "All North states",
    filters.service ? serviceLabel(filters.service) : "All services",
    filters.age ? `Age ${filters.age}` : "All ages",
    filters.sex ? sexLabel(filters.sex) : "Both sexes",
  ]
    .filter(Boolean)
    .join(" · ");
}

const GATE_LABELS: Record<GateStatus, string> = {
  PASS: "Available",
  WARN: "Available, with a warning",
  BLOCK: "Unavailable",
};

const GATE_STYLES: Record<GateStatus, string> = {
  PASS: "bg-accent-50 text-accent-800",
  WARN: "bg-amber-50 text-amber-900",
  BLOCK: "bg-red-50 text-red-800",
};

function HiddenValue() {
  return <TileEmpty>Hidden by the &quot;Values shown&quot; filter.</TileEmpty>;
}

function SummaryTiles() {
  const { filters: selected } = useFilters();
  const meta = useMeta();
  const { filters, ready } = useResolvedFilters(selected);
  const potential = usePotential(filters, ready);
  const models = useModels();

  const loading = potential.isPending;
  const summary = potential.data ? summarizeOverview(potential.data) : null;
  const period = meta.data?.periods.find((item) => item.period_code === filters.period);
  // The plans layer gate is graded by the server for the current period only.
  const plansGate = meta.data?.gates.plans;
  const currentPeriod = meta.data?.periods.find((item) => item.is_current);
  const modelNames = (summary?.modelIds ?? []).map(
    (id) => models.data?.find((card) => card.model_id === id)?.display_name ?? id,
  );
  const exposureEvidence: EvidenceType[] = ["OBSERVED"];
  const eventsEvidence: EvidenceType[] = summary?.expectedEventsEvidence.length
    ? summary.expectedEventsEvidence
    : ["MODEL_PREDICTED"];
  const exposureHidden = hiddenByEvidenceFilter(selected, exposureEvidence);
  const eventsHidden = hiddenByEvidenceFilter(selected, eventsEvidence);

  const dataTile = (content: ReactNode) => {
    if (loading) return <TileSkeleton />;
    if (!summary) return <TileEmpty />;
    return content;
  };

  // The summary waits for the metadata (it resolves the period), so a metadata failure is shown
  // here too instead of leaving the tiles loading.
  const failed = potential.isError ? potential : meta.isError ? meta : null;
  if (failed) {
    return (
      <div
        role="alert"
        className="flex flex-col gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between"
      >
        <span>
          Could not load the summary for this selection. {failed.error instanceof Error ? failed.error.message : ""}
        </span>
        <button
          type="button"
          onClick={() => failed.refetch()}
          className="self-start rounded-md border border-red-300 bg-white px-3 py-1 text-xs font-medium text-red-800 hover:bg-red-100 sm:self-auto"
        >
          Try again
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {meta.data && (
        <p className="text-sm text-slate-600">
          <span className="font-medium text-slate-700">Selection:</span> {selectionSummary(filters, meta.data)}
        </p>
      )}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <StatTile
          label="Beneficiary exposure"
          muted={exposureHidden}
          caption="Active beneficiaries in the selection, counted once per municipality, age and sex."
        >
          {exposureHidden ? (
            <HiddenValue />
          ) : (
            dataTile(
              <span className="text-2xl font-semibold">
                <MeasureValue measure={exposureMeasure(summary?.exposure ?? null)} digits={0} />
              </span>,
            )
          )}
        </StatTile>

        <StatTile
          label="Expected events"
          muted={eventsHidden}
          caption={
            filters.service
              ? `Predicted ${serviceLabel(filters.service).toLowerCase()} events for the selection.`
              : `Sum across services, in ${CROSS_SERVICE_UNIT}. Events are not distinct people.`
          }
        >
          {eventsHidden ? (
            <HiddenValue />
          ) : (
            dataTile(
              <span className="inline-flex flex-wrap items-center gap-1.5 text-2xl font-semibold tabular-nums">
                {formatNumber(summary?.expectedEvents ?? null, 1)}
                {eventsEvidence.map((type) => (
                  <EvidenceBadge key={type} type={type} />
                ))}
              </span>,
            )
          )}
        </StatTile>

        <StatTile
          label="Reference period"
          caption={period?.is_current ? "Most recent period loaded." : "Earlier period selected in the filters."}
        >
          {period ? <p className="text-2xl font-semibold">{period.label}</p> : <TileSkeleton />}
        </StatTile>

        <StatTile label="Model version" caption={modelNames.length ? modelNames.join(", ") : undefined}>
          {dataTile(
            <p className="break-all font-mono text-lg font-semibold">
              {summary?.modelVersions.length ? summary.modelVersions.join(", ") : "Not recorded"}
            </p>,
          )}
        </StatTile>

        <StatTile
          label="Plans by city layer"
          caption={
            plansGate ? (
              <>
                {sentence(plansGate.reason)}. Status for the current period, {currentPeriod?.label ?? "not set"}
                {period && currentPeriod && period.period_code !== currentPeriod.period_code
                  ? "; open Plans by city to check the selected period."
                  : "."}
              </>
            ) : undefined
          }
        >
          {plansGate ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded px-2 py-0.5 text-sm font-semibold ${GATE_STYLES[plansGate.status]}`}>
                {GATE_LABELS[plansGate.status]}
              </span>
              <span className="rounded border border-slate-200 px-1.5 py-px text-[0.65rem] font-semibold uppercase tracking-wide text-slate-500">
                {plansGate.status}
              </span>
            </div>
          ) : (
            <TileSkeleton />
          )}
        </StatTile>
      </div>
    </div>
  );
}

function ChartCard({
  title,
  badges,
  caption,
  className = "",
  children,
}: {
  title: string;
  badges: EvidenceType[];
  caption: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <figure className={`flex min-w-0 flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm ${className}`}>
      <figcaption className="flex flex-wrap items-center gap-2 text-sm font-semibold text-slate-800">
        {title}
        {badges.map((type) => (
          <EvidenceBadge key={type} type={type} />
        ))}
      </figcaption>
      {children}
      <p className="text-xs text-slate-500">{caption}</p>
    </figure>
  );
}

function Distribution() {
  const { filters: selected } = useFilters();
  const { filters, ready, meta } = useResolvedFilters(selected);
  const potential = usePotential(filters, ready);
  const showObserved = showsBadge(selected, "observed");
  const showPredicted = showsBadge(selected, "predicted");
  const unit = filters.service ? "expected events" : CROSS_SERVICE_UNIT;
  const rateUnit = filters.service ? "per 1,000 beneficiaries" : `${CROSS_SERVICE_UNIT} per 1,000 beneficiaries`;
  const sexes = filters.sex ? sexLabel(filters.sex).toLowerCase() : "both sexes";

  return (
    <QueryState query={potential} label="the distribution" dependsOn={meta}>
      {(rows) => {
        if (rows.length === 0) return <TileEmpty />;
        const { byService, byAge, byState } = overviewDistributions(rows);
        const hiddenPredicted = <TileEmpty>Hidden by the &quot;Values shown&quot; filter.</TileEmpty>;
        return (
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <ChartCard
              title="Expected events by service"
              badges={showPredicted ? ["MODEL_PREDICTED"] : []}
              caption={`Predicted expected events per service for the selection. Summed across services they are ${CROSS_SERVICE_UNIT}, not distinct people.`}
            >
              {showPredicted ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={byService.map((entry) => ({ name: serviceLabel(entry.service), events: entry.events }))}
                      layout="vertical"
                      margin={{ top: 4, right: 56, bottom: 4, left: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke={COLORS.grid} />
                      <XAxis type="number" tick={{ fontSize: 12, fill: COLORS.axis }} tickFormatter={(value) => formatTick(Number(value))} />
                      <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11, fill: COLORS.axis }} />
                      <Tooltip formatter={(value) => formatNumber(Number(value), 1)} />
                      <Bar dataKey="events" name="Expected events" fill={COLORS.predicted} isAnimationActive={false} radius={[0, 3, 3, 0]}>
                        <LabelList
                          dataKey="events"
                          position="right"
                          formatter={(value) => formatNumber(Number(value), 1)}
                          style={{ fontSize: 11, fill: COLORS.axis }}
                        />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                hiddenPredicted
              )}
            </ChartCard>

            <ChartCard
              title="Rate per 1,000 by age"
              badges={[
                ...(showObserved ? (["OBSERVED_DERIVED"] as const) : []),
                ...(showPredicted ? (["MODEL_PREDICTED"] as const) : []),
              ]}
              caption={`Green: observed claims over beneficiaries. Blue: the model's predicted rate. In ${rateUnit}, for ${sexes}; each municipality, age and sex is counted once.`}
            >
              {showObserved || showPredicted ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={byAge} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={COLORS.grid} />
                      <XAxis dataKey="age" tick={{ fontSize: 12, fill: COLORS.axis }} />
                      <YAxis tick={{ fontSize: 12, fill: COLORS.axis }} width={44} tickFormatter={(value) => formatTick(Number(value))} />
                      <Tooltip formatter={(value) => formatNumber(Number(value), 2)} />
                      {showObserved && <Bar dataKey="observedRate" name="Observed" fill={COLORS.observed} isAnimationActive={false} radius={[3, 3, 0, 0]} />}
                      {showPredicted && <Bar dataKey="predictedRate" name="Predicted" fill={COLORS.predicted} isAnimationActive={false} radius={[3, 3, 0, 0]} />}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <TileEmpty>Hidden by the &quot;Values shown&quot; filter.</TileEmpty>
              )}
            </ChartCard>

            <ChartCard
              title="Expected events by state"
              badges={showPredicted ? ["MODEL_PREDICTED"] : []}
              caption={`Predicted expected events per state for the selection, in ${unit}, largest first.`}
              className="lg:col-span-2"
            >
              {showPredicted ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={byState.map((entry) => ({ name: UF_NAMES[entry.uf as Uf] ?? entry.uf, events: entry.events }))}
                      layout="vertical"
                      margin={{ top: 4, right: 56, bottom: 4, left: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke={COLORS.grid} />
                      <XAxis type="number" tick={{ fontSize: 12, fill: COLORS.axis }} tickFormatter={(value) => formatTick(Number(value))} />
                      <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11, fill: COLORS.axis }} />
                      <Tooltip formatter={(value) => formatNumber(Number(value), 1)} />
                      <Bar dataKey="events" name="Expected events" fill={COLORS.predicted} isAnimationActive={false} radius={[0, 3, 3, 0]}>
                        <LabelList
                          dataKey="events"
                          position="right"
                          formatter={(value) => formatNumber(Number(value), 1)}
                          style={{ fontSize: 11, fill: COLORS.axis }}
                        />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                hiddenPredicted
              )}
            </ChartCard>
          </div>
        );
      }}
    </QueryState>
  );
}

export function OverviewView() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="Summary of the estimated utilization of breast cancer care services for the selected filters, with the reference period and the version of the model behind it."
      />
      <FilterBar />

      <Section title="Summary">
        <SummaryTiles />
      </Section>

      <Section title="Distribution">
        <Distribution />
      </Section>

      <Section title="How to read the values">
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
          <EvidenceLegend />
        </div>
      </Section>
    </>
  );
}

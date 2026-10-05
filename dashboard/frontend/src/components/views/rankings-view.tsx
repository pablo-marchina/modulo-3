"use client";

import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { MeasureValue } from "@/components/evidence/evidence-badge";
import { PageHeader, Section, WireframeBlock } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { useRankings, useResolvedFilters } from "@/lib/api/hooks";
import { rankingExpectedEventsMeasure } from "@/lib/api/measures";
import type { RankingMeasure } from "@/lib/api/types";
import { CROSS_SERVICE_UNIT } from "@/lib/domain";

const TOP_N = 5;

const MEASURE_UNITS: Record<RankingMeasure, string> = {
  service_event_equivalents: CROSS_SERVICE_UNIT,
  service_expected_events: "expected events",
};

export function RankingsView() {
  const { filters: selected } = useFilters();
  const { filters, ready } = useResolvedFilters(selected);
  const rankings = useRankings(
    { level: "city", period: filters.period, service: filters.service, top_n: TOP_N },
    ready,
  );

  return (
    <>
      <PageHeader
        title="Rankings"
        description="Municipalities and states ordered by expected events, with the Pareto set of places that combine a high predicted rate and a large covered population."
      />
      <FilterBar fields={["period", "service"]} />

      <Section title="Ranking controls">
        <WireframeBlock
          kind="form"
          title="Level, size and Pareto"
          description="Switch between municipalities and states, choose how many to show, and keep only the Pareto set."
          source="/rankings (level, top_n, pareto)"
        />
      </Section>

      <Section title="Ranking">
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <WireframeBlock
            kind="chart"
            title="Top municipalities by expected events"
            description={`Horizontal bars. Without a service filter the unit is ${CROSS_SERVICE_UNIT}.`}
            source="/rankings"
          />
          <WireframeBlock
            kind="chart"
            title="Pareto view"
            description="Scatter of predicted rate against covered beneficiaries, Pareto set highlighted."
            source="/rankings?pareto=true"
          />
        </div>
        <QueryState query={rankings} label="rankings">
          {(rows) => (
            <ol className="flex flex-col divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
              {rows.map((row) => (
                <li key={row.cd_municipio ?? row.sg_uf} className="flex flex-col gap-1 px-3 py-2 text-sm sm:flex-row sm:items-center sm:justify-between">
                  <span>
                    <span className="mr-2 font-semibold text-slate-500">{row.rank}.</span>
                    {row.nm_municipio ?? row.sg_uf} <span className="text-slate-500">({row.sg_uf})</span>
                    {row.pareto && (
                      <span className="ml-2 rounded bg-teal-50 px-1.5 py-px text-[0.65rem] font-semibold uppercase text-teal-800">
                        Pareto
                      </span>
                    )}
                  </span>
                  <MeasureValue measure={rankingExpectedEventsMeasure(row)} unit={MEASURE_UNITS[row.measure]} />
                </li>
              ))}
            </ol>
          )}
        </QueryState>
      </Section>
    </>
  );
}

"use client";

import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { MeasureValue } from "@/components/evidence/evidence-badge";
import { PageHeader, Section, WireframeBlock } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { usePotential, useResolvedFilters } from "@/lib/api/hooks";
import { expectedEventsMeasure, exposureMeasure, observedRateMeasure, predictedRateMeasure } from "@/lib/api/measures";
import type { PotentialRow } from "@/lib/api/types";
import { BADGE_OF, serviceLabel, sexLabel } from "@/lib/domain";

const SAMPLE_SIZE = 8;

function SampleTable({ rows }: { rows: PotentialRow[] }) {
  const { filters } = useFilters();
  const showObserved = !filters.evidence_type || BADGE_OF[filters.evidence_type] === "observed";
  const showPredicted = !filters.evidence_type || BADGE_OF[filters.evidence_type] === "predicted";

  if (rows.length === 0) {
    return <p className="text-sm text-slate-600">No cells match the selected filters.</p>;
  }

  return (
    <div className="relative overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table className="w-full min-w-[640px] text-left text-sm">
        <caption className="sr-only">Sample of municipality cells</caption>
        <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th scope="col" className="px-3 py-2 font-medium">Municipality</th>
            <th scope="col" className="px-3 py-2 font-medium">Service</th>
            <th scope="col" className="px-3 py-2 font-medium">Age</th>
            <th scope="col" className="px-3 py-2 font-medium">Sex</th>
            <th scope="col" className="px-3 py-2 font-medium">Exposure</th>
            {showObserved && <th scope="col" className="px-3 py-2 font-medium">Observed rate / 1,000</th>}
            {showPredicted && <th scope="col" className="px-3 py-2 font-medium">Predicted rate / 1,000</th>}
            {showPredicted && <th scope="col" className="px-3 py-2 font-medium">Expected events</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.slice(0, SAMPLE_SIZE).map((row) => (
            <tr key={`${row.cd_municipio}-${row.category}-${row.age_bucket}-${row.sexo}`}>
              <td className="px-3 py-2">
                {row.nm_municipio ?? row.cd_municipio} <span className="text-slate-500">({row.sg_uf})</span>
              </td>
              <td className="px-3 py-2">{serviceLabel(row.category)}</td>
              <td className="px-3 py-2">{row.age_bucket}</td>
              <td className="px-3 py-2">{sexLabel(row.sexo)}</td>
              <td className="px-3 py-2">
                <MeasureValue measure={exposureMeasure(row.exposure)} digits={0} compact />
              </td>
              {showObserved && (
                <td className="px-3 py-2">
                  <MeasureValue measure={observedRateMeasure(row)} compact />
                </td>
              )}
              {showPredicted && (
                <td className="px-3 py-2">
                  <MeasureValue measure={predictedRateMeasure(row)} compact />
                </td>
              )}
              {showPredicted && (
                <td className="px-3 py-2">
                  <MeasureValue measure={expectedEventsMeasure(row)} compact />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function MunicipalitiesView() {
  const { filters: selected } = useFilters();
  const { filters, ready } = useResolvedFilters(selected);
  const potential = usePotential(filters, ready);

  return (
    <>
      <PageHeader
        title="Municipalities"
        description="Observed and predicted utilization for one municipality, broken down by service, age and sex."
      />
      <FilterBar />

      <Section title="Municipality">
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
          <WireframeBlock
            kind="form"
            title="Municipality search"
            description="Search by name or IBGE code within the selected state."
            source="/meta, /potential"
          />
          <WireframeBlock
            kind="chart"
            title="Observed and predicted rate by service"
            description="Paired bars per service, each value with its badge. Zero observed claims are shown as zero, not hidden."
            source="/potential?municipality="
            className="lg:col-span-2"
          />
        </div>
      </Section>

      <Section title="Cells (sample from the data layer)">
        <QueryState query={potential} label="municipality cells">
          {(rows) => <SampleTable rows={rows} />}
        </QueryState>
        <WireframeBlock
          kind="table"
          title="Full cell table"
          description="Every service, age and sex cell of the municipality, sortable, with export to CSV."
          source="/potential"
        />
      </Section>
    </>
  );
}

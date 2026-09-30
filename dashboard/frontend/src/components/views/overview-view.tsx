"use client";

import { FilterBar } from "@/components/filters/filter-bar";
import { EvidenceBadge, EvidenceLegend } from "@/components/evidence/evidence-badge";
import { PageHeader, Section, WireframeBlock } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { useMeta } from "@/lib/api/hooks";

export function OverviewView() {
  const meta = useMeta();

  return (
    <>
      <PageHeader
        title="Overview"
        description="Summary of the estimated utilization of breast cancer care services for the selected filters, with the reference period and the version of the model behind it."
      />
      <FilterBar />

      <Section title="Summary">
        <QueryState query={meta} label="summary">
          {(data) => (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
              <WireframeBlock kind="tile" title="Beneficiary exposure" source="/potential">
                <EvidenceBadge type="OBSERVED" />
              </WireframeBlock>
              <WireframeBlock kind="tile" title="Expected events" source="/potential">
                <EvidenceBadge type="MODEL_PREDICTED" />
              </WireframeBlock>
              <WireframeBlock kind="tile" title="Reference period" source="/meta">
                <p className="text-sm text-slate-800">
                  {data.periods.find((period) => period.is_current)?.label ?? "n/a"}
                </p>
              </WireframeBlock>
              <WireframeBlock kind="tile" title="Model version" source="/meta">
                <p className="break-all font-mono text-xs text-slate-800">{data.model_version}</p>
              </WireframeBlock>
              <WireframeBlock kind="tile" title="Data layers" source="/meta">
                <p className="text-sm text-slate-800">Plans by city: {data.gates.plans.status}</p>
              </WireframeBlock>
            </div>
          )}
        </QueryState>
      </Section>

      <Section title="Distribution">
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <WireframeBlock
            kind="chart"
            title="Expected events by service"
            description="Bars per service. The total across services is labeled service-event equivalents."
            source="/potential"
          />
          <WireframeBlock
            kind="chart"
            title="Predicted rate per 1,000 by age and sex"
            description="Grouped bars in the canonical age order, observed rate shown next to the predicted rate."
            source="/potential"
          />
          <WireframeBlock
            kind="map"
            title="Expected events by state"
            description="North region map shaded by expected events, with private plan coverage by state as context."
            source="/rankings?level=state"
            className="lg:col-span-2"
          />
        </div>
      </Section>

      <Section title="How to read the values">
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
          <EvidenceLegend />
        </div>
      </Section>
    </>
  );
}

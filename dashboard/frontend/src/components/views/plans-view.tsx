"use client";

import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { EvidenceBadge } from "@/components/evidence/evidence-badge";
import { PageHeader, Section, UnavailableNotice, WireframeBlock } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { usePlans, useResolvedFilters } from "@/lib/api/hooks";

function PlansLayout({ muted }: { muted: boolean }) {
  return (
    <div className={`grid grid-cols-1 gap-3 lg:grid-cols-3 ${muted ? "opacity-50" : ""}`} aria-hidden={muted}>
      <WireframeBlock
        kind="form"
        title="Services that count"
        description="Choose which services enter the total, then filter by operator and plan."
        source="/plans"
      />
      <WireframeBlock
        kind="chart"
        title="Expected events by operator and plan"
        description="Stacked bars per plan within the selected municipality."
        source="/plans"
        className="lg:col-span-2"
      >
        <EvidenceBadge type="POST_STRATIFIED" />
      </WireframeBlock>
      <WireframeBlock
        kind="table"
        title="Plan × municipality table"
        description="Operator, plan, sex, age, beneficiaries and expected events. Plan behavior is not modeled: every plan shares the municipality rate for the same profile."
        source="/plans"
        className="lg:col-span-3"
      />
    </div>
  );
}

export function PlansView() {
  const { filters: selected } = useFilters();
  const { filters, ready } = useResolvedFilters(selected);
  const plans = usePlans(filters.period, ready);

  return (
    <>
      <PageHeader
        title="Plans by city"
        description="Municipality potential distributed across health plan operators and plans, in proportion to their beneficiaries. Available only when the plan identifiers pass the data-quality check."
      />
      <FilterBar fields={["period", "uf", "service", "age", "sex"]} />

      <Section title="Plans">
        <QueryState query={plans} label="plans by city">
          {(response) => (
            <div className="flex flex-col gap-3">
              {!response.available && (
                <UnavailableNotice
                  title="This layer is not available for the selected period."
                  status={response.gate.provisional ? "closed, provisional check" : "closed"}
                  reason={response.gate.reason}
                />
              )}
              <PlansLayout muted={!response.available} />
            </div>
          )}
        </QueryState>
      </Section>
    </>
  );
}

"use client";

import type { ReactNode } from "react";
import { useMeta } from "@/lib/api/hooks";
import type { Filters } from "@/lib/api/types";
import {
  BADGE_LABELS,
  BADGE_OF,
  UF_NAMES,
  serviceLabel,
  sexLabel,
  sortAgeBuckets,
  type EvidenceType,
  type Uf,
} from "@/lib/domain";
import { QueryState } from "@/components/query-state";
import { useFilters } from "./filters-context";

export type FilterField = "period" | "uf" | "service" | "age" | "sex" | "evidence_type";

const ALL_FIELDS: FilterField[] = ["period", "uf", "service", "age", "sex", "evidence_type"];

type Option = { value: string; label: string };

function Select({
  id,
  label,
  value,
  options,
  allLabel,
  onChange,
}: {
  id: string;
  label: string;
  value: string | undefined;
  options: Option[];
  allLabel?: string;
  onChange: (value: string | undefined) => void;
}) {
  return (
    <label htmlFor={id} className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
      {label}
      <select
        id={id}
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value || undefined)}
        className="h-9 w-full min-w-0 rounded-md border border-slate-300 bg-white px-2 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20"
      >
        {allLabel !== undefined && <option value="">{allLabel}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

/**
 * The filter bar shared by every view. Its options come from the API metadata, so the
 * filters always list exactly the values present in the data. Views choose which
 * fields to show.
 */
export function FilterBar({ fields = ALL_FIELDS }: { fields?: FilterField[] }) {
  const meta = useMeta();
  const { filters, setFilter, resetFilters } = useFilters();

  return (
    <section aria-label="Filters" className="rounded-lg border border-slate-200 bg-white p-3 shadow-sm">
      <QueryState query={meta} label="filters" compact>
        {(data) => {
          const evidenceOptions = [...new Set(data.evidence_types.map((type) => BADGE_OF[type]))].map((badge) => ({
            value: data.evidence_types.find((type) => BADGE_OF[type] === badge) as string,
            label: BADGE_LABELS[badge],
          }));
          const controls: Record<FilterField, ReactNode> = {
            period: (
              <Select
                id="filter-period"
                label="Reference period"
                value={filters.period ?? data.periods.find((period) => period.is_current)?.period_code}
                options={data.periods.map((period) => ({ value: period.period_code, label: period.label }))}
                // Picking the current period is the default, not a filter, so it does not count as one.
                onChange={(value) =>
                  setFilter(
                    "period",
                    value === data.periods.find((period) => period.is_current)?.period_code ? undefined : value,
                  )
                }
              />
            ),
            uf: (
              <Select
                id="filter-uf"
                label="State"
                value={filters.uf}
                allLabel="All North states"
                options={data.ufs.map((uf) => ({ value: uf, label: `${UF_NAMES[uf as Uf] ?? uf} (${uf})` }))}
                onChange={(value) => setFilter("uf", value)}
              />
            ),
            service: (
              <Select
                id="filter-service"
                label="Service"
                value={filters.service}
                allLabel="All services"
                options={data.services.map((service) => ({ value: service, label: serviceLabel(service) }))}
                onChange={(value) => setFilter("service", value)}
              />
            ),
            age: (
              <Select
                id="filter-age"
                label="Age"
                value={filters.age}
                allLabel="All ages"
                options={sortAgeBuckets(data.age_buckets).map((age) => ({ value: age, label: age }))}
                onChange={(value) => setFilter("age", value)}
              />
            ),
            sex: (
              <Select
                id="filter-sex"
                label="Sex"
                value={filters.sex}
                allLabel="Both"
                options={data.sexes.map((sex) => ({ value: sex, label: sexLabel(sex) }))}
                onChange={(value) => setFilter("sex", value)}
              />
            ),
            evidence_type: (
              <Select
                id="filter-evidence"
                label="Values shown"
                value={filters.evidence_type}
                allLabel="All evidence types"
                options={evidenceOptions}
                onChange={(value) => setFilter("evidence_type", value as EvidenceType | undefined)}
              />
            ),
          };
          return (
            <div className="flex flex-col gap-3">
              <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
                {fields.map((field) => (
                  <div key={field} className="min-w-0">
                    {controls[field]}
                  </div>
                ))}
              </div>
              {hasActiveFilters(filters) && (
                <button
                  type="button"
                  onClick={resetFilters}
                  className="self-start text-xs font-medium text-brand-700 underline-offset-2 hover:underline"
                >
                  Clear filters
                </button>
              )}
            </div>
          );
        }}
      </QueryState>
    </section>
  );
}

function hasActiveFilters(filters: Filters): boolean {
  return Object.values(filters).some((value) => value !== undefined);
}

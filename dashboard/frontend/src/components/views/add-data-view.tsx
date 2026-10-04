"use client";

import { PageHeader, Section, WireframeBlock } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { useMeta } from "@/lib/api/hooks";

export function AddDataView() {
  const meta = useMeta();

  return (
    <>
      <PageHeader
        title="Add new data"
        description="Load a new reference month built from ANS open data. The month is validated before it becomes available in the period selector."
      />

      <Section title="Periods already loaded">
        <QueryState query={meta} label="periods">
          {(data) => (
            <ul className="flex flex-wrap gap-2">
              {data.periods.map((period) => (
                <li
                  key={period.period_code}
                  className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-800"
                >
                  {period.label}
                  {period.is_current && <span className="ml-2 text-xs font-medium text-teal-700">current</span>}
                </li>
              ))}
            </ul>
          )}
        </QueryState>
      </Section>

      <Section title="Upload">
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <WireframeBlock
            kind="form"
            title="Month file"
            description="Reference month, label and the prepared file. Only ANS-derived data is accepted."
            source="POST /datasets"
          />
          <WireframeBlock
            kind="table"
            title="Validation result"
            description="Rows accepted, and every rejected row with its reason (unknown service, age or sex, duplicate cell, inconsistent rate)."
            source="POST /datasets"
          />
        </div>
      </Section>
    </>
  );
}

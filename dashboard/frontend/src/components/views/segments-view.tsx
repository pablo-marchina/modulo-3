"use client";

import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { MeasureValue } from "@/components/evidence/evidence-badge";
import { PageHeader, Section } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { TileEmpty } from "@/components/stat-tile";
import { useMunicipalityOptions, useResolvedFilters, useSegments } from "@/lib/api/hooks";
import { exposureMeasure } from "@/lib/api/measures";
import type { Segment } from "@/lib/api/types";

type Group = { clusterId: number; label: string; members: Segment[] };

function groupByCluster(segments: Segment[]): Group[] {
  const groups = new Map<number, Group>();
  for (const segment of segments) {
    const group = groups.get(segment.cluster_id) ?? { clusterId: segment.cluster_id, label: segment.cluster_label, members: [] };
    group.members.push(segment);
    groups.set(segment.cluster_id, group);
  }
  return [...groups.values()].sort((a, b) => a.clusterId - b.clusterId);
}

export function SegmentsView() {
  const { filters: selected } = useFilters();
  const { filters, ready, meta } = useResolvedFilters(selected);
  const segments = useSegments(filters.period, ready);
  const names = useMunicipalityOptions(filters.period, undefined);
  const nameOf = (code: string) => names.options?.find((option) => option.cd_municipio === code)?.nm_municipio ?? code;

  return (
    <>
      <PageHeader
        title="Segments"
        description="Municipalities grouped by how their utilization profile compares, so places that behave alike can be looked at together. Segments sit next to the model estimates; they do not replace them."
      />
      <FilterBar fields={["period", "uf"]} />

      <Section title="Segments">
        <QueryState query={segments} label="segments" dependsOn={meta}>
          {(data) => {
            if (data.length === 0) {
              return (
                <TileEmpty>
                  The dashboard server has no segments for this period, so there is nothing to group. The estimates in the
                  other views do not depend on them.
                </TileEmpty>
              );
            }
            const rows = data.filter((segment) => !filters.uf || segment.sg_uf === filters.uf);
            if (rows.length === 0) return <TileEmpty>No municipality of this state is in a segment for this period.</TileEmpty>;
            return (
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
                {groupByCluster(rows).map((group) => (
                  <div key={group.clusterId} className="flex min-w-0 flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                    <h3 className="text-sm font-semibold text-slate-800">{group.label}</h3>
                    <ul className="flex flex-col divide-y divide-slate-100 text-sm">
                      {group.members.map((member) => (
                        <li key={member.cd_municipio} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
                          <span className="min-w-0">
                            {nameOf(member.cd_municipio)} <span className="text-slate-500">({member.sg_uf})</span>
                          </span>
                          <MeasureValue measure={exposureMeasure(member.exposure)} digits={0} unit="beneficiaries" compact />
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            );
          }}
        </QueryState>
      </Section>
    </>
  );
}

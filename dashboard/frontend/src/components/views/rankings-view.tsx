"use client";

import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { COLORS } from "@/lib/colors";
import { ExportButton } from "@/components/export-button";
import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { BadgeKey, EvidenceBadge, MeasureValue, formatNumber, formatTick } from "@/components/evidence/evidence-badge";
import { PageHeader, Section } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { TileEmpty } from "@/components/stat-tile";
import { useRankings, useResolvedFilters } from "@/lib/api/hooks";
import { exposureMeasure, rankingExpectedEventsMeasure } from "@/lib/api/measures";
import type { ExportColumn, RankingLevel, RankingMeasure, RankingParams, RankingRow } from "@/lib/api/types";
import { CROSS_SERVICE_UNIT, UF_NAMES, serviceLabel, type Uf } from "@/lib/domain";

const MEASURE_UNITS: Record<RankingMeasure, string> = {
  service_event_equivalents: CROSS_SERVICE_UNIT,
  service_expected_events: "expected events",
};

const TOP_N_OPTIONS = [10, 25, 50] as const;
const CHART_ROWS = 15;

function placeName(row: RankingRow): string {
  if (row.level === "state") return UF_NAMES[row.sg_uf as Uf] ?? row.sg_uf ?? "";
  return row.nm_municipio ?? row.cd_municipio ?? "";
}

function Controls({
  level,
  topN,
  paretoOnly,
  onLevel,
  onTopN,
  onPareto,
}: {
  level: RankingLevel;
  topN: number | undefined;
  paretoOnly: boolean;
  onLevel: (level: RankingLevel) => void;
  onTopN: (topN: number | undefined) => void;
  onPareto: (paretoOnly: boolean) => void;
}) {
  const selectClass =
    "h-9 w-full min-w-0 rounded-md border border-slate-300 bg-white px-2 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20";
  return (
    <div className="grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-white p-3 shadow-sm sm:grid-cols-3">
      <label htmlFor="ranking-level" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
        Level
        <select id="ranking-level" value={level} onChange={(event) => onLevel(event.target.value as RankingLevel)} className={selectClass}>
          <option value="city">Municipalities</option>
          <option value="state">States</option>
        </select>
      </label>
      <label htmlFor="ranking-top" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
        Show
        <select
          id="ranking-top"
          value={topN ?? "all"}
          onChange={(event) => onTopN(event.target.value === "all" ? undefined : Number(event.target.value))}
          className={selectClass}
        >
          {TOP_N_OPTIONS.map((value) => (
            <option key={value} value={value}>
              Top {value}
            </option>
          ))}
          <option value="all">All</option>
        </select>
      </label>
      <label htmlFor="ranking-pareto" className="col-span-2 flex items-center gap-2 self-end pb-2 text-sm text-slate-700 sm:col-span-1">
        <input
          id="ranking-pareto"
          type="checkbox"
          checked={paretoOnly}
          onChange={(event) => onPareto(event.target.checked)}
          className="h-4 w-4 rounded border-slate-300 accent-brand-700 focus:ring-brand-600"
        />
        Pareto set only
      </label>
    </div>
  );
}

function RankingChart({ rows, service }: { rows: RankingRow[]; service: string | undefined }) {
  const data = rows.slice(0, CHART_ROWS).map((row) => ({ name: placeName(row), events: row.expected_events }));
  return (
    <figure className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <figcaption className="flex flex-wrap items-center gap-2 text-sm font-semibold text-slate-800">
        {service
          ? `Expected ${serviceLabel(service).toLowerCase()} events`
          : `Expected events across services, in ${CROSS_SERVICE_UNIT}`}
        <EvidenceBadge type="MODEL_PREDICTED" />
      </figcaption>
      <div className="w-full" style={{ height: Math.max(160, data.length * 28 + 40) }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 64, bottom: 4, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke={COLORS.grid} />
            <XAxis type="number" tick={{ fontSize: 12, fill: COLORS.axis }} tickFormatter={(value) => formatTick(Number(value))} />
            <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 11, fill: COLORS.axis }} />
            <Tooltip formatter={(value) => formatNumber(Number(value), 1)} />
            <Bar isAnimationActive={false} dataKey="events" name="Expected events" fill={COLORS.predicted} radius={[0, 3, 3, 0]}>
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
      {rows.length > CHART_ROWS && (
        <p className="text-xs text-slate-500">The chart shows the first {CHART_ROWS} places; the table lists them all.</p>
      )}
    </figure>
  );
}

/**
 * Observed rate against covered beneficiaries for every place of the level, with the Pareto set
 * (places no other place beats on both) highlighted. It reads the full ranking rather than the
 * top N on screen, because the Pareto set is defined over every place.
 */
function ParetoChart({ rows }: { rows: RankingRow[] }) {
  const points = rows
    .filter((row) => row.exposure >= 1 && row.observed_rate_per_1000 !== null)
    .map((row) => ({ name: placeName(row), exposure: row.exposure, rate: row.observed_rate_per_1000, pareto: row.pareto }));
  const pareto = points.filter((point) => point.pareto);
  const others = points.filter((point) => !point.pareto);
  // A log axis left to itself picks awkward ticks; powers of ten across the data read at a glance.
  const largest = Math.max(1, ...points.map((point) => point.exposure));
  const ticks = Array.from({ length: Math.ceil(Math.log10(largest)) + 1 }, (_, power) => 10 ** power);

  return (
    <figure className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <figcaption className="flex flex-wrap items-center gap-2 text-sm font-semibold text-slate-800">
        Observed rate against covered beneficiaries
        <EvidenceBadge type="OBSERVED_DERIVED" />
      </figcaption>
      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 8, right: 16, bottom: 20, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={COLORS.grid} />
            <XAxis
              type="number"
              dataKey="exposure"
              name="Beneficiaries"
              scale="log"
              domain={[1, ticks[ticks.length - 1]]}
              ticks={ticks}
              tick={{ fontSize: 12, fill: COLORS.axis }}
              tickFormatter={(value) => formatTick(Number(value))}
              label={{ value: "Beneficiaries (log scale)", position: "insideBottom", offset: -12, fontSize: 12, fill: COLORS.axis }}
            />
            <YAxis
              type="number"
              dataKey="rate"
              name="Observed rate per 1,000"
              width={48}
              tick={{ fontSize: 12, fill: COLORS.axis }}
            />
            <ZAxis range={[36, 36]} />
            <Tooltip
              cursor={{ strokeDasharray: "3 3" }}
              content={({ active, payload }) => {
                const point = active ? (payload?.[0]?.payload as (typeof points)[number] | undefined) : undefined;
                if (!point) return null;
                return (
                  <div className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 shadow-sm">
                    <p className="font-semibold text-slate-900">{point.name}</p>
                    <p>{formatNumber(point.exposure, 0)} beneficiaries</p>
                    <p>Observed rate {formatNumber(point.rate, 2)} per 1,000</p>
                    {point.pareto && <p className="font-medium text-accent-800">In the Pareto set</p>}
                  </div>
                );
              }}
            />
            <Scatter isAnimationActive={false} name="Other places" data={others} fill={COLORS.neutral} />
            <Scatter isAnimationActive={false} name="Pareto set" data={pareto} fill={COLORS.observed} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-slate-500">
        Green: the Pareto set, {pareto.length} of {points.length} places, where no other place has both a higher observed rate
        and more beneficiaries. Grey: every other place. Places with no beneficiaries are left out.
      </p>
    </figure>
  );
}

function RankingTable({ rows, crossService }: { rows: RankingRow[]; crossService: boolean }) {
  return (
    <div className="flex flex-col gap-2">
      {crossService && (
        <p className="text-xs text-slate-500">
          With every service counted, the predicted rate is the average rate of a single service, while expected events
          add up all five services. Beneficiaries times that rate gives the expected events of an average service, not
          the total.
        </p>
      )}
      <div className="relative overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full min-w-[720px] text-left text-sm">
          <caption className="sr-only">Ranking by expected events</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">Rank</th>
              <th scope="col" className="px-3 py-2 font-medium">Place</th>
              <th scope="col" className="px-3 py-2 font-medium">State</th>
              <th scope="col" className="px-3 py-2 font-medium">Beneficiaries</th>
              <th scope="col" className="px-3 py-2 font-medium">
                {crossService ? "Predicted rate / 1,000 (per service)" : "Predicted rate / 1,000"}
              </th>
              <th scope="col" className="px-3 py-2 font-medium">Expected events</th>
              <th scope="col" className="px-3 py-2 font-medium">Pareto set</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row) => (
              <tr key={row.cd_municipio ?? row.sg_uf ?? row.rank}>
                <td className="px-3 py-2 font-semibold text-slate-500">{row.rank}</td>
                <td className="px-3 py-2">{placeName(row)}</td>
                <td className="px-3 py-2">{row.sg_uf}</td>
                <td className="px-3 py-2">
                  <MeasureValue measure={exposureMeasure(row.exposure)} digits={0} compact />
                </td>
                <td className="px-3 py-2">
                  <MeasureValue measure={{ value: row.predicted_rate_per_1000, evidence_type: "MODEL_PREDICTED" }} compact />
                </td>
                <td className="px-3 py-2">
                  <MeasureValue
                    measure={rankingExpectedEventsMeasure(row)}
                    unit={MEASURE_UNITS[row.measure]}
                    digits={1}
                    compact
                  />
                </td>
                <td className="px-3 py-2">{row.pareto ? "Yes" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <BadgeKey types={["OBSERVED", "MODEL_PREDICTED"]} />
    </div>
  );
}

function exportColumns(crossService: boolean): ExportColumn<RankingRow>[] {
  return [
    { key: "rank", header: "Rank" },
    { key: "level", header: "Level" },
    { key: "cd_municipio", header: "Municipality code" },
    { key: "nm_municipio", header: "Municipality" },
    { key: "sg_uf", header: "State" },
    { key: "service", header: "Service" },
    { key: "exposure", header: "Beneficiaries" },
    {
      key: "predicted_rate_per_1000",
      header: crossService ? "Predicted rate per 1000 (average per service)" : "Predicted rate per 1000",
    },
    { key: "expected_events", header: "Expected events" },
    { key: "measure", header: "Unit" },
    { key: "pareto", header: "Pareto set" },
  ];
}

export function RankingsView() {
  const { filters: selected } = useFilters();
  const { filters, ready, meta } = useResolvedFilters(selected);
  const [level, setLevel] = useState<RankingLevel>("city");
  const [topN, setTopN] = useState<number | undefined>(TOP_N_OPTIONS[0]);
  const [paretoOnly, setParetoOnly] = useState(false);

  const params: RankingParams = {
    level,
    period: filters.period,
    service: filters.service,
    top_n: topN,
    pareto: paretoOnly,
  };
  const rankings = useRankings(params, ready);
  const allPlaces = useRankings({ level, period: filters.period, service: filters.service }, ready);

  return (
    <>
      <PageHeader
        title="Rankings"
        description="Municipalities and states ordered by expected events, with the Pareto set of places that combine a high observed rate and a large covered population."
      />
      <FilterBar fields={["period", "service"]} />

      <Section title="Ranking controls">
        <Controls
          level={level}
          topN={topN}
          paretoOnly={paretoOnly}
          onLevel={setLevel}
          onTopN={setTopN}
          onPareto={setParetoOnly}
        />
      </Section>

      <Section title="Ranking">
        <QueryState query={rankings} label="rankings" dependsOn={meta}>
          {(rows) =>
            rows.length === 0 ? (
              <TileEmpty>No data for this selection.</TileEmpty>
            ) : (
              <div className="flex flex-col gap-3">
                <RankingChart rows={rows} service={filters.service} />
                <ExportButton request={{ table: "rankings", params, columns: exportColumns(!filters.service) }} />
                <RankingTable rows={rows} crossService={!filters.service} />
              </div>
            )
          }
        </QueryState>
      </Section>

      <Section title="Pareto view">
        <QueryState query={allPlaces} label="the Pareto view" dependsOn={meta}>
          {(rows) => (rows.length === 0 ? <TileEmpty>No data for this selection.</TileEmpty> : <ParetoChart rows={rows} />)}
        </QueryState>
      </Section>
    </>
  );
}

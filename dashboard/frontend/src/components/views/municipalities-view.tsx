"use client";

import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { COLORS } from "@/lib/colors";
import { ExportButton } from "@/components/export-button";
import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { BadgeKey, EvidenceBadge, MeasureValue, formatNumber, formatTick } from "@/components/evidence/evidence-badge";
import { PageHeader, Section } from "@/components/layout/wireframe";
import { MunicipalityPicker, resolveMunicipality } from "@/components/municipality-picker";
import { QueryState } from "@/components/query-state";
import { TileEmpty } from "@/components/stat-tile";
import { rowFilters, useMunicipalityOptions, usePotential, useResolvedFilters } from "@/lib/api/hooks";
import { expectedEventsMeasure, exposureMeasure, observedRateMeasure, predictedRateMeasure } from "@/lib/api/measures";
import type { ExportColumn, PotentialRow } from "@/lib/api/types";
import { predictionOriginLabel, serviceLabel, sexLabel, type EvidenceType } from "@/lib/domain";
import { serviceRates, sortCells } from "@/lib/municipality";
import { showsBadge } from "@/lib/visibility";


function RatesChart({ rows, showObserved, showPredicted }: { rows: PotentialRow[]; showObserved: boolean; showPredicted: boolean }) {
  const data = serviceRates(rows).map((rates) => ({
    service: serviceLabel(rates.service),
    observed: rates.observedRate,
    predicted: rates.predictedRate,
  }));

  return (
    <figure className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <figcaption className="flex flex-wrap items-center gap-2 text-sm font-semibold text-slate-800">
        Rate per 1,000 beneficiaries by service
        {showObserved && <EvidenceBadge type="OBSERVED_DERIVED" />}
        {showPredicted && <EvidenceBadge type="MODEL_PREDICTED" />}
      </figcaption>
      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 48, bottom: 4, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke={COLORS.grid} />
            <XAxis type="number" tick={{ fontSize: 12, fill: COLORS.axis }} tickFormatter={(value) => formatTick(Number(value))} />
            <YAxis type="category" dataKey="service" width={130} tick={{ fontSize: 11, fill: COLORS.axis }} />
            <Tooltip formatter={(value) => formatNumber(Number(value), 2)} />
            {showObserved && (
              <Bar isAnimationActive={false} dataKey="observed" name="Observed" fill={COLORS.observed} radius={[0, 3, 3, 0]}>
                <LabelList dataKey="observed" position="right" formatter={(value) => formatNumber(Number(value), 2)} style={{ fontSize: 11, fill: COLORS.axis }} />
              </Bar>
            )}
            {showPredicted && (
              <Bar isAnimationActive={false} dataKey="predicted" name="Predicted" fill={COLORS.predicted} radius={[0, 3, 3, 0]}>
                <LabelList dataKey="predicted" position="right" formatter={(value) => formatNumber(Number(value), 2)} style={{ fontSize: 11, fill: COLORS.axis }} />
              </Bar>
            )}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-slate-500">
        Green: observed claims over beneficiaries. Blue: the model&apos;s predicted rate. A service with no observed
        claims shows an observed rate of zero.
      </p>
    </figure>
  );
}

function CellTable({ rows, showObserved, showPredicted }: { rows: PotentialRow[]; showObserved: boolean; showPredicted: boolean }) {
  const keyTypes: EvidenceType[] = [
    ...(showObserved ? (["OBSERVED"] as const) : []),
    ...(showPredicted ? (["MODEL_PREDICTED"] as const) : []),
  ];
  return (
    <div className="flex flex-col gap-2">
      <div className="relative overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full min-w-[760px] text-left text-sm">
          <caption className="sr-only">Every service, age and sex cell of the municipality</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">Service</th>
              <th scope="col" className="px-3 py-2 font-medium">Age</th>
              <th scope="col" className="px-3 py-2 font-medium">Sex</th>
              {showObserved && <th scope="col" className="px-3 py-2 font-medium">Beneficiaries</th>}
              {showObserved && <th scope="col" className="px-3 py-2 font-medium">Observed rate / 1,000</th>}
              {showPredicted && <th scope="col" className="px-3 py-2 font-medium">Predicted rate / 1,000</th>}
              {showPredicted && <th scope="col" className="px-3 py-2 font-medium">Expected events</th>}
              <th scope="col" className="px-3 py-2 font-medium">Prediction origin</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sortCells(rows).map((row) => (
              <tr key={`${row.category}-${row.age_bucket}-${row.sexo}`}>
                <td className="px-3 py-2">{serviceLabel(row.category)}</td>
                <td className="whitespace-nowrap px-3 py-2">{row.age_bucket}</td>
                <td className="px-3 py-2">{sexLabel(row.sexo)}</td>
                {showObserved && (
                  <td className="px-3 py-2">
                    <MeasureValue measure={exposureMeasure(row.exposure)} digits={0} compact />
                  </td>
                )}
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
                <td className="whitespace-nowrap px-3 py-2">{predictionOriginLabel(row.prediction_origin)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {keyTypes.length > 0 && <BadgeKey types={keyTypes} />}
    </div>
  );
}

function exportColumns(showObserved: boolean, showPredicted: boolean): ExportColumn<PotentialRow>[] {
  const columns: ExportColumn<PotentialRow>[] = [
    { key: "period_code", header: "Period" },
    { key: "cd_municipio", header: "Municipality code" },
    { key: "nm_municipio", header: "Municipality" },
    { key: "sg_uf", header: "State" },
    { key: "category", header: "Service" },
    { key: "age_bucket", header: "Age" },
    { key: "sexo", header: "Sex" },
  ];
  if (showObserved) {
    columns.push(
      { key: "exposure", header: "Beneficiaries" },
      { key: "claim_count", header: "Observed claims" },
      { key: "observed_rate_per_1000", header: "Observed rate per 1000" },
      { key: "observed_evidence_type", header: "Observed evidence type" },
    );
  }
  if (showPredicted) {
    columns.push(
      { key: "predicted_rate_per_1000", header: "Predicted rate per 1000" },
      { key: "predicted_expected_events", header: "Expected events" },
      { key: "predicted_evidence_type", header: "Predicted evidence type" },
    );
  }
  columns.push(
    { key: "prediction_origin", header: "Prediction origin" },
    { key: "model_version", header: "Model version" },
  );
  return columns;
}

export function MunicipalitiesView() {
  const { filters: selected, focusMunicipality, setFocusMunicipality } = useFilters();
  const { filters, ready, meta } = useResolvedFilters(selected);
  const municipalities = useMunicipalityOptions(filters.period, filters.uf);
  const municipality = resolveMunicipality(municipalities.options, focusMunicipality);
  const cellFilters = rowFilters({ ...filters, municipality });
  const potential = usePotential(cellFilters, ready && municipality !== undefined);

  const showObserved = showsBadge(selected, "observed");
  const showPredicted = showsBadge(selected, "predicted");
  const current = municipalities.options?.find((option) => option.cd_municipio === municipality);

  return (
    <>
      <PageHeader
        title="Municipalities"
        description="Observed and predicted utilization for one municipality, broken down by service, age and sex."
      />
      <FilterBar />

      <Section title="Municipality">
        <QueryState query={municipalities} label="municipalities" dependsOn={meta}>
          {() =>
            municipalities.options && municipalities.options.length > 0 ? (
              <MunicipalityPicker options={municipalities.options} value={municipality} onChange={setFocusMunicipality} />
            ) : (
              <TileEmpty>No municipality matches the selected filters.</TileEmpty>
            )
          }
        </QueryState>
      </Section>

      {municipality !== undefined && (
        <QueryState query={potential} label="municipality cells">
          {(rows) =>
            rows.length === 0 ? (
              <TileEmpty>No data for this selection.</TileEmpty>
            ) : !showObserved && !showPredicted ? (
              <TileEmpty>This view has no values of the type chosen in &quot;Values shown&quot;.</TileEmpty>
            ) : (
              <>
                <Section title={current ? `${current.nm_municipio} (${current.sg_uf})` : "Selected municipality"}>
                  <RatesChart rows={rows} showObserved={showObserved} showPredicted={showPredicted} />
                </Section>
                <Section title="Cells">
                  <div className="flex flex-col gap-3">
                    <ExportButton
                      request={{ table: "potential", filters: cellFilters, columns: exportColumns(showObserved, showPredicted) }}
                    />
                    <CellTable rows={rows} showObserved={showObserved} showPredicted={showPredicted} />
                  </div>
                </Section>
              </>
            )
          }
        </QueryState>
      )}
    </>
  );
}

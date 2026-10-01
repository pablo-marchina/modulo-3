import type { PotentialRow } from "@/lib/api/types";
import type { EvidenceType } from "@/lib/domain";

export type OverviewSummary = {
  /** Distinct beneficiaries covered by the selection. */
  exposure: number;
  /** Sum of the predicted expected events of every cell in the selection. */
  expectedEvents: number | null;
  expectedEventsEvidence: EvidenceType;
  modelVersions: string[];
  modelIds: string[];
  municipalityCount: number;
  cellCount: number;
};

/**
 * Summarizes the cells that match the filters.
 *
 * The modeling table repeats the beneficiary exposure of a municipality, age bucket and sex
 * in each of its service rows, so exposure is taken once per (municipality, age, sex) and not
 * summed across services. Expected events are additive across cells and services.
 */
export function summarizeOverview(rows: PotentialRow[]): OverviewSummary | null {
  if (rows.length === 0) return null;

  const exposureByUnit = new Map<string, number>();
  const municipalities = new Set<string>();
  const modelVersions = new Set<string>();
  const modelIds = new Set<string>();
  let expectedEvents = 0;
  let predictedCells = 0;
  let expectedEventsEvidence: EvidenceType = "MODEL_PREDICTED";

  for (const row of rows) {
    const unit = `${row.period_code}|${row.cd_municipio}|${row.age_bucket}|${row.sexo}`;
    exposureByUnit.set(unit, Math.max(exposureByUnit.get(unit) ?? 0, row.exposure));
    municipalities.add(row.cd_municipio);
    if (row.model_version) modelVersions.add(row.model_version);
    if (row.model_id) modelIds.add(row.model_id);
    if (row.predicted_expected_events !== null) {
      expectedEvents += row.predicted_expected_events;
      predictedCells += 1;
      if (row.predicted_evidence_type) expectedEventsEvidence = row.predicted_evidence_type;
    }
  }

  let exposure = 0;
  for (const value of exposureByUnit.values()) exposure += value;

  return {
    exposure,
    expectedEvents: predictedCells > 0 ? expectedEvents : null,
    expectedEventsEvidence,
    modelVersions: [...modelVersions].sort(),
    modelIds: [...modelIds].sort(),
    municipalityCount: municipalities.size,
    cellCount: rows.length,
  };
}

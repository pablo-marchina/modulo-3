import type { PotentialRow } from "@/lib/api/types";
import { EVIDENCE_TYPES, serviceRank, sortAgeBuckets, type EvidenceType } from "@/lib/domain";

export type OverviewSummary = {
  /** Distinct beneficiaries covered by the selection. */
  exposure: number;
  /** Sum of the predicted expected events of every cell in the selection. */
  expectedEvents: number | null;
  /**
   * Every evidence type behind the expected events total, in the canonical order. A selection can
   * mix model predictions with post-stratified values, and the total must show all of them.
   */
  expectedEventsEvidence: EvidenceType[];
  modelVersions: string[];
  modelIds: string[];
};

/**
 * Summarizes the cells that match the filters.
 *
 * The modeling table repeats the beneficiary exposure of a municipality, age bucket and sex
 * in each of its service rows, so exposure is taken once per (municipality, age, sex) and not
 * summed across services. Expected events are additive across cells and services; the backend
 * checks on ingest that each row's expected events equal its predicted rate times its exposure.
 */
export function summarizeOverview(rows: PotentialRow[]): OverviewSummary | null {
  if (rows.length === 0) return null;

  const exposureByUnit = new Map<string, number>();
  const modelVersions = new Set<string>();
  const modelIds = new Set<string>();
  const evidence = new Set<EvidenceType>();
  let expectedEvents = 0;
  let predictedCells = 0;

  for (const row of rows) {
    const unit = `${row.period_code}|${row.cd_municipio}|${row.age_bucket}|${row.sexo}`;
    exposureByUnit.set(unit, Math.max(exposureByUnit.get(unit) ?? 0, row.exposure));
    if (row.model_version) modelVersions.add(row.model_version);
    if (row.model_id) modelIds.add(row.model_id);
    if (row.predicted_expected_events !== null) {
      expectedEvents += row.predicted_expected_events;
      predictedCells += 1;
      evidence.add(row.predicted_evidence_type ?? "MODEL_PREDICTED");
    }
  }

  let exposure = 0;
  for (const value of exposureByUnit.values()) exposure += value;

  return {
    exposure,
    expectedEvents: predictedCells > 0 ? expectedEvents : null,
    expectedEventsEvidence: EVIDENCE_TYPES.filter((type) => evidence.has(type)),
    modelVersions: [...modelVersions].sort(),
    modelIds: [...modelIds].sort(),
  };
}

export type ServiceEvents = { service: string; events: number };
export type AgeRates = { age: string; observedRate: number | null; predictedRate: number | null };
export type StateEvents = { uf: string; events: number };

export type OverviewDistributions = {
  byService: ServiceEvents[];
  byAge: AgeRates[];
  byState: StateEvents[];
};

/**
 * The three distributions under the summary tiles, from the same cells.
 *
 * Expected events add across cells. Rates do not: an age bucket's rate is its summed claims or
 * expected events over its beneficiaries, with each (municipality, age, sex) counted once, as in
 * the summary. Without a service filter both rates cover every service, in service-event
 * equivalents per 1,000. Services keep their canonical order, age buckets theirs, and states are
 * ordered by expected events.
 */
export function overviewDistributions(rows: PotentialRow[]): OverviewDistributions {
  const serviceEvents = new Map<string, number>();
  const stateEvents = new Map<string, number>();
  const ageClaims = new Map<string, number>();
  const ageEvents = new Map<string, number>();
  const agePredicted = new Map<string, boolean>();
  const ageExposure = new Map<string, Map<string, number>>();

  const addUnit = (byKey: Map<string, Map<string, number>>, key: string, unit: string, exposure: number) => {
    const units = byKey.get(key) ?? new Map<string, number>();
    units.set(unit, Math.max(units.get(unit) ?? 0, exposure));
    byKey.set(key, units);
  };
  const total = (units: Map<string, number> | undefined) => {
    let sum = 0;
    for (const value of units?.values() ?? []) sum += value;
    return sum;
  };

  for (const row of rows) {
    const unit = `${row.period_code}|${row.cd_municipio}|${row.age_bucket}|${row.sexo}`;
    const events = row.predicted_expected_events;
    if (events !== null) {
      serviceEvents.set(row.category, (serviceEvents.get(row.category) ?? 0) + events);
      stateEvents.set(row.sg_uf, (stateEvents.get(row.sg_uf) ?? 0) + events);
      ageEvents.set(row.age_bucket, (ageEvents.get(row.age_bucket) ?? 0) + events);
      agePredicted.set(row.age_bucket, true);
    }
    ageClaims.set(row.age_bucket, (ageClaims.get(row.age_bucket) ?? 0) + row.claim_count);
    addUnit(ageExposure, row.age_bucket, unit, row.exposure);
  }

  const perThousand = (value: number, exposure: number) => (exposure > 0 ? (value / exposure) * 1000 : null);

  return {
    byService: [...serviceEvents.entries()]
      .map(([service, events]) => ({ service, events }))
      .sort((a, b) => serviceRank(a.service) - serviceRank(b.service)),
    byAge: sortAgeBuckets([...ageExposure.keys()]).map((age) => {
      const exposure = total(ageExposure.get(age));
      return {
        age,
        observedRate: perThousand(ageClaims.get(age) ?? 0, exposure),
        predictedRate: agePredicted.get(age) ? perThousand(ageEvents.get(age) ?? 0, exposure) : null,
      };
    }),
    byState: [...stateEvents.entries()]
      .map(([uf, events]) => ({ uf, events }))
      .sort((a, b) => b.events - a.events || a.uf.localeCompare(b.uf)),
  };
}

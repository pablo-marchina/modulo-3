/**
 * Deterministic synthetic data used until the frontend is connected to the backend.
 *
 * Responses follow the dashboard API contract (dashboard/API.md) field by field. The data
 * covers the full domain (seven states, five services, six age buckets, both sexes, two
 * reference months) and keeps the shape of the real modeling table: most cells have zero
 * observed claims, every cell has a predicted rate, and the beneficiary exposure of
 * a municipality, age and sex is repeated in each of its service rows. Municipality codes and
 * names are synthetic. Model cards are the frozen model comparison results, copied from the
 * backend's bundled snapshot.
 */

import { toCsv, type CsvColumn } from "@/lib/csv";
import { AGE_BUCKETS, EVIDENCE_TYPES, PREDICTION_ORIGINS, SERVICES, SEXES, UFS } from "@/lib/domain";
import modelCards from "./fixtures/model-cards.json";
import type {
  ExportColumn,
  ExportFile,
  ExportRequest,
  Filters,
  Meta,
  ModelCard,
  Period,
  PlansResponse,
  PotentialRow,
  RankingParams,
  RankingRow,
  Segment,
} from "./types";

const PERIODS: Period[] = [
  { period_code: "202506", label: "June 2025", reference_month: "2025-06-01", source: "synthetic", is_current: false },
  { period_code: "202507", label: "July 2025", reference_month: "2025-07-01", source: "synthetic", is_current: true },
];
const CURRENT_PERIOD = "202507";
const MODEL_ID = "stratified_rate_benchmark";
const MODEL_VERSION = "202507";
const MUNICIPALITIES_PER_UF = 3;
/** The last municipality of each state stands in for the sealed holdout. */
const SEALED_SLOT = MUNICIPALITIES_PER_UF;
/**
 * A sparse slice left out of the earlier month, as happens when a state reports no beneficiaries
 * of unknown age. It makes the empty state reachable: June 2025, Roraima, age Unknown.
 */
const MISSING_SLICE = { period_code: "202506", sg_uf: "RR", age_bucket: "Unknown" };

type Municipality = { cd_municipio: string; sg_uf: string; nm_municipio: string; sealed: boolean };

const MUNICIPALITIES: Municipality[] = UFS.flatMap((uf, ufIndex) =>
  Array.from({ length: MUNICIPALITIES_PER_UF }, (_, index) => ({
    cd_municipio: `9${String(ufIndex + 1).padStart(2, "0")}${String(index + 1).padStart(3, "0")}`,
    sg_uf: uf,
    nm_municipio: `Synthetic municipality ${uf}-${index + 1}`,
    sealed: index + 1 === SEALED_SLOT,
  })),
);

const SERVICE_BASE_RATE: Record<string, number> = {
  breast_imaging: 9.5,
  biopsy_diagnostic: 1.8,
  radiotherapy: 0.6,
  hormonal_targeted_therapy: 0.9,
  other_procedural: 1.2,
};

const AGE_FACTOR: Record<string, number> = {
  "<40": 0.25,
  "40-49": 1.0,
  "50-59": 1.4,
  "60-69": 1.3,
  "70+": 0.9,
  Unknown: 0.5,
};

/** Small deterministic hash in [0, 1), so the mock is stable across reloads. */
function unit(seed: string): number {
  let hash = 2166136261;
  for (let i = 0; i < seed.length; i += 1) {
    hash ^= seed.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return ((hash >>> 0) % 100000) / 100000;
}

function round(value: number, digits = 6): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

function buildPotential(): PotentialRow[] {
  const rows: PotentialRow[] = [];
  for (const period of PERIODS) {
    for (const municipality of MUNICIPALITIES) {
      for (const age of AGE_BUCKETS) {
        if (
          period.period_code === MISSING_SLICE.period_code &&
          municipality.sg_uf === MISSING_SLICE.sg_uf &&
          age === MISSING_SLICE.age_bucket
        ) {
          continue;
        }
        for (const sex of SEXES) {
          // Exposure belongs to the (municipality, age, sex) cell and is shared by every service.
          const exposure =
            20 + Math.floor(unit(`${period.period_code}|${municipality.cd_municipio}|${age}|${sex}|exposure`) * 2400);
          for (const service of SERVICES) {
            const key = `${municipality.cd_municipio}|${service}|${age}|${sex}`;
            const sexFactor = sex === "Feminino" ? 1 : 0.02;
            const predictedRate = round(
              SERVICE_BASE_RATE[service] * AGE_FACTOR[age] * sexFactor * (0.8 + unit(`${key}|rate`) * 0.4),
            );
            const expected = round((predictedRate / 1000) * exposure);
            // Most cells stay at zero claims, as in the real table.
            const claims =
              unit(`${period.period_code}|${key}|claims`) < 0.9 ? 0 : Math.max(1, Math.round(expected * 3));
            rows.push({
              period_code: period.period_code,
              cd_municipio: municipality.cd_municipio,
              sg_uf: municipality.sg_uf,
              nm_municipio: municipality.nm_municipio,
              category: service,
              age_bucket: age,
              sexo: sex,
              exposure,
              claim_count: claims,
              observed_rate_per_1000: round((claims / exposure) * 1000),
              predicted_rate_per_1000: predictedRate,
              predicted_expected_events: expected,
              observed_evidence_type: "OBSERVED",
              predicted_evidence_type: "MODEL_PREDICTED",
              prediction_origin: municipality.sealed ? "SEALED_HOLDOUT" : "OOF_DEVELOPMENT",
              model_id: MODEL_ID,
              model_version: MODEL_VERSION,
              training_support_n: 20 + Math.floor(unit(`${key}|support`) * 40),
              training_support_exposure: exposure * 3,
              fallback_level: null,
              out_of_support_flag: false,
              dispersion_low: round(predictedRate * 0.8),
              dispersion_high: round(predictedRate * 1.2),
            });
          }
        }
      }
    }
  }
  return rows;
}

const POTENTIAL = buildPotential();

const META: Meta = {
  periods: PERIODS,
  services: [...SERVICES],
  ufs: [...UFS],
  age_buckets: [...AGE_BUCKETS],
  sexes: [...SEXES],
  evidence_types: [...EVIDENCE_TYPES],
  prediction_origins: [...PREDICTION_ORIGINS],
  models: (modelCards as ModelCard[]).map((card) => card.model_id).sort(),
  // Same state and reason as the backend's release gate today.
  gate: {
    open: true,
    reason: "release manifest present and sealed holdout decision is final",
    provisional: true,
  },
};

const LATENCY_MS = 250;

function respond<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(structuredClone(value)), LATENCY_MS));
}

function matches(row: PotentialRow, filters: Filters): boolean {
  return (
    (!filters.period || row.period_code === filters.period) &&
    (!filters.uf || row.sg_uf === filters.uf) &&
    (!filters.municipality || row.cd_municipio === filters.municipality) &&
    (!filters.service || row.category === filters.service) &&
    (!filters.age || row.age_bucket === filters.age) &&
    (!filters.sex || row.sexo === filters.sex)
  );
}

function paretoFlags(rows: RankingRow[]): void {
  const rate = (row: RankingRow) => row.observed_rate_per_1000 ?? 0;
  for (const candidate of rows) {
    candidate.pareto = !rows.some(
      (other) =>
        other !== candidate &&
        rate(other) >= rate(candidate) &&
        other.exposure >= candidate.exposure &&
        (rate(other) > rate(candidate) || other.exposure > candidate.exposure),
    );
  }
}

/** Same aggregation as the backend: exposure once per (municipality, age, sex), ranked by expected events. */
function buildRankings(params: RankingParams): RankingRow[] {
  const period = params.period ?? CURRENT_PERIOD;
  type Group = {
    sg_uf: string;
    municipality: Municipality | null;
    exposureByUnit: Map<string, number>;
    claims: number;
    predictedSum: number;
    predictedExposure: number;
  };
  const groups = new Map<string, Group>();

  for (const row of POTENTIAL) {
    if (row.period_code !== period) continue;
    if (params.service && row.category !== params.service) continue;
    const key = params.level === "city" ? row.cd_municipio : row.sg_uf;
    let group = groups.get(key);
    if (!group) {
      group = {
        sg_uf: row.sg_uf,
        municipality:
          params.level === "city"
            ? (MUNICIPALITIES.find((municipality) => municipality.cd_municipio === row.cd_municipio) ?? null)
            : null,
        exposureByUnit: new Map(),
        claims: 0,
        predictedSum: 0,
        predictedExposure: 0,
      };
      groups.set(key, group);
    }
    const unitKey = `${row.cd_municipio}|${row.age_bucket}|${row.sexo}`;
    group.exposureByUnit.set(unitKey, Math.max(group.exposureByUnit.get(unitKey) ?? 0, row.exposure));
    group.claims += row.claim_count;
    if (row.predicted_rate_per_1000 !== null) {
      group.predictedSum += row.predicted_rate_per_1000 * row.exposure;
      group.predictedExposure += row.exposure;
    }
  }

  const rows: RankingRow[] = [];
  for (const group of groups.values()) {
    let exposure = 0;
    for (const value of group.exposureByUnit.values()) exposure += value;
    if (!exposure) continue;
    rows.push({
      level: params.level,
      sg_uf: group.sg_uf,
      cd_municipio: group.municipality?.cd_municipio ?? null,
      nm_municipio: group.municipality?.nm_municipio ?? null,
      service: params.service ?? null,
      measure: params.service ? "service_expected_events" : "service_event_equivalents",
      exposure,
      observed_rate_per_1000: (group.claims / exposure) * 1000,
      predicted_rate_per_1000: group.predictedExposure ? group.predictedSum / group.predictedExposure : null,
      expected_events: group.predictedSum / 1000,
      rank: 0,
      pareto: false,
    });
  }

  rows.sort((a, b) => b.expected_events - a.expected_events);
  rows.forEach((row, index) => {
    row.rank = index + 1;
  });
  paretoFlags(rows);

  const filtered = params.pareto ? rows.filter((row) => row.pareto) : rows;
  return params.top_n ? filtered.slice(0, params.top_n) : filtered;
}

const CLUSTER_LABELS = ["Low utilization", "Moderate utilization", "High utilization"];

function buildSegments(period: string): Segment[] {
  return MUNICIPALITIES.map((municipality) => {
    const clusterId = Math.floor(unit(`${municipality.cd_municipio}|cluster`) * CLUSTER_LABELS.length);
    const exposure = POTENTIAL.filter(
      (row) =>
        row.period_code === period && row.cd_municipio === municipality.cd_municipio && row.category === SERVICES[0],
    ).reduce((total, row) => total + row.exposure, 0);
    return {
      period_code: period,
      cd_municipio: municipality.cd_municipio,
      sg_uf: municipality.sg_uf,
      cluster_id: clusterId,
      cluster_label: CLUSTER_LABELS[clusterId],
      feature_vector: { cluster_index: clusterId },
      exposure,
    };
  });
}

/**
 * Stands in for the backend export endpoint, which does not exist yet. It reads the same rows the
 * views request and writes only the requested columns, so the file matches the table on screen.
 */
function csvColumns<Row>(columns: ExportColumn<Row>[]): CsvColumn<Row>[] {
  return columns.map((column) => ({
    header: column.header,
    value: (row) => row[column.key] as string | number | boolean | null,
  }));
}

function buildExport(request: ExportRequest): ExportFile {
  if (request.table === "potential") {
    const period = request.filters.period ?? CURRENT_PERIOD;
    const rows = POTENTIAL.filter((row) => matches(row, request.filters));
    return {
      filename: `potential_${period}.csv`,
      mimeType: "text/csv",
      content: toCsv(csvColumns(request.columns), rows),
    };
  }
  const period = request.params.period ?? CURRENT_PERIOD;
  return {
    filename: `rankings_${request.params.level}_${period}.csv`,
    mimeType: "text/csv",
    content: toCsv(csvColumns(request.columns), buildRankings(request.params)),
  };
}

export const mockSource = {
  getMeta: () => respond(META),
  getPotential: (filters: Filters) => respond(POTENTIAL.filter((row) => matches(row, filters))),
  getRankings: (params: RankingParams) => respond(buildRankings(params)),
  exportTable: (request: ExportRequest) => respond(buildExport(request)),
  getPlans: (): Promise<PlansResponse> =>
    respond(META.gate.open ? { available: true, rows: [] } : { available: false, gate: META.gate }),
  getSegments: (period?: string) => respond(buildSegments(period ?? CURRENT_PERIOD)),
  getModels: () => respond(modelCards as ModelCard[]),
};

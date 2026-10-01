/**
 * Deterministic synthetic data used until the frontend is connected to the backend.
 *
 * It covers the full data domain (seven states, five services, six age buckets, both
 * sexes) and keeps the shape of the real modeling table: most cells have zero observed
 * claims, while the model always predicts a positive rate. Municipality codes and names
 * are synthetic. The model metrics come from the frozen model comparison
 * (assets/model_comparison/results/unified_development_model_comparison_202507.json and
 * sealed_holdout_lock_202507.json).
 */

import { AGE_BUCKETS, SERVICES, SEXES, UFS, EVIDENCE_TYPES } from "@/lib/domain";
import type {
  Filters,
  Meta,
  ModelCard,
  PlansResponse,
  PotentialRow,
  RankingParams,
  RankingRow,
  Segment,
} from "./types";

const PERIOD = "202507";
const MODEL_VERSION = "rate_table_202507";
const MUNICIPALITIES_PER_UF = 3;

type Municipality = { cd_municipio: string; sg_uf: string; nm_municipio: string };

const MUNICIPALITIES: Municipality[] = UFS.flatMap((uf, ufIndex) =>
  Array.from({ length: MUNICIPALITIES_PER_UF }, (_, index) => ({
    cd_municipio: `9${String(ufIndex + 1).padStart(2, "0")}${String(index + 1).padStart(3, "0")}`,
    sg_uf: uf,
    nm_municipio: `Synthetic municipality ${uf}-${index + 1}`,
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

function round(value: number, digits = 4): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

function buildPotential(): PotentialRow[] {
  const rows: PotentialRow[] = [];
  for (const municipality of MUNICIPALITIES) {
    for (const service of SERVICES) {
      for (const age of AGE_BUCKETS) {
        for (const sex of SEXES) {
          const key = `${municipality.cd_municipio}|${service}|${age}|${sex}`;
          const sexFactor = sex === "Feminino" ? 1 : 0.02;
          // Beneficiary exposure depends on municipality, age and sex, not on the service.
          const exposure =
            20 + Math.floor(unit(`${municipality.cd_municipio}|${age}|${sex}|exposure`) * 2400);
          const predictedRate =
            SERVICE_BASE_RATE[service] * AGE_FACTOR[age] * sexFactor * (0.8 + unit(`${key}|rate`) * 0.4);
          const expected = (predictedRate / 1000) * exposure;
          // Most cells stay at zero claims, as in the real table.
          const claims = unit(`${key}|claims`) < 0.9 ? 0 : Math.max(1, Math.round(expected * 3));
          rows.push({
            period_code: PERIOD,
            ...municipality,
            category: service,
            age_bucket: age,
            sexo: sex,
            exposure: { value: exposure, evidence_type: "OBSERVED" },
            claim_count: { value: claims, evidence_type: "OBSERVED" },
            observed_rate_per_1000: {
              value: round((claims / exposure) * 1000),
              evidence_type: "OBSERVED_DERIVED",
            },
            predicted_rate_per_1000: { value: round(predictedRate), evidence_type: "MODEL_PREDICTED" },
            predicted_expected_events: { value: round(expected), evidence_type: "MODEL_PREDICTED" },
            prediction_origin: "OPERATIONAL",
            model_version: MODEL_VERSION,
          });
        }
      }
    }
  }
  return rows;
}

const POTENTIAL = buildPotential();

const MODEL_CARDS: ModelCard[] = [
  ["stratified_rate_benchmark", "Stratified rate table", "benchmark", 1.1023, 0.4071, 0.8088],
  ["hgb_poisson", "Histogram gradient boosting (Poisson)", "candidate", 1.107, 0.4373, 0.8319],
  ["poisson_regression", "Poisson regression", "candidate", 1.1385, 0.3694, 0.7725],
  ["decision_tree", "Decision tree", "candidate", 1.2541, 0.557, 0.954],
  ["random_forest", "Random forest", "candidate", 1.3503, 0.3865, 0.8306],
  ["gradient_boosting", "Gradient boosting", "candidate", 1.5407, 0.3355, 0.9901],
].map(([model_id, display_name, role, dev, std, sealed]) => ({
  model_id: model_id as string,
  display_name: display_name as string,
  role: role as ModelCard["role"],
  development_exposure_weighted_mae: dev as number,
  development_mae_std: std as number,
  sealed_exposure_weighted_mae: sealed as number,
  recommended: model_id === "stratified_rate_benchmark",
}));

const META: Meta = {
  periods: [{ period_code: PERIOD, label: "July 2025", reference_month: "2025-07-01", is_current: true }],
  ufs: [...UFS],
  services: [...SERVICES],
  age_buckets: [...AGE_BUCKETS],
  sexes: [...SEXES],
  evidence_types: [...EVIDENCE_TYPES],
  model_version: MODEL_VERSION,
  gates: {
    plans: {
      status: "BLOCK",
      available: false,
      reason:
        "Plan identifiers in the beneficiary census could not be matched to the network data with enough coverage.",
    },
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
  for (const candidate of rows) {
    candidate.pareto = !rows.some((other) => {
      if (other === candidate) return false;
      const rate = (row: RankingRow) => row.predicted_rate_per_1000.value ?? 0;
      const exposure = (row: RankingRow) => row.exposure.value ?? 0;
      return (
        rate(other) >= rate(candidate) &&
        exposure(other) >= exposure(candidate) &&
        (rate(other) > rate(candidate) || exposure(other) > exposure(candidate))
      );
    });
  }
}

function buildRankings(params: RankingParams): RankingRow[] {
  const period = params.period ?? PERIOD;
  const groups = new Map<string, { sg_uf: string; municipality?: Municipality; exposure: number; expected: number }>();
  for (const row of POTENTIAL) {
    if (row.period_code !== period) continue;
    if (params.service && row.category !== params.service) continue;
    const key = params.level === "city" ? row.cd_municipio : row.sg_uf;
    const group = groups.get(key) ?? {
      sg_uf: row.sg_uf,
      municipality:
        params.level === "city"
          ? { cd_municipio: row.cd_municipio, sg_uf: row.sg_uf, nm_municipio: row.nm_municipio }
          : undefined,
      exposure: 0,
      expected: 0,
    };
    // Exposure is counted once per municipality, age and sex, not once per service.
    if (params.service || row.category === SERVICES[0]) group.exposure += row.exposure.value ?? 0;
    group.expected += row.predicted_expected_events.value ?? 0;
    groups.set(key, group);
  }

  const rows: RankingRow[] = [...groups.values()].map((group) => ({
    rank: 0,
    level: params.level,
    sg_uf: group.sg_uf,
    cd_municipio: group.municipality?.cd_municipio ?? null,
    nm_municipio: group.municipality?.nm_municipio ?? null,
    service: params.service ?? null,
    exposure: { value: group.exposure, evidence_type: "OBSERVED" },
    predicted_rate_per_1000: {
      value: group.exposure ? round((group.expected / group.exposure) * 1000) : null,
      evidence_type: "MODEL_PREDICTED",
    },
    predicted_expected_events: { value: round(group.expected, 2), evidence_type: "MODEL_PREDICTED" },
    pareto: false,
  }));

  rows.sort((a, b) => (b.predicted_expected_events.value ?? 0) - (a.predicted_expected_events.value ?? 0));
  rows.forEach((row, index) => {
    row.rank = index + 1;
  });
  paretoFlags(rows);

  const filtered = params.pareto ? rows.filter((row) => row.pareto) : rows;
  return params.top_n ? filtered.slice(0, params.top_n) : filtered;
}

const CLUSTER_LABELS = ["Low utilization", "Moderate utilization", "High utilization"];

function buildSegments(): Segment[] {
  return MUNICIPALITIES.map((municipality) => {
    const clusterId = Math.floor(unit(`${municipality.cd_municipio}|cluster`) * CLUSTER_LABELS.length);
    const exposure = POTENTIAL.filter(
      (row) => row.cd_municipio === municipality.cd_municipio && row.category === SERVICES[0],
    ).reduce((total, row) => total + (row.exposure.value ?? 0), 0);
    return {
      period_code: PERIOD,
      cd_municipio: municipality.cd_municipio,
      sg_uf: municipality.sg_uf,
      cluster_id: clusterId,
      cluster_label: CLUSTER_LABELS[clusterId],
      exposure: { value: exposure, evidence_type: "OBSERVED" },
    };
  });
}

const SEGMENTS = buildSegments();

export const mockSource = {
  getMeta: () => respond(META),
  getPotential: (filters: Filters) => respond(POTENTIAL.filter((row) => matches(row, filters))),
  getRankings: (params: RankingParams) => respond(buildRankings(params)),
  getPlans: (): Promise<PlansResponse> => respond({ available: false, gate: META.gates.plans }),
  getSegments: () => respond(SEGMENTS),
  getModels: () => respond(MODEL_CARDS),
};

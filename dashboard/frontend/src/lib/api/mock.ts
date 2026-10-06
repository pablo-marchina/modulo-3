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
 *
 * A month uploaded through `uploadDataset` is kept in memory until the page is reloaded.
 */

import { parseCsv, toCsv, type CsvColumn } from "@/lib/csv";
import {
  AGE_BUCKETS,
  EVIDENCE_TYPES,
  PREDICTION_ORIGINS,
  SERVICES,
  SEXES,
  UFS,
  type PredictionOrigin,
} from "@/lib/domain";
import modelCards from "./fixtures/model-cards.json";
import type {
  ExportColumn,
  ExportFile,
  ExportRequest,
  Filters,
  LayerGate,
  Meta,
  ModelCard,
  Period,
  PlanCityRow,
  PlanFilters,
  PlansParams,
  PlansResponse,
  PotentialRow,
  RankingParams,
  RankingRow,
  Segment,
  UploadOutcome,
  UploadRequest,
} from "./types";

const PERIODS: Period[] = [
  { period_code: "202506", label: "June 2025", reference_month: "2025-06-01", source: "synthetic", is_current: false },
  { period_code: "202507", label: "July 2025", reference_month: "2025-07-01", source: "synthetic", is_current: true },
];
const MODEL_ID = "stratified_rate_benchmark";
/** The pre-registered fit month: every month is scored by the model fitted on it. */
const MODEL_VERSION = "202507";
/** The out-of-time test window; an uploaded month inside it is scored OUT_OF_TIME. */
const TEST_MONTHS = ["202508", "202509", "202510", "202511", "202512"];
/** As in the backend, the plan mix (beneficiary census by operator and plan) is loaded for July only. */
const PLAN_MIX_PERIOD = "202507";
const MUNICIPALITIES_PER_UF = 3;
/** The last municipality of each state stands in for the sealed holdout. */
const SEALED_SLOT = MUNICIPALITIES_PER_UF;
/** A small municipality, so that thin census support (and the WARN gate) can be reached. */
const SMALL_MUNICIPALITY = "906003";
/**
 * A sparse slice left out of the earlier month, as happens when a state reports no beneficiaries
 * of unknown age. It makes the empty state reachable: June 2025, Roraima, age Unknown.
 */
const MISSING_SLICE = { period_code: "202506", sg_uf: "RR", age_bucket: "Unknown" };

/** Census members a stratum needs before its plan shares count as supported, as in the backend. */
const MIN_CENSUS_SUPPORT = 30;
/** Share of the served exposure in thin strata above which the plans gate warns, as in the backend. */
const PLANS_THIN_EXPOSURE_SHARE_MAX = 0.05;

const RELEASE_REASON = "release manifest present and sealed holdout decision is final";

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

function originFor(period: Period, municipality: Municipality, uploaded: boolean): PredictionOrigin {
  if (uploaded) return TEST_MONTHS.includes(period.period_code) ? "OUT_OF_TIME" : "OPERATIONAL";
  return municipality.sealed ? "SEALED_HOLDOUT" : "OOF_DEVELOPMENT";
}

function buildPeriodRows(period: Period, uploaded = false): PotentialRow[] {
  const rows: PotentialRow[] = [];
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
        const draw = unit(`${period.period_code}|${municipality.cd_municipio}|${age}|${sex}|exposure`);
        const exposure =
          municipality.cd_municipio === SMALL_MUNICIPALITY ? 3 + Math.floor(draw * 45) : 20 + Math.floor(draw * 2400);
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
            prediction_origin: originFor(period, municipality, uploaded),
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
  return rows;
}

const POTENTIAL: PotentialRow[] = PERIODS.flatMap((period) => buildPeriodRows(period));

function currentPeriodCode(): string {
  return (PERIODS.find((period) => period.is_current) ?? PERIODS[PERIODS.length - 1]).period_code;
}

/* ---------- Plan mix: the beneficiary census by operator and plan ---------- */

type MixRow = {
  period_code: string;
  cd_municipio: string;
  sexo: string;
  age_bucket: string;
  cd_operadora: string;
  cd_plano: string;
  modalidade: string;
  share: number;
};

const OPERATORS = ["300001", "300002", "300003", "300004", "300005", "300006"];
const MODALITIES = ["Medicina de grupo", "Cooperativa médica", "Seguradora especializada em saúde"];

/**
 * Every (municipality, sex, age bucket) stratum of the plan-mix month is split across one to four
 * plans. Shares sum to one inside a stratum, as the census shares do.
 */
function buildPlanMix(): MixRow[] {
  const mix: MixRow[] = [];
  const strata = new Map<string, PotentialRow>();
  for (const row of POTENTIAL) {
    if (row.period_code !== PLAN_MIX_PERIOD) continue;
    strata.set(`${row.cd_municipio}|${row.sexo}|${row.age_bucket}`, row);
  }
  for (const row of strata.values()) {
    const key = `${row.cd_municipio}|${row.sexo}|${row.age_bucket}`;
    const count = 1 + Math.floor(unit(`${key}|plans`) * 4);
    const weights = Array.from({ length: count }, (_, index) => 0.2 + unit(`${key}|weight|${index}`));
    const sum = weights.reduce((total, weight) => total + weight, 0);
    weights.forEach((weight, index) => {
      const operatorIndex = Math.floor(unit(`${row.cd_municipio}|operator|${index}`) * OPERATORS.length);
      mix.push({
        period_code: row.period_code,
        cd_municipio: row.cd_municipio,
        sexo: row.sexo,
        age_bucket: row.age_bucket,
        cd_operadora: OPERATORS[operatorIndex],
        cd_plano: `${OPERATORS[operatorIndex]}${String(index + 1).padStart(3, "0")}`,
        modalidade: MODALITIES[operatorIndex % MODALITIES.length],
        share: weight / sum,
      });
    });
  }
  return mix;
}

const PLAN_MIX = buildPlanMix();

/**
 * Census members behind each stratum of the plan-mix month. The census exposure equals the modeled
 * exposure, so a stratum's members are its exposure.
 */
const STRATUM_SUPPORT = new Map<string, number>(
  POTENTIAL.filter((row) => row.period_code === PLAN_MIX_PERIOD).map((row) => [
    `${row.cd_municipio}|${row.sexo}|${row.age_bucket}`,
    row.exposure,
  ]),
);

class MockApiError extends Error {}

function planFilters(period: string): PlanFilters {
  const rows = PLAN_MIX.filter((row) => row.period_code === period);
  return {
    operators: [...new Set(rows.map((row) => row.cd_operadora))].sort(),
    plans: [...new Set(rows.map((row) => row.cd_plano))].sort(),
  };
}

function plansGate(strata: Map<string, { exposure: number; support: number }>, mixLoaded: boolean, period: string): LayerGate {
  if (!mixLoaded) return { status: "BLOCK", available: false, reason: `no plan mix is loaded for period ${period}` };
  if (strata.size === 0) {
    return { status: "BLOCK", available: false, reason: "the requested slice matches no census stratum" };
  }
  let served = 0;
  let thinExposure = 0;
  let thin = 0;
  for (const stratum of strata.values()) {
    served += stratum.exposure;
    if (stratum.support < MIN_CENSUS_SUPPORT) {
      thin += 1;
      thinExposure += stratum.exposure;
    }
  }
  if (thin === 0) {
    return {
      status: "PASS",
      available: true,
      reason: `all ${strata.size} served strata carry at least ${MIN_CENSUS_SUPPORT} census members`,
    };
  }
  const share = served ? thinExposure / served : 0;
  const prefix = `${thin} of ${strata.size} served strata rest on fewer than ${MIN_CENSUS_SUPPORT} census members`;
  if (share <= PLANS_THIN_EXPOSURE_SHARE_MAX) {
    return {
      status: "PASS",
      available: true,
      reason: `${prefix} but carry only ${(share * 100).toFixed(1)}% of the served exposure (at most ${PLANS_THIN_EXPOSURE_SHARE_MAX * 100}%)`,
    };
  }
  return {
    status: "WARN",
    available: true,
    reason: `${prefix}, covering ${(share * 100).toFixed(1)}% of the served exposure (more than ${PLANS_THIN_EXPOSURE_SHARE_MAX * 100}%)`,
  };
}

/** Same rules as the backend: one row per (cell, plan), exposure once per stratum and plan. */
function buildPlans(params: PlansParams): PlansResponse {
  const period = params.period ?? currentPeriodCode();
  const mixLoaded = PLAN_MIX.some((row) => row.period_code === period);
  const known = planFilters(period);
  for (const [name, values, domain] of [
    ["cd_operadora", params.cd_operadora, known.operators],
    ["cd_plano", params.cd_plano, known.plans],
  ] as const) {
    const unknown = (values ?? []).filter((value) => !domain.includes(value));
    if (unknown.length > 0) throw new MockApiError(`unknown ${name} for this period: ${unknown.join(", ")}`);
  }

  const cells = POTENTIAL.filter(
    (row) =>
      row.period_code === period &&
      (!params.uf || row.sg_uf === params.uf) &&
      (!params.municipality?.length || params.municipality.includes(row.cd_municipio)) &&
      (!params.service?.length || params.service.includes(row.category)) &&
      (!params.age || row.age_bucket === params.age) &&
      (!params.sex || row.sexo === params.sex),
  );

  const support = mixLoaded ? STRATUM_SUPPORT : new Map<string, number>();

  const mixByStratum = new Map<string, MixRow[]>();
  for (const row of PLAN_MIX) {
    if (row.period_code !== period) continue;
    if (params.cd_operadora?.length && !params.cd_operadora.includes(row.cd_operadora)) continue;
    if (params.cd_plano?.length && !params.cd_plano.includes(row.cd_plano)) continue;
    const stratum = `${row.cd_municipio}|${row.sexo}|${row.age_bucket}`;
    mixByStratum.set(stratum, [...(mixByStratum.get(stratum) ?? []), row]);
  }

  const rows: PlanCityRow[] = [];
  const served = new Map<string, { exposure: number; support: number }>();
  const exposureByStratumPlan = new Map<string, number>();
  let events = 0;
  for (const cell of cells) {
    const stratum = `${cell.cd_municipio}|${cell.sexo}|${cell.age_bucket}`;
    for (const plan of mixByStratum.get(stratum) ?? []) {
      const supportN = support.get(stratum) ?? 0;
      served.set(stratum, { exposure: cell.exposure, support: supportN });
      exposureByStratumPlan.set(`${stratum}|${plan.cd_operadora}|${plan.cd_plano}`, cell.exposure * plan.share);
      const planEvents = (cell.predicted_expected_events ?? 0) * plan.share;
      events += planEvents;
      rows.push({
        period_code: period,
        cd_municipio: cell.cd_municipio,
        sg_uf: cell.sg_uf,
        nm_municipio: cell.nm_municipio,
        cd_operadora: plan.cd_operadora,
        cd_plano: plan.cd_plano,
        modalidade: plan.modalidade,
        category: cell.category,
        sexo: cell.sexo,
        age_bucket: cell.age_bucket,
        exposure: round(cell.exposure * plan.share),
        predicted_expected_events: round(planEvents),
        predicted_evidence_type: "POST_STRATIFIED",
        model_version: cell.model_version,
        support_n: supportN,
        support_level: supportN >= MIN_CENSUS_SUPPORT ? "ADEQUATE" : "THIN",
      });
    }
  }

  const modelled = new Set(cells.map((cell) => `${cell.cd_municipio}|${cell.sexo}|${cell.age_bucket}`));
  const uncovered = [...modelled].filter((stratum) => !support.has(stratum));
  const coverage = {
    rule: "DROP",
    modelled_strata: modelled.size,
    uncovered_strata: uncovered.length,
    dropped_rows: cells.filter((cell) => uncovered.includes(`${cell.cd_municipio}|${cell.sexo}|${cell.age_bucket}`)).length,
  };

  const gate = plansGate(served, mixLoaded, period);
  const base = {
    gate,
    counted_services: params.service?.length ? [...params.service] : [...SERVICES],
    operator_scope: params.cd_operadora?.length ? ("SELECTED" as const) : ("AGGREGATE" as const),
    plan_scope: params.cd_plano?.length ? ("SELECTED" as const) : ("AGGREGATE" as const),
    coverage,
    limit: params.limit,
    offset: params.offset,
  };
  if (gate.status === "BLOCK") {
    return { ...base, available: false, totals: { exposure: 0, predicted_expected_events: 0 }, total: 0, rows: [] };
  }

  rows.sort(
    (a, b) =>
      a.cd_municipio.localeCompare(b.cd_municipio) ||
      a.category.localeCompare(b.category) ||
      a.age_bucket.localeCompare(b.age_bucket) ||
      a.sexo.localeCompare(b.sexo) ||
      a.cd_operadora.localeCompare(b.cd_operadora) ||
      a.cd_plano.localeCompare(b.cd_plano),
  );
  const exposure = [...exposureByStratumPlan.values()].reduce((total, value) => total + value, 0);
  return {
    ...base,
    available: true,
    totals: { exposure: round(exposure), predicted_expected_events: round(events) },
    total: rows.length,
    rows: rows.slice(params.offset, params.offset + params.limit),
  };
}

/* ---------- Metadata ---------- */

function buildMeta(): Meta {
  const current = currentPeriodCode();
  const whole = buildPlans({ period: current, limit: 1, offset: 0 });
  return {
    periods: [...PERIODS].sort((a, b) => a.period_code.localeCompare(b.period_code)),
    services: [...SERVICES],
    ufs: [...UFS],
    age_buckets: [...AGE_BUCKETS],
    sexes: [...SEXES],
    evidence_types: [...EVIDENCE_TYPES],
    prediction_origins: [...PREDICTION_ORIGINS],
    models: (modelCards as ModelCard[]).map((card) => card.model_id).sort(),
    // Same state and reason as the backend's release gate today.
    gate: { open: true, reason: RELEASE_REASON, provisional: true },
    gates: { plans: whole.gate },
  };
}

const LATENCY_MS = 250;

function respond<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(structuredClone(value)), LATENCY_MS));
}

function respondWith<T>(build: () => T): Promise<T> {
  return new Promise((resolve, reject) =>
    setTimeout(() => {
      try {
        resolve(structuredClone(build()));
      } catch (error) {
        reject(error);
      }
    }, LATENCY_MS),
  );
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

/* ---------- Rankings ---------- */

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
  const period = params.period ?? currentPeriodCode();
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

/* ---------- Segments ---------- */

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
  }).sort((a, b) => a.cluster_id - b.cluster_id || a.cd_municipio.localeCompare(b.cd_municipio));
}

/* ---------- Export ---------- */

function csvColumns<Row>(columns: ExportColumn<Row>[]): CsvColumn<Row>[] {
  return columns.map((column) => ({
    header: column.header,
    value: (row) => row[column.key] as string | number | boolean | null,
  }));
}

/**
 * Stands in for the backend export endpoint, which does not exist yet. It reads the same rows the
 * views request and writes only the requested columns, so the file matches the table on screen.
 */
function buildExport(request: ExportRequest): ExportFile {
  if (request.table === "potential") {
    const period = request.filters.period ?? currentPeriodCode();
    const rows = POTENTIAL.filter((row) => matches(row, request.filters));
    return {
      filename: `potential_${period}.csv`,
      mimeType: "text/csv",
      content: toCsv(csvColumns(request.columns), rows),
    };
  }
  const period = request.params.period ?? currentPeriodCode();
  return {
    filename: `rankings_${request.params.level}_${period}.csv`,
    mimeType: "text/csv",
    content: toCsv(csvColumns(request.columns), buildRankings(request.params)),
  };
}

/* ---------- Upload ---------- */

const REQUIRED_COLUMNS = [
  "CD_MUNICIPIO_BENEFICIARIO",
  "SG_UF_BENEFICIARIO",
  "category",
  "age_bucket",
  "SEXO",
  "QT_BENEFICIARIO_ATIVO",
  "claim_count",
  "rate_per_1000",
  "reference_month",
];

const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

function rowNumbers(rows: number[]): string {
  const shown = rows.slice(0, 5).map((index) => index + 2);
  return `rows ${shown.join(", ")}${rows.length > 5 ? ", ..." : ""}`;
}

/**
 * Validates a month CSV with a subset of the backend's rules and, when it passes, registers the month
 * with synthetic rows. The real endpoint applies every rule; the view shows its messages verbatim.
 */
async function upload(request: UploadRequest): Promise<UploadOutcome> {
  const { header, rows } = parseCsv(await request.file.text());

  const missing = REQUIRED_COLUMNS.filter((column) => !header.includes(column));
  if (missing.length > 0) return { ok: false, status: 422, errors: [`missing required column(s): ${missing.join(", ")}`] };
  if (rows.length === 0) {
    return { ok: false, status: 422, errors: ["the file has no data rows; reference_month must name one month"] };
  }

  const column = (name: string) => header.indexOf(name);
  const errors: string[] = [];
  const months = new Set(rows.map((row) => (row[column("reference_month")] ?? "").replace(/\D/g, "")));
  const invalidMonth = [...months].find((month) => month.length !== 6 || Number(month.slice(4)) < 1 || Number(month.slice(4)) > 12);
  if (invalidMonth !== undefined) errors.push(`reference_month is invalid: ${invalidMonth || "empty"} is not a YYYYMM month`);
  if (months.size !== 1) errors.push(`the file must hold a single reference_month, found ${months.size}: ${[...months].slice(0, 6).join(", ")}`);

  const checks: [string, readonly string[], string][] = [
    ["SG_UF_BENEFICIARIO", UFS, "state"],
    ["category", SERVICES, "service"],
    ["age_bucket", AGE_BUCKETS, "age bucket"],
    ["SEXO", SEXES, "sex"],
  ];
  for (const [name, allowed, label] of checks) {
    const bad = rows.map((row, index) => [row[column(name)], index] as const).filter(([value]) => !allowed.includes(value ?? ""));
    if (bad.length > 0) {
      errors.push(`unknown ${label} in ${name} at ${rowNumbers(bad.map(([, index]) => index))}: ${[...new Set(bad.map(([value]) => value))].slice(0, 6).join(", ")}`);
    }
  }
  const negative = rows.map((row, index) => [Number(row[column("QT_BENEFICIARIO_ATIVO")]), index] as const).filter(([value]) => !(value >= 0));
  if (negative.length > 0) {
    errors.push(`QT_BENEFICIARIO_ATIVO is negative or not a number at ${rowNumbers(negative.map(([, index]) => index))}`);
  }
  if (errors.length > 0) return { ok: false, status: 422, errors };

  const periodCode = [...months][0];
  if (PERIODS.some((period) => period.period_code === periodCode)) {
    return { ok: false, status: 409, errors: [`period ${periodCode} already exists`] };
  }

  const reference = `${periodCode.slice(0, 4)}-${periodCode.slice(4)}-01`;
  const latest = PERIODS.reduce((max, period) => (period.reference_month > max ? period.reference_month : max), "");
  const isCurrent = reference >= latest;
  if (isCurrent) PERIODS.forEach((period) => (period.is_current = false));
  const period: Period = {
    period_code: periodCode,
    label: request.label?.trim() || `${MONTH_NAMES[Number(periodCode.slice(4)) - 1]} ${periodCode.slice(0, 4)}`,
    reference_month: reference,
    source: "synthetic",
    is_current: isCurrent,
  };
  PERIODS.push(period);
  const added = buildPeriodRows(period, true);
  POTENTIAL.push(...added);
  return { ok: true, period_code: periodCode, rows_ingested: added.length };
}

export const mockSource = {
  getMeta: () => respondWith(buildMeta),
  getPotential: (filters: Filters) => respondWith(() => POTENTIAL.filter((row) => matches(row, filters))),
  getRankings: (params: RankingParams) => respondWith(() => buildRankings(params)),
  exportTable: (request: ExportRequest) => respondWith(() => buildExport(request)),
  getPlans: (params: PlansParams) => respondWith(() => buildPlans(params)),
  getPlanFilters: (period?: string) => respondWith(() => planFilters(period ?? currentPeriodCode())),
  getSegments: (period?: string) => respondWith(() => buildSegments(period ?? currentPeriodCode())),
  getModels: () => respond(modelCards as ModelCard[]),
  uploadDataset: async (request: UploadRequest) => {
    const outcome = await upload(request);
    return respond(outcome);
  },
};

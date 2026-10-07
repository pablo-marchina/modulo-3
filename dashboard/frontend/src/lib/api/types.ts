/**
 * Response shapes of the dashboard API, mirroring the backend schemas field by field
 * (dashboard/API.md). Views do not read these numbers directly: they go through the
 * helpers in `measures.ts`, which pair each value with its evidence type.
 */

import type { EvidenceType, PredictionOrigin } from "@/lib/domain";

/** A number shown on screen together with how it was obtained. */
export type Measure = {
  value: number | null;
  evidence_type: EvidenceType;
};

export type Period = {
  period_code: string;
  label: string;
  reference_month: string;
  source: string;
  is_current: boolean;
};

/** Whether the gated data layer (plans by city) can be served, and why not when it can't. */
export type Gate = {
  open: boolean;
  reason: string;
  provisional: boolean;
};

export type GateStatus = "PASS" | "WARN" | "BLOCK";

/** A data layer's tri-state gate: whether it can be shown, and why. `WARN` still serves rows. */
export type LayerGate = {
  status: GateStatus;
  available: boolean;
  reason: string;
};

/** `GET /health`. `uploads` is false when the server has `POST /datasets` turned off, as on the public site. */
export type Health = {
  status: string;
  environment?: string;
  mode?: string;
  uploads?: boolean;
};

export type Meta = {
  periods: Period[];
  services: string[];
  ufs: string[];
  age_buckets: string[];
  sexes: string[];
  evidence_types: EvidenceType[];
  prediction_origins: PredictionOrigin[];
  models: string[];
  /** The release gate, kept by the backend for compatibility. */
  gate: Gate;
  /** Per-layer gates for the current period, over its whole slice. */
  gates: { plans: LayerGate };
};

export type Filters = {
  period?: string;
  uf?: string;
  municipality?: string;
  service?: string;
  age?: string;
  sex?: string;
  /** Selects which values a view shows. It never removes rows, since each row holds several evidence types. */
  evidence_type?: EvidenceType;
};

/** One cell of the modeling grain: municipality × service × age bucket × sex. */
export type PotentialRow = {
  period_code: string;
  cd_municipio: string;
  sg_uf: string;
  nm_municipio: string | null;
  category: string;
  age_bucket: string;
  sexo: string;
  exposure: number;
  claim_count: number;
  observed_rate_per_1000: number | null;
  predicted_rate_per_1000: number | null;
  predicted_expected_events: number | null;
  observed_evidence_type: EvidenceType;
  predicted_evidence_type: EvidenceType | null;
  prediction_origin: PredictionOrigin | null;
  model_id: string | null;
  model_version: string | null;
  training_support_n: number | null;
  training_support_exposure: number | null;
  fallback_level: string | null;
  out_of_support_flag: boolean | null;
  dispersion_low: number | null;
  dispersion_high: number | null;
};

export type RankingLevel = "city" | "state";

/** `service_event_equivalents` when the figure spans services, `service_expected_events` for one service. */
export type RankingMeasure = "service_event_equivalents" | "service_expected_events";

export type RankingParams = {
  period?: string;
  level: RankingLevel;
  service?: string;
  top_n?: number;
  pareto?: boolean;
};

export type RankingRow = {
  level: RankingLevel;
  sg_uf: string | null;
  cd_municipio: string | null;
  nm_municipio: string | null;
  service: string | null;
  measure: RankingMeasure;
  exposure: number;
  observed_rate_per_1000: number | null;
  predicted_rate_per_1000: number | null;
  expected_events: number;
  rank: number;
  pareto: boolean;
};

/** A column of an exported table: the response field it reads and the header it is written under. */
export type ExportColumn<Row> = {
  key: keyof Row & string;
  header: string;
};

/**
 * A table export. It names the endpoint whose rows are exported, the same filters the view used
 * to request them, and the columns shown on screen, so the file matches the table.
 */
export type ExportRequest =
  | { table: "potential"; filters: Filters; columns: ExportColumn<PotentialRow>[] }
  | { table: "rankings"; params: RankingParams; columns: ExportColumn<RankingRow>[] };

export type ExportFile = {
  filename: string;
  mimeType: string;
  content: string;
};

/**
 * One plan's share of a municipality profile, post-stratified from the beneficiary census. Exposure
 * and expected events are the profile's values times the plan's share, so both are estimates.
 * Plan behavior is not modeled: every plan carries the profile's rate.
 */
export type PlanCityRow = {
  period_code: string;
  cd_municipio: string;
  sg_uf: string;
  nm_municipio: string | null;
  cd_operadora: string;
  cd_plano: string;
  modalidade: string | null;
  category: string;
  sexo: string;
  age_bucket: string;
  exposure: number;
  predicted_expected_events: number;
  predicted_evidence_type: EvidenceType;
  model_version: string | null;
  support_n: number;
  support_level: "ADEQUATE" | "THIN";
};

export type PlansParams = {
  period?: string;
  uf?: string;
  municipality?: string[];
  /** The treatment basket. Empty or absent means every service. */
  service?: string[];
  age?: string;
  sex?: string;
  cd_operadora?: string[];
  cd_plano?: string[];
  limit: number;
  offset: number;
};

export type PlansCoverage = {
  rule: string;
  modelled_strata: number;
  uncovered_strata: number;
  dropped_rows: number;
};

/** `/plans` always answers 200; `available` and `gate` say whether the slice may be shown. */
export type PlansResponse = {
  available: boolean;
  gate: LayerGate;
  counted_services: string[];
  operator_scope: "AGGREGATE" | "SELECTED";
  plan_scope: "AGGREGATE" | "SELECTED";
  coverage: PlansCoverage;
  /** Exposure counted once per municipality, age and sex; expected events summed over the basket. */
  totals: { exposure: number; predicted_expected_events: number };
  total: number;
  limit: number;
  offset: number;
  rows: PlanCityRow[];
};

export type PlanFilters = {
  operators: string[];
  plans: string[];
};

export type UploadRequest = {
  file: File;
  label?: string;
  /** Sent as `X-API-Key`. Typed by the person uploading and never stored by the app. */
  apiKey?: string;
};

/** The outcome of `POST /datasets`: the new period, or the backend's own error messages. */
export type UploadOutcome =
  | { ok: true; period_code: string; rows_ingested: number }
  | { ok: false; status: number; errors: string[] };

export type Segment = {
  period_code: string;
  cd_municipio: string;
  sg_uf: string;
  cluster_id: number;
  cluster_label: string;
  feature_vector: Record<string, number>;
  exposure: number;
};

export type ModelCard = {
  model_id: string;
  display_name: string;
  family: string;
  role: string;
  params: Record<string, unknown>;
  selection_metric: string;
  cv_train_mae: number | null;
  cv_test_mae: number | null;
  cv_mae_std: number | null;
  train_validation_gap: number | null;
  delta_vs_benchmark: number | null;
  selected: boolean;
  recommended: boolean;
  sealed_exposure_weighted_mae: number | null;
  sealed_event_count_mae: number | null;
  sealed_poisson_deviance: number | null;
  sealed_mae: number | null;
  sealed_rmse: number | null;
  sealed_r2: number | null;
  config_version: string;
};

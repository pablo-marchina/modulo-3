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

export type Meta = {
  periods: Period[];
  services: string[];
  ufs: string[];
  age_buckets: string[];
  sexes: string[];
  evidence_types: EvidenceType[];
  prediction_origins: PredictionOrigin[];
  models: string[];
  gate: Gate;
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

/** Plans by city. The backend marks this endpoint and its gate as provisional. */
export type PlanCityRow = {
  period_code: string;
  cd_municipio: string;
  sg_uf: string;
  nm_municipio: string | null;
  tier: string;
  score: number;
  rank: number;
  recommended_service: string | null;
  rationale: string | null;
  model_id: string | null;
};

/** The backend answers 409 with the gate when the layer is closed; the data source turns that into `available: false`. */
export type PlansResponse = { available: true; rows: PlanCityRow[] } | { available: false; gate: Gate };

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

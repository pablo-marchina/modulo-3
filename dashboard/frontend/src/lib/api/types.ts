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
  is_current: boolean;
};

export type GateStatus = "PASS" | "WARN" | "BLOCK";

/** Whether a data layer can be shown, and why not when it can't. */
export type LayerGate = {
  status: GateStatus;
  available: boolean;
  reason: string;
};

export type Meta = {
  periods: Period[];
  ufs: string[];
  services: string[];
  age_buckets: string[];
  sexes: string[];
  evidence_types: EvidenceType[];
  model_version: string;
  gates: {
    plans: LayerGate;
  };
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
  nm_municipio: string;
  category: string;
  age_bucket: string;
  sexo: string;
  exposure: Measure;
  claim_count: Measure;
  observed_rate_per_1000: Measure;
  predicted_rate_per_1000: Measure;
  predicted_expected_events: Measure;
  prediction_origin: PredictionOrigin;
  model_version: string;
};

export type RankingLevel = "city" | "state";

export type RankingParams = {
  period?: string;
  level: RankingLevel;
  service?: string;
  top_n?: number;
  pareto?: boolean;
};

export type RankingRow = {
  rank: number;
  level: RankingLevel;
  sg_uf: string;
  cd_municipio: string | null;
  nm_municipio: string | null;
  service: string | null;
  exposure: Measure;
  predicted_rate_per_1000: Measure;
  predicted_expected_events: Measure;
  pareto: boolean;
};

/** Potential of one municipality distributed across operators and plans. */
export type PlanCityRow = {
  period_code: string;
  cd_municipio: string;
  sg_uf: string;
  cd_operadora: string;
  cd_plano: string;
  category: string;
  sexo: string;
  age_bucket: string;
  exposure: Measure;
  predicted_expected_events: Measure;
};

export type PlansResponse =
  | { available: true; gate: LayerGate; rows: PlanCityRow[] }
  | { available: false; gate: LayerGate };

export type Segment = {
  period_code: string;
  cd_municipio: string;
  sg_uf: string;
  cluster_id: number;
  cluster_label: string;
  exposure: Measure;
};

export type ModelCard = {
  model_id: string;
  display_name: string;
  role: "benchmark" | "candidate";
  development_exposure_weighted_mae: number;
  development_mae_std: number;
  sealed_exposure_weighted_mae: number;
  recommended: boolean;
};

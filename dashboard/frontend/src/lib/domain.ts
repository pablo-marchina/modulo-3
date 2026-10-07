/**
 * Fixed vocabulary of the dashboard: the data domain of the modeling table and the
 * evidence types every displayed value carries. Filters, badges and the mock data
 * source all read from here, so the domain is defined once.
 */

export const UFS = ["AC", "AM", "AP", "PA", "RO", "RR", "TO"] as const;
export type Uf = (typeof UFS)[number];

export const UF_NAMES: Record<Uf, string> = {
  AC: "Acre",
  AM: "Amazonas",
  AP: "Amapá",
  PA: "Pará",
  RO: "Rondônia",
  RR: "Roraima",
  TO: "Tocantins",
};

export const SERVICES = [
  "breast_imaging",
  "biopsy_diagnostic",
  "radiotherapy",
  "hormonal_targeted_therapy",
  "other_procedural",
] as const;
export type Service = (typeof SERVICES)[number];

export const SERVICE_LABELS: Record<Service, string> = {
  breast_imaging: "Breast imaging",
  biopsy_diagnostic: "Biopsy and diagnostics",
  radiotherapy: "Radiotherapy",
  hormonal_targeted_therapy: "Hormonal and targeted therapy",
  other_procedural: "Other procedures",
};

/** Canonical order. Never sort age buckets alphabetically ("<40" would land after "60-69"). */
export const AGE_BUCKETS = ["<40", "40-49", "50-59", "60-69", "70+", "Unknown"] as const;
export type AgeBucket = (typeof AGE_BUCKETS)[number];

export const SEXES = ["Feminino", "Masculino"] as const;
export type Sex = (typeof SEXES)[number];

export const SEX_LABELS: Record<Sex, string> = {
  Feminino: "Female",
  Masculino: "Male",
};

/** How a value was obtained. Each displayed number carries one of these. */
export const EVIDENCE_TYPES = [
  "OBSERVED",
  "OBSERVED_DERIVED",
  "MODEL_PREDICTED",
  "POST_STRATIFIED",
  "SCENARIO_ALLOCATED",
] as const;
export type EvidenceType = (typeof EVIDENCE_TYPES)[number];

/** The four badges shown to the user. Observed counts and values derived from them share one badge. */
export const BADGES = ["observed", "predicted", "post_stratified", "scenario"] as const;
export type Badge = (typeof BADGES)[number];

export const BADGE_OF: Record<EvidenceType, Badge> = {
  OBSERVED: "observed",
  OBSERVED_DERIVED: "observed",
  MODEL_PREDICTED: "predicted",
  POST_STRATIFIED: "post_stratified",
  SCENARIO_ALLOCATED: "scenario",
};

export const BADGE_LABELS: Record<Badge, string> = {
  observed: "Observed",
  predicted: "Predicted",
  post_stratified: "Post-stratified",
  scenario: "Scenario",
};

export const BADGE_DESCRIPTIONS: Record<Badge, string> = {
  observed: "Counted in the ANS claims and beneficiary data, or computed directly from those counts.",
  predicted: "Estimated by the final model for this municipality, service, age and sex.",
  post_stratified: "Model estimate distributed across operators and plans by their share of beneficiaries.",
  scenario: "Allocation under stated assumptions. Not an observation or a model estimate.",
};

export const PREDICTION_ORIGINS = [
  "OOF_DEVELOPMENT",
  "SEALED_HOLDOUT",
  "OUT_OF_TIME",
  "OPERATIONAL",
] as const;
export type PredictionOrigin = (typeof PREDICTION_ORIGINS)[number];

export const PREDICTION_ORIGIN_LABELS: Record<PredictionOrigin, string> = {
  OOF_DEVELOPMENT: "Development, out of fold",
  SEALED_HOLDOUT: "Sealed holdout",
  OUT_OF_TIME: "Out of time",
  OPERATIONAL: "Operational",
};

/** Label for any figure that adds events across services: they are not distinct people. */
export const CROSS_SERVICE_UNIT = "service-event equivalents";

export function serviceLabel(service: string): string {
  return SERVICE_LABELS[service as Service] ?? service;
}

export function sexLabel(sex: string): string {
  return SEX_LABELS[sex as Sex] ?? sex;
}

export function predictionOriginLabel(origin: string | null): string {
  if (origin === null) return "Not recorded";
  return PREDICTION_ORIGIN_LABELS[origin as PredictionOrigin] ?? origin;
}

export function serviceRank(service: string): number {
  const index = SERVICES.indexOf(service as Service);
  return index === -1 ? SERVICES.length : index;
}

export function ageRank(bucket: string): number {
  const index = AGE_BUCKETS.indexOf(bucket as AgeBucket);
  return index === -1 ? AGE_BUCKETS.length : index;
}

export function sortAgeBuckets(buckets: readonly string[]): string[] {
  return [...buckets].sort((a, b) => ageRank(a) - ageRank(b));
}

/** The server writes reasons in lower case; shown on their own, they start a sentence. */
export function sentence(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/**
 * The census-support thresholds of the plans gate, as the backend grades it
 * (`dashboard/backend/app/domain.py`): a stratum with fewer members than this is thin, and the
 * gate passes while thin strata hold at most this share of the served beneficiaries.
 */
export const MIN_CENSUS_SUPPORT = 30;
export const THIN_SHARE_MAX_PCT = 5;

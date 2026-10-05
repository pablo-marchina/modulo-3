import type { Measure, PotentialRow, RankingRow } from "./types";

/**
 * Pair each API value with its evidence type, so every number on screen can carry a badge.
 * Beneficiary exposure and claim counts are counted in the ANS data; rates computed from them
 * are observed-derived; model outputs take the evidence type the backend sends with the row.
 */

export function exposureMeasure(value: number | null): Measure {
  return { value, evidence_type: "OBSERVED" };
}

export function observedRateMeasure(row: PotentialRow): Measure {
  return { value: row.observed_rate_per_1000, evidence_type: "OBSERVED_DERIVED" };
}

export function predictedRateMeasure(row: PotentialRow): Measure {
  return { value: row.predicted_rate_per_1000, evidence_type: row.predicted_evidence_type ?? "MODEL_PREDICTED" };
}

export function expectedEventsMeasure(row: PotentialRow): Measure {
  return { value: row.predicted_expected_events, evidence_type: row.predicted_evidence_type ?? "MODEL_PREDICTED" };
}

export function rankingExpectedEventsMeasure(row: RankingRow): Measure {
  return { value: row.expected_events, evidence_type: "MODEL_PREDICTED" };
}

import type { PotentialRow } from "@/lib/api/types";
import { ageRank, serviceRank } from "@/lib/domain";

export type ServiceRates = {
  service: string;
  /** Claims over exposure, per 1,000 beneficiaries. */
  observedRate: number | null;
  /** Expected events over exposure, per 1,000 beneficiaries. */
  predictedRate: number | null;
};

/**
 * Observed and predicted rates per service for the cells of one municipality.
 *
 * Within one service every (age bucket, sex) cell appears once, so summing exposure inside a
 * service counts each beneficiary once. The rates are ratios of sums, which weights each cell by
 * its exposure instead of averaging the cell rates.
 */
export function serviceRates(rows: PotentialRow[]): ServiceRates[] {
  const totals = new Map<string, { exposure: number; claims: number; expected: number; predicted: boolean }>();
  for (const row of rows) {
    const total = totals.get(row.category) ?? { exposure: 0, claims: 0, expected: 0, predicted: false };
    total.exposure += row.exposure;
    total.claims += row.claim_count;
    if (row.predicted_expected_events !== null) {
      total.expected += row.predicted_expected_events;
      total.predicted = true;
    }
    totals.set(row.category, total);
  }
  return [...totals.entries()]
    .sort(([a], [b]) => serviceRank(a) - serviceRank(b))
    .map(([service, total]) => ({
      service,
      observedRate: total.exposure > 0 ? (total.claims / total.exposure) * 1000 : null,
      predictedRate: total.exposure > 0 && total.predicted ? (total.expected / total.exposure) * 1000 : null,
    }));
}

/** Cells in reading order: service, then age bucket, then sex. */
export function sortCells(rows: PotentialRow[]): PotentialRow[] {
  return [...rows].sort(
    (a, b) =>
      serviceRank(a.category) - serviceRank(b.category) ||
      ageRank(a.age_bucket) - ageRank(b.age_bucket) ||
      a.sexo.localeCompare(b.sexo),
  );
}

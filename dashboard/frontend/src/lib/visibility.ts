import type { Filters } from "@/lib/api/types";
import { BADGE_OF, type Badge } from "@/lib/domain";

/** Whether the "Values shown" filter lets values with this badge appear. */
export function showsBadge(filters: Filters, badge: Badge): boolean {
  return filters.evidence_type === undefined || BADGE_OF[filters.evidence_type] === badge;
}

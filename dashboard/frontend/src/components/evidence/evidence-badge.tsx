import type { Measure } from "@/lib/api/types";
import {
  BADGE_DESCRIPTIONS,
  BADGE_LABELS,
  BADGE_OF,
  type Badge,
  type EvidenceType,
} from "@/lib/domain";

const BADGE_STYLES: Record<Badge, string> = {
  observed: "border-accent-200 bg-accent-50 text-accent-800",
  predicted: "border-brand-200 bg-brand-50 text-brand-800",
  post_stratified: "border-violet-200 bg-violet-50 text-violet-800",
  scenario: "border-fuchsia-200 bg-fuchsia-50 text-fuchsia-800",
};

const BADGE_MARKS: Record<Badge, string> = {
  observed: "O",
  predicted: "P",
  post_stratified: "PS",
  scenario: "S",
};

/** Shows how a value was obtained. Attach one to every number on screen. */
export function EvidenceBadge({ type, compact = false }: { type: EvidenceType; compact?: boolean }) {
  const badge = BADGE_OF[type];
  return (
    <span
      title={`${BADGE_LABELS[badge]}: ${BADGE_DESCRIPTIONS[badge]}`}
      className={`inline-flex shrink-0 items-center rounded border px-1.5 py-px text-[0.65rem] font-semibold uppercase tracking-wide ${BADGE_STYLES[badge]}`}
    >
      {compact ? (
        <>
          <span aria-hidden="true">{BADGE_MARKS[badge]}</span>
          <span className="sr-only">{BADGE_LABELS[badge]}</span>
        </>
      ) : (
        BADGE_LABELS[badge]
      )}
    </span>
  );
}

/**
 * A number with exactly `digits` decimals, so the values of one column line up and read alike
 * (35.20 next to 8.29, not 35.2 next to 8.29).
 */
export function formatNumber(value: number | null, digits = 2): string {
  if (value === null) return "n/a";
  return new Intl.NumberFormat("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
}

/** A chart axis tick: thousands separators, and decimals only where the tick has them. */
export function formatTick(value: number): string {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(value);
}

/** A number together with its evidence badge. */
export function MeasureValue({
  measure,
  digits = 2,
  unit,
  compact = false,
}: {
  measure: Measure;
  digits?: number;
  unit?: string;
  compact?: boolean;
}) {
  return (
    <span className="inline-flex items-center gap-1.5 tabular-nums">
      <span>
        {formatNumber(measure.value, digits)}
        {unit && measure.value !== null ? <span className="text-slate-500"> {unit}</span> : null}
      </span>
      <EvidenceBadge type={measure.evidence_type} compact={compact} />
    </span>
  );
}

/**
 * A visible key for the compact badges a table uses. The compact marks are single letters, and
 * their `title` only shows on hover, so a table that uses them shows this key next to it for touch
 * and keyboard users.
 */
export function BadgeKey({ types }: { types: EvidenceType[] }) {
  const badges = [...new Set(types.map((type) => BADGE_OF[type]))];
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
      <span className="font-medium">Key:</span>
      {badges.map((badge) => (
        <span key={badge} className="inline-flex items-center gap-1">
          <span
            aria-hidden="true"
            className={`inline-flex items-center rounded border px-1.5 py-px text-[0.65rem] font-semibold uppercase tracking-wide ${BADGE_STYLES[badge]}`}
          >
            {BADGE_MARKS[badge]}
          </span>
          {BADGE_LABELS[badge]}
        </span>
      ))}
    </p>
  );
}

const LEGEND_TYPES: EvidenceType[] =["OBSERVED", "MODEL_PREDICTED", "POST_STRATIFIED", "SCENARIO_ALLOCATED"];

/** Explains the four badges. */
export function EvidenceLegend() {
  return (
    <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      {LEGEND_TYPES.map((type) => {
        const badge = BADGE_OF[type];
        return (
          <div key={badge} className="flex flex-col gap-1">
            <dt>
              <EvidenceBadge type={type} />
            </dt>
            <dd className="text-sm text-slate-600">{BADGE_DESCRIPTIONS[badge]}</dd>
          </div>
        );
      })}
    </dl>
  );
}

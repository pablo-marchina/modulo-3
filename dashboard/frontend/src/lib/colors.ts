/**
 * Colors used outside Tailwind classes: chart fills and strokes, and the logo. They mirror the
 * theme tokens in `src/app/globals.css` (and the static `src/app/icon.svg`), so a color changes in
 * those places and here together. Each data color has one meaning, the same as its badge.
 */
const BRAND_BLUE = "#0056a4";
const BRAND_GREEN = "#3e7a3a";

export const COLORS = {
  /** The Pathways blue, token `brand-700`. */
  brandBlue: BRAND_BLUE,
  /** The Pathways green, token `accent-700`. */
  brandGreen: BRAND_GREEN,
  /** Observed values: claims counted in the ANS data. */
  observed: BRAND_GREEN,
  /** The model's predicted values. */
  predicted: BRAND_BLUE,
  /** Model estimates distributed across operators and plans. Tailwind `violet-700`. */
  postStratified: "#6d28d9",
  /** Allocations under stated assumptions. Tailwind `fuchsia-700`. */
  scenario: "#a21caf",
  /** A neutral series with no evidence meaning, such as the sealed holdout. Tailwind `slate-400`. */
  neutral: "#94a3b8",
  /** Page titles and the logo's origin point. Token `brand-900`. */
  navy: "#0b2540",
  /** Chart grid lines. Tailwind `slate-200`. */
  grid: "#e2e8f0",
  /** Chart axis labels. Tailwind `slate-600`. */
  axis: "#475569",
} as const;

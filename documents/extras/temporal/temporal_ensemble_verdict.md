# Temporal extension -- is the benchmark+AutoETS gain real?

When the 50/50 average of the benchmark and local AutoETS was scored on the multi-year (2023-2024)
panel it showed a pooled WMAE gain of about **+8.9%** --- the only temporal candidate to beat the
official model in any run. This records the robustness check before trusting it.

Evidence: `assets/temporal/temporal_robustness_multiyear.md` and
`assets/temporal/temporal_robustness_2025.md` (`pixi run temporal-robustness[-multi]`).

## The gain does not survive scrutiny
| cut | multi-year (202411/202412) | 2025 (202509-202511) |
|---|---:|---:|
| Pooled relative WMAE | +8.51% | -0.82% |
| **Unweighted (per-series mean)** | **-3.74%** | +1.47% |
| Cluster bootstrap CI (95%) | **+0.82% .. +18.09%** | **-4.77% .. +2.31%** |
| Gain concentration (top 5% of series) | **0.98** | 0.99 |
| Drop top 5% heaviest series | +3.71% | -0.16% |
| By window | **Nov +43.08%, Dec -25.20%** | -7.66% / +3.03% / -0.19% |

## Verdict: not a real gain
- **Concentrated, not broad.** 98% of the weighted improvement comes from the top 5% of series, and
  the gain vanishes on a per-series (unweighted) basis (-3.74%). It is a few heavy series moving, not
  a better model.
- **One window, wrong sign on the month that matters.** The whole gain is **November (+43%)**, while
  **December loses -25%** --- and December is exactly where the reproducible structure lives
  (breast_imaging index 0.75 / 0.78 / 0.689 across 2023-2025).
- **Statistically weak.** The bootstrap CI lower bound is +0.82% (two windows, 360 series); on 2025
  the CI spans zero (-4.77% .. +2.31%) and the point estimate is negative.
- **Not the December effect.** The ensemble does not capture the December low (it loses there), so it
  is not the mechanism we would want anyway.

## Conclusion
No temporal candidate --- local AutoETS, AutoARIMA, naive, the 50/50 average, the global seasonal
factor or the Poisson GLM --- has a **robust** gain over the stratified-rate benchmark. The official
model stands, consistent with outcome B of the frozen v3 protocol.

The only reproducible temporal structure remains the **December low concentrated in
`breast_imaging`** (2023 and 2024; the 2025 value is contaminated). Pursuing it requires a
**December-specific, service-targeted overlay** under a **new pre-registration** with a **clean final
after 202512 (2026)** --- December 2025 is **BURNED** (its slice was read by the seasonality scan and
the E0 diagnostics), not a general ensemble.

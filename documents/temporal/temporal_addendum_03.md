# Temporal extension -- Pre-registration Addendum 03

Committed and tagged `addendum-03-frozen` **before any run on the clean final**. Machine-readable:
`config/temporal_addendum_03.json`. It supersedes Addendum 02 (which stays on record); protocol v3
stays frozen. It pre-registers a candidate that **fixes the ETS gap the diagnostics identified**.

## The finding (why the ETS lost, and the fix)
- The ETS loses mainly because, without seasonality, a **level estimator tracks the recent (autumn)
  level and confuses the pooled December drop with a level drop**: on the seen validation a plain
  level-ETS / trailing mean gets **November +47% but December -70%**.
- **Deseasonalizing with a pooled month factor fixes it.** Compute a month factor per service =
  **mean over prior years of `rate(service, month) / rate(service, that year)`** (ratio to the year
  mean; removes the year-level shift), **divide the training series by it**, fit a **level-only ETS**
  (alpha in `[0.05, 0.6]`) on the deseasonalized series, then **multiply the forecast by the target
  month's factor**.
- Result on the **weakly contaminated validation** (2024-11/12, 2 windows): pooled **+49.3%**,
  unweighted **+27.7%**, concentration **0.906**, CI **[+33.8%, +59.2%]**, **both windows positive**
  (Nov +36%, Dec +63%). The 0.5 blend with the benchmark gives pooled +28.9%, unweighted +17.7%,
  concentration **0.884**.

## Why a new addendum
The candidate was found on the **seen** validation; testing a candidate chosen on seen data would be
data-driven selection. It is pre-registered here and decided on a **clean final after 202512 (2026)**.
The December factor for 2026 must use **2023 and 2024 only** (December 2025 is BURNED, audit A.1).

## Finalists (<= 3)
1. **V6 -- seasonally-adjusted level-ETS** (primary).
2. **V6b -- 0.5 blend of the benchmark and V6** (lower concentration).
3. **H1 -- restricted level-ETS** (kept).

Also on record: V5 (corrected seasonal overlay), V2 (gated/ramped blend), V-H2, V4.
**Baselines:** benchmark, trailing mean k=3,6,12, naive, seasonal naive.

## Metrics and rules
Primary pooled WMAE; always report unweighted per-series mean, per-window, per-service, per-horizon,
gain concentration (pooled and unweighted), win rate (weighted and unweighted), failures, fallbacks,
cost. Inference: cluster bootstrap by series; two-way when `m >= 6`.
Gate before the final: `> 2%` in `>= 2/3` of the weakly contaminated windows. Adoption on the clean
final: CI lower bound `>= 1%`, win rate `>= 0.50` both, gain concentration `<= 0.73` (recalibrated),
improvement in `>= 2 of 3` windows, same sign on the clean final. If the gate fails, **outcome B
stands**.

## Caveats (do not overclaim)
- The improvement is measured on **2 windows** of weakly contaminated validation, and the candidate
  was selected after seeing them.
- Concentration is 0.906 (V6) / 0.884 (V6b), still above the uniform floor (~0.46) although the
  unweighted +27.7% shows the gain is broad.
- The seasonal factor has only one prior year (2023) for the 2024 target; the clean final (2026) will
  have 2023-2024 for December.

## Status
Final: **PENDING** (2026). No candidate has been run under this addendum.

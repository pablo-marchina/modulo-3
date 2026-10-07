# Temporal extension -- Pre-registration Addendum 02

Committed and tagged `addendum-02-frozen` **before any candidate run** on validation or final data.
Machine-readable: `config/temporal_addendum_02.json`. It supersedes Addendum 01 (which stays on
record); protocol v3 stays frozen and unchanged, and its outcome B stands. This addendum
**recalibrates the gain-concentration criterion** and pre-registers the improved finalists found in
the development-only exploration.

## Why an Addendum 02
The exploration (Part B, development-tuned; validation observed) found:
- **The pooled WMAE is weight-concentrated by construction.** The top 5% of series (18 of 360) carry
  **46.1% of the exposure weight**, so a *uniform* improvement already has a gain concentration of
  ~0.46. The old `C <= 0.5` was therefore **near-infeasible**; every real candidate sits at 0.92-0.99.
- **A corrected seasonal factor helps broadly.** A **ratio-to-the-year-mean** month factor (removing
  the year-level contamination of the old `seasonal_index`) has concentration **0.924** and an
  **unweighted +14.4%** on the seen validation; blended with the benchmark it gives
  **pooled +13.3% / unweighted +14.6%**.
- **Gating/ramping the level-ETS to reliable series** turns the losing AutoETS (-9.2%) into a positive
  pooled and unweighted signal (pooled ~+6.8%, unweighted ~+1.2%).

## B.1 Partitions
- **Discovery**: 2023-01 .. 2024-12 + 2025-01 .. 2025-08 (32 months). Every choice is made here.
- **Weakly contaminated secondary**: 2025-09 .. 2025-11 (seen; secondary only).
- **Clean final**: months **after 202512 (2026)**, currently **PENDING** (2026 TISS not yet published).
  Never substitute a seen month; lock before use. December 2025 is BURNED.

## B.2 Primary hypothesis
**H1.** A restricted local ETS (level-only, `alpha in [0.05, 0.6]`, chosen on discovery only) has a
lower aggregate WMAE than the stratified-rate benchmark on the clean final.

## B.3 Finalists (3 pre-registered)
1. **H1** restricted level-ETS.
2. **V2** reliability-gated/ramped blend: benchmark blended with a restricted level-ETS, weighted by
   series reliability (training exposure); sharp gate or smooth ramp both allowed.
3. **V5** corrected seasonal overlay: benchmark x a month factor = mean over prior years of
   `rate(service, month) / rate(service, that year)`, from discovery years only, applied per service.

**Secondary variants (not finalists):** V-H2 aggregated temporal shape; V3 aggregated level-ETS; V4
median/zero. **Baselines:** benchmark, trailing mean k=3,6,12, naive, 50/50 average.

## B.4 Metrics and rules
- Primary pooled WMAE; always report unweighted per-series mean, per-window, per-service, per-horizon,
  gain concentration (pooled **and** unweighted), win rate (weighted and unweighted), failures,
  fallbacks, cost. Sanitization and ties as v3.
- Inference: cluster bootstrap by series; two-way when `m >= 6`.
- **Recalibrated concentration:** report the uniform floor (top-5% weight share, measured 0.461) and
  require `concentration <= floor + 0.5*(1 - floor)` (~0.73), on the pooled and the unweighted
  improvement.
- **Gate before the final:** `> 2%` aggregate improvement in `>= 2/3` of the weakly contaminated
  windows; if none passes, **stop** (outcome B stands).
- **Adoption on the clean final:** CI lower bound `>= X = 1%`, win rate `>= 0.50` both, the
  recalibrated concentration bound, improvement in `>= 2 of 3` windows, and the **same sign on the
  clean final**.

## Status
Final: **PENDING** (2026). No candidate has been run under this addendum.

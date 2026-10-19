# Temporal extension -- Pre-registration Addendum 01

Committed and tagged `addendum-01-frozen` **before any candidate run** on validation or final data.
Machine-readable: `config/temporal_addendum_01.json`. This addendum governs **new** candidates only;
the v3 protocol (`config/temporal_protocol_v3.json`) stays frozen and unchanged, and its outcome B
stands.

## B.1 Hypothesis and partitions
- **Discovery / development**: the 2023-2024 panel (2023-01 .. 2024-12) **plus** 2025-01 .. 2025-08
  = 32 months. Every choice (model, alpha, lambda, overlay index, thresholds) is made here only.
- **Weakly contaminated secondary check**: 2025-09 .. 2025-11. Already seen for the old candidates;
  used only as a secondary signal, never to tune.
- **Clean final**: months **after 202512 (2026)**. As of writing, the **2026 TISS archives are not
  yet published** (2026 census 01-03 exist; the 2026 TISS returns 404), so the final is **PENDING**.
  Rule: build the first available 2026 month(s) once published, then **lock** them (sha256, separate
  path, a single evaluation script, an access log) before any final run. **Never substitute a seen
  month.** December 2025 is **BURNED** (audit A.1).

## B.2 Primary hypothesis (single)
**H1.** A **restricted local ETS** --- level-only (no trend, no seasonality), smoothing
`alpha` bounded in `[0.05, 0.6]`, the configuration chosen on discovery only --- has a lower
aggregate WMAE than the stratified-rate benchmark on the clean final.
*Rationale:* the earlier AutoETS loss is consistent with a variance problem (8-11 noisy points, AICc
over a large model space); constraining the model space should reduce variance. A hypothesis, not a
promise.

## B.3 Candidates
**Finalists (at most 3 pre-registered):**
1. **H1** restricted level-ETS.
2. **V2** shrinkage blend: `forecast = benchmark * (1 + lambda * (ETS/benchmark - 1))`, `lambda in
   [0,1]` learned on discovery only.
3. **V5** December overlay on **breast_imaging only**, multiplicative index computed from **2023 and
   2024 only** (never 2025).

**Secondary variants (not finalists):** V3 ETS at the aggregated level (state x service) distributed
to strata by benchmark shares; V4 median (quantile 0.5) plus a zero-forecast baseline for sparse
series.

**Baselines always reported:** benchmark, trailing mean `k = 3, 6, 12`, naive, 50/50 average.

## B.4 Metrics and rules
- **Primary:** pooled WMAE with exposure weights known at the origin. Always report the unweighted
  per-series mean, per-window, per-service, per-horizon, top-5% gain concentration, win rate
  (weighted and unweighted), failures, fallbacks and cost. Sanitization and tie handling as v3.
- **Inference:** cluster bootstrap by series, and a two-way (series x window) bootstrap when the
  number of windows `m >= 6`; always show per-window variability. With few windows the series-only CI
  understates uncertainty.
- **Gate before the final:** a finalist must improve aggregate WMAE by `> g = 2%` in `>= 2/3` of the
  weakly contaminated validation windows; if none passes, **stop** (outcome B stands).
- **Adoption on the clean final:** CI lower bound of the relative improvement `>= X = 1%` (fixing the
  weak `X = 0.0` of v3), win rate `>= 0.50` both weighted and unweighted, gain concentration
  `<= 0.50`, improvement reproduced in `>= 2 of 3` validation windows, and the **same sign on the
  clean final**.

## Status
Final: **PENDING** (2026 not published). No candidate has been run under this addendum yet.

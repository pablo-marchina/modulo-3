# Temporal extension -- E0 freeze (protocol v3)

Resolves the `[FILL IN]` parameters and the `§17` open questions of
`mission-comparison-autoetl-arima.md` (plan v3). The machine-readable values live in
`config/temporal_protocol_v3.json`; the harness refuses validation/final until `protocol.is_frozen()`
is true (plan §13, golden rule).

## §17 open questions

| # | Question | Resolution |
|---|---|---|
| 1 | Benchmark: strata/exposure/covariates/pooling | Stratum = `state x service x age_bucket x sex` (the official benchmark's stratum). The benchmark is the **exposure-weighted pooled rate of the training window** (`sum(exposure*rate)/sum(exposure)`), refit at each origin. It is the honest temporal baseline; the official July-only fit is not used because the study is rolling-origin. |
| 2 | WMAE weights provenance | **Series exposure at the forecast origin** (`QT_BENEFICIARIO_ATIVO` for the origin month). Known at the origin, so no leakage; the realized target value is never used as weight. |
| 3 | Target | `rate_per_1000` (per 1,000 active beneficiaries). |
| 4 | Frequency / horizon / length | Monthly (`reference_month`), `H=1`, step `1`. 12 months available; series grain has 355/360 with all 12 months. |
| 5 | Natural hierarchy | The series carry a natural state cluster. Primary bootstrap resamples **series**; a state-cluster bootstrap is the sensitivity (`bootstrap_cluster`). |
| 6 | New / disappearing series | Universe = series active at the origin; cold-start series are covered by the benchmark and reported. Cross-window comparisons also use a **common subset** of series present in every evaluated window. |
| 7 | Compute budget | `T = 600 s` per window (fit + inference), reported against the measured cost. |

## §15 parameters

| Parameter | Value | Justification |
|---|---|---|
| `H` | 1 | 12 months; monthly step `>= H` keeps targets disjoint. |
| Step | 1 | Maximum number of non-overlapping windows. |
| `N_dev` / `N_val` | 7 / 3 | Dev targets 202502-202508, validation 202509-202511, final 202512. |
| `M_min` | 6 | Windows needed before a two-way (series x window) bootstrap is used. |
| `min_observations` | 4 | E1 showed the 1-month-training window is degenerate; 4 gives a local model room to fit. |
| `min_seasonal_cycles` | 2 | Not reachable with 12 months, so seasonal models are **ineligible** and excluded. |
| `sanity_cap_k` | 5.0 | A forecast above 5x the series' historical maximum is invalid; E1 showed uncapped AutoARIMA exploding. |
| `tie_epsilon` | 1e-9 | Ties in the win rate count as 0.5. |
| `g` (gate E1->E2) | 0.02 | At least one temporal candidate must improve aggregate relative WMAE by >2% in >=2/3 of validation windows. |
| `F` | 3 | At most three pre-registered finalists. |
| `X` (adoption CI lower bound) | 0.0 | The CI lower bound of the relative improvement must clear 0 (strictly non-negative). |
| `Y` (min win rate) | 0.50 | Both weighted and unweighted. |
| `K` / `N` | 2 / 3 | Advantage reproduces in >=2 of 3 validation windows. |
| `Z` (max failures + ineligible) | 0.10 | With the fallback active. |
| `C` (max gain concentration) | 0.50 | Top 5% of series carry <=50% of the improvement. |
| `delta` (max horizon degradation) | 0.10 | No relevant horizon worse than the benchmark by >10%. |
| `T` (compute budget) | 600 s | Per window. |
| `R` / `S` / `rho` / `m` | 1 / 3 / 0.10 / 2 | Refit every cycle; shadow >=3 cycles; rollback if worse by >10% for 2 cycles. |
| Replicates / CI level | 2000 / 0.95 | Cluster bootstrap. |
| Seed | 42 | Matching the repo's frozen dispersion seed. |

## Notes
- The protocol freezes **before** any validation or final run. E1 (development) results computed
  before this freeze used provisional defaults and are superseded by the E1 rerun under this file.
- Seasonal naive and Croston/TSB are excluded: seasonal is ineligible (12 months < 2 cycles) and
  intermittency at the series grain is ~1% (E0), below the inclusion point.

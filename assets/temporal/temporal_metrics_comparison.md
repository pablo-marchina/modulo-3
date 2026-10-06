# Temporal extension -- current model metrics and comparison

One place for the official model's metrics and how every model we tested compares. Absolute WMAE is
**not comparable across partitions** (different target months); compare **within** a partition via the
relative improvement. Primary metric everywhere = **WMAE** (`exposure_weighted_mae`), exposure weights
known at the origin. "unweighted" = per-series mean absolute error (equal weight per series).

## 1. The current official model -- stratified-rate benchmark
Definition: for each stratum `state x service x age_bucket x sex`, the exposure-weighted pooled rate
`sum(exposure*rate)/sum(exposure)`; one scoring path (`src/final_model/scoring.py`). It borrows
strength across municipalities; it does not use the month.

**Frozen evidence** (`assets/final_model/prediction_base_202507.json`, July 2025):
| metric | development (OOF fold mean) | sealed holdout |
|---|---:|---:|
| WMAE (`exposure_weighted_mae`) | 1.1023 | 0.8088 |
| event_count_mae | -- | 0.2371 |
| Poisson deviance | -- | 10.059 |
| mae / rmse | -- | 4.472 / 26.765 |
| r2 | -- | 0.107 |

**In the rolling temporal windows** (the benchmark re-fitted per origin, WMAE pooled over windows):
- 2025 validation (202509-202511, 3 windows): **0.2907**
- multi-year validation (202411-202412, 2 windows): **0.3621**
- multi-year development (21 windows): **0.3282**

## 2. v3 study, 2025 (local series models)
| model | dev (4 win) rel. | val (3 win) rel. | val win rate (w.) |
|---|---:|---:|---:|
| **stratified_rate** | 0.00% | 0.00% | 0.500 |
| AutoETS | **+3.12%** | **-6.23%** | 0.490 |
| AutoARIMA | -70.09% | -8.69% | 0.524 |
| naive | -15.90% | -14.34% | 0.450 |
| average(bench+ETS) | +1.85% | -1.61% | 0.513 |

## 3. Multi-year 2023-2024 (global count/seasonal + local, validation 202411-202412)
| model | pooled rel. | unweighted rel. | Poisson dev |
|---|---:|---:|---:|
| **benchmark** | 0.00% | 0.00% | 3.204 |
| poisson_glm | -39.40% | -- | 8.343 |
| seasonal_factor | -27.44% | -- | 5.948 |
| seasonal_naive | -47.82% | -- | 19.550 |
| AutoETS (local) | -9.17% | -- | -- |
| **average(bench+AutoETS)** | **+8.51%** | **-3.74%** | -- |
|  | conc 0.98, CI +0.82..+18.09; Nov +43.1% / Dec -25.2% | | |

## 4. Exploratory development (2023-2024, 21 windows) -- level estimators
| model | pooled rel. | unweighted |
|---|---:|---:|
| benchmark | 0.00% | 0.00% |
| level-ETS alpha 0.05 / 0.5 / 0.9 | -25.0% / **+14.9%** / -0.3% | +.. / +9.2% / .. |
| trailing mean k=3 / k=6 / k=12 | +15.7% / +15.0% / +6.0% | -- |

## 5. Combination search (validation observed) -- best rows
| candidate | pooled | unweighted | concentration | CI |
|---|---:|---:|---:|---|
| gated_ses0.5_w0.4_q0.75 | +7.23% | +1.33% | 0.99 | +0.07..+15.34 |
| ramp_tm3_w0.7 | +6.71% | +0.95% | 0.96 | +1.37..+13.54 |
| blend_ses0.5_w0.5 (global) | +4.99% | -4.30% | 0.94 | -2.86..+12.94 |

## 6. Hybrids (validation observed) -- best rows
| candidate | pooled | unweighted | concentration | CI |
|---|---:|---:|---:|---|
| **seasonal_ets (V6)** | **+49.3%** | **+27.7%** | 0.906 | +33.8..+59.2 |
| blend_seasonal_ets_w0.5 (V6b) | +28.9% | +17.7% | **0.884** | +23.4..+32.9 |
| **blend_corr_w0.5** | **+13.28%** | **+14.62%** | **0.93** | -1.26..+23.86 |
| corrected_seasonal alone | +0.44% | +14.38% | 0.92 | -21.68..+20.93 |
| gated_vh2_q0.75 | +5.39% | +0.99% | 0.99 | +0.79..+11.30 |
| vh2_aggregate alone | -8.47% | -18.00% | 0.94 | -24.73..+7.01 |

## 7. Summary
- **The official model is the one to beat, and nothing robustly beats it.** AutoETS loses on
  validation (-6.2% in 2025, -9.2% in 2023-24). The global count models lose badly.
- **Best pooled signals** are the **50/50 blend** (+8.5% multy-year, but unweighted -3.7%, conc 0.98,
  Nov +43% / Dec -25%), the **gated/ramped blend** (+6.7-7.2%, unweighted +1.0-1.3%, conc ~0.96-0.99),
  and the **corrected-seasonal hybrid** (+13.3% pooled / +14.6% unweighted, conc 0.93 -- the broadest).
- **Hard limit:** the top 5% of series carry 46.1% of the weight, so gain concentration ~0.46 is a
  floor for a uniform improvement; every real candidate is 0.92-0.99. The old `C<=0.5` was
  near-infeasible; Addendum 02 recalibrates it (~0.73).
- **Verdict:** outcome B stands. The pre-registered candidates (H1 restricted level-ETS, V2
  gated/ramped blend, V5 corrected seasonal overlay) are to be tested on a **clean final after 202512
  (2026, PENDING)**. Nothing is adopted.

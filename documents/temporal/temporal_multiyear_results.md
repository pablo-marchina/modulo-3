# Temporal extension -- multi-year (2023-2024) global models

Fork A increment: fetch and build two years, then score the global count/seasonal models against
the benchmark. Evidence: `assets/temporal/temporal_global_validation_multiyear.md`.

## Pipeline (works end to end)
- Downloaded the ANS TISS + ICB archives for 2023-2024: **840/840 files** (~1.5 GB) via
  `pixi run panel-multi --years 2023,2024`.
- Built the V2 tables for all **24 months, 0 blocked** (`pixi run panel-multi-v2 --years 2023,2024`),
  stacked panel **468,445 rows** at `data/interim/panel_2023_2024/modeling_panel_v2_2023_2024.csv`.
  The frozen 2025 recipe runs unchanged on earlier years.

## Result on validation (202411 / 202412) -- still no win
| model | mean rel. WMAE | Poisson deviance |
|---|---:|---:|
| benchmark | 0.00% | 3.204 |
| seasonal_factor | **-27.4%** | 5.948 |
| poisson_glm | **-39.4%** | 8.343 |
| seasonal_naive | **-47.8%** | 19.550 |

Per window: on **November** the seasonal models are much worse (seasonal_factor -53.5%); on
**December** the seasonal factor roughly **ties** the benchmark (-1.4%). With a prior year the
models finally vary (no longer a fallback), but they do not beat the pooled benchmark.

## Why -- and where the real signal is
The yearly seasonal index by calendar month (rate / year mean) shows the effect is **December**,
and it repeats:

| service | Dec 2023 | Dec 2024 | Dec 2025 |
|---|---:|---:|---:|
| **breast_imaging** | **0.75** | **0.78** | **0.689** |
| biopsy_diagnostic | 0.93 | 0.76 | 0.667 |
| radiotherapy | 0.95 | 0.70 | 0.934 |
| hormonal_targeted_therapy | 1.47 | 1.24 | 1.094 |
| other_procedural | 0.90 | 1.18 | 0.329 |

**November is not seasonal** (breast 0.96 in 2023, 1.08 in 2024), so the blanket global seasonal
factor is the wrong estimator: it distorts November and uses a one-month December index.

## Conclusion and next step
The exploitable structure is a **repeating December low concentrated in `breast_imaging`** (2023 and
2024; the 2025 value is contaminated because the seasonality scan read 202512), not a general monthly
seasonality. The next candidate is a **December-specific, service-targeted seasonal overlay** on the
pooled benchmark (and/or a proper count decomposition), which must be a **new pre-registration**. The
2024 validation has now been seen and the 2025 validation is weakly contaminated, so the honest test
requires a **clean final after 202512 (2026)**: December 2025 is **BURNED** and cannot be used (see
`temporal_outcomes_deviations.md`, deviation 2). Nothing here changes the frozen v3 protocol or its
outcome B.

# Honest out-of-sample test of V6 -- RESULT

The pre-registered V6 (seasonally-adjusted level-ETS, alpha=0.3, `addendum-03-frozen`) was tested on
a year **never used** to design it: **2022**, expanding-origin, no tuning. Evidence:
`assets/temporal/temporal_honest_test.md` (`pixi run temporal-honest --eval-years 2022`).

## Absolute error metrics (out-of-sample, 2022)
| metric | official benchmark | V6 | change |
|---|---:|---:|---:|
| WMAE (exposure-weighted) | 0.1983 | **0.1807** | **+8.90%** |
| MAE (per series) | 0.4327 | **0.3970** | +8.24% |
| RMSE | 1.7009 | **1.5326** | +9.89% |
| R^2 | 0.9723 | **0.9775** | +0.0052 |
| Poisson deviance (counts) | 1.7756 | **1.5883** | +10.55% |

By service (WMAE change): breast_imaging **+9.0%** (deviance +16.9%), biopsy +16.5%, hormonal +7.1%,
other +1.9%, radiotherapy -3.7%. The gain is broad, not only the dominant service.

(V6 improves every metric. R^2 is high for both because the rate is dominated by the level across
sparse series; the improvement is the +0.0052.)

## Result -- positive and statistically significant
| metric | value |
|---|---:|
| Pooled relative WMAE | **+8.90%** |
| Unweighted per-series relative | **+8.24%** |
| Cluster bootstrap CI (95%) | **[+4.41%, +13.83%]** |
| Gain concentration (top 5%) | 0.82 |
| Drop top 5% heaviest series | +9.01% |
| Windows improved | 5/8 |

By calendar month (pooled rel.): 05 -1.0%, 06 **+27.6%**, 07 +7.3%, 08 +4.3%, 09 -0.7%, 10 -17.7%,
11 +7.4%, 12 **+40.7%**. The December gain (+40.7%) is exactly the seasonal effect V6 was built for;
October is the one clear regression.

This is much stronger than the seen-validation number: it is out-of-sample, both the pooled and the
unweighted metric are positive, and the CI lower bound is **above zero**.

## How the test was made possible (data compatibility)
2018-2022 is a genuinely held-out block, but the frozen 2023+ recipe fails on it. Two schema
differences were handled in `scripts/build_panel_v2_multi.py` (flag `--legacy-cons-shim`, on by
default):
1. pre-2023 ambulatorial **CONS lacks `REGIME_ATENDIMENTO`** (18 vs 20 columns) -> added empty; it is
   not used by the count/rate aggregation;
2. pre-2023 CONS uses **short age labels** (`"1 a 4"`, `"80 ou mais"`, `"<1"`, quoted) vs the recipe's
   `"1 a 4 anos"`, ... -> normalised 1:1 to the same buckets.
Neither changes the modelled series (claim counts by service/age/sex and exposure).

The ANS consolidated-census path only starts at **2021-05** (earlier months are 404), so the held-out
block with a prior year is **2021-05 .. 2022-12**; the scored slice is **2022** (8 months with a
prior-year 2021 counterpart, 2022-05..12).

## Caveats (do not overclaim)
- One held-out year (2022), 8 scored months; not the pre-registered 2026 final.
- The gain is uneven month to month (October -17.7%); concentration 0.82 is still above the
  recalibrated 0.73 bound.
- The 2026 clean final in `addendum-03-frozen` remains the definitive pre-registered test.

## Verdict
V6 **survives its first honest out-of-sample test**: it beats the official benchmark significantly on
2022, driven by the December seasonal effect. The definitive pre-registered test (2026) is still
pending; the 2026 census path already exists but the TISS 2026 is not published.

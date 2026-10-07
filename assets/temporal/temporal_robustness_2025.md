# Temporal extension -- robustness of `average_benchmark_autoets` vs the benchmark (2025)

Rows: 1080 across 360 series and 3 windows.

- Pooled relative WMAE improvement: **-0.82%**
- Unweighted (per-series mean) relative improvement: **+1.47%**
- Gain concentration (top 5% of series): 0.99
- Drop top 1% heaviest series: **-0.74%**
- Drop top 5% heaviest series: **-0.16%**

## Cluster bootstrap over series

- Improvement: -0.82% (CI 95%: -4.77% .. +2.31%)

## By window

| window | relative improvement |
|---|---:|
| 202509 | -7.66% |
| 202510 | +3.03% |
| 202511 | -0.19% |

## By service

| service | relative improvement |
|---|---:|
| biopsy_diagnostic | +9.63% |
| breast_imaging | -0.83% |
| hormonal_targeted_therapy | -1.89% |
| other_procedural | -5.47% |
| radiotherapy | -4.73% |

## By calendar month

| month | relative improvement |
|---|---:|
| 09 | -7.66% |
| 10 | +3.03% |
| 11 | -0.19% |

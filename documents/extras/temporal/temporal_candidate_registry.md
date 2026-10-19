# Temporal extension -- candidate registry

Authoritative registry of the temporal candidates. All are classical (see
`temporal_tapi_compliance.md`). Code: `src/temporal/seasonal_ets.py`. Config: Addenda 03/04/05.

## Common specification
- Grain: `state x service x age_bucket x sex` (the benchmark's own stratum).
- Seasonal factor per service: `factor(s, month) = mean over prior years of
  rate(s, month) / rate(s, that year)` (ratio to the year mean); prior years only; December 2025
  excluded.
- Forecast: deseasonalize the training series by the factor, fit a **level-only ETS** with
  `alpha = 0.3`, reseasonalize by the target month's factor, shrunk toward 1 by `lambda`.

## Candidates
| id | shrinkage `lambda` | status |
|---|---|---|
| **V6** | 1.0 (none) | primary finalist; registered addendum 03/04 |
| **V7** | 0.5 (fixed) | on record |
| **V8** | 0.75 if `n_prior<=1` else 0.5 (rule) | leading improvement; registered addendum 05 |

## Evidence
| candidate | discovery 2024-2025 (pooled / unweighted) | held-out 2022 retro (pooled / unweighted) |
|---|---:|---:|
| V6 | +33.2% / +10.6% | +8.90% / +8.24% (CI [+4.41%,+13.83%]) |
| V7 | +35.2% / +13.8% | +8.89% / +6.29% |
| **V8** | **+36.4% / +14.2%** | **+10.95% / +8.33% (CI [+7.11%,+15.10%], conc 0.84)** |

Reports: `assets/temporal/temporal_factor_reliability.md`,
`assets/temporal/temporal_honest_test{,_v7,_v8}.md`, `documents/extras/temporal/temporal_addendum_0{3,4,5}.md`.

## How to run
```bash
pixi run temporal-honest --eval-years 2022 --lam 1.0   # V6
pixi run temporal-honest --eval-years 2022 --lam 0.5   # V7
pixi run temporal-honest --eval-years 2022 --lam-rule  # V8
pixi run temporal-factor-reliability                   # derive lambda
```

## Status
**Nothing adopted.** The official output remains the stratified-rate benchmark. V8 is the leading
substitution candidate, pending the clean 2026 final (`temporal_substitution_runbook.md`).

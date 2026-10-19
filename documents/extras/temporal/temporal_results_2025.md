# Temporal extension -- results so far (2025)

Protocol: `config/temporal_protocol_v3.json` (frozen). Series = `state x service x age_bucket x sex`
(360 series), target `rate_per_1000`, `H=1`, dev 202502-202508, validation 202509-202511, final
202512. Regenerate with `pixi run temporal-e0|e1|e2`.

## E0 -- diagnostics (history only)
- Panel is very sparse: **96.2%** of `claim_count` rows are zero. At the series grain: 355/360 series
  with all 12 months, **64.7%** mean zero months, **39.2%** all-zero, ~1.1% intermittent; 21 series
  carry 50% of the exposure weight. Municipality is infeasible (86.7% zero months, 74% all-zero).

## E1 -- development (4 windows with >=4 training months)
| model | mean rel. improvement | windows improved | fallback |
|---|---:|---:|---:|
| autoets | **+3.12%** | 1/4 | 39.9% |
| average (benchmark+autoets) | +1.85% | 1/4 | 0% |
| naive | -15.90% | 1/4 | 0% |
| autoarima | -70.09% | 0/4 | 0% |

Development hinted at a small AutoETS edge, concentrated in one window and with a high fallback rate.

## E2 -- validation (3 windows) and the gate
| model | mean rel. improvement | windows improved | win rate (w.) |
|---|---:|---:|---:|
| autoets | **-6.23%** | 1/3 | 0.490 |
| average | -1.61% | 1/3 | 0.513 |
| autoarima | -8.69% | 1/3 | 0.524 |
| naive | -14.34% | 1/3 | 0.450 |

**Gate E1->E2: FAIL** (no candidate improved >2% in >=2/3 of the validation windows).
**Outcome: B** --- the stratified-rate benchmark stands; Pablo's exploratory AutoETS signal is **not
replicated** on the 2025 monthly panel at this grain. The development advantage reversed on
validation, the classic sign of a fragile, non-reproducible signal.

## Notes
- An uncapped AutoARIMA exploded on development (WMAE x10); the `sanity_cap_k=5` fix tames it but it
  still loses on validation.
- Seasonal models are ineligible (12 months < 2 cycles); Croston/TSB excluded (intermittency ~1%).
- The plan's §9 says the study ends at outcome B when the gate fails; final-period evaluation is not
  reached. This is a legitimate result, not a failure of the harness.

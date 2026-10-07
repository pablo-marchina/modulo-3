# Temporal extension -- Pre-registration Addendum 04

Committed and tagged `addendum-04-frozen` **before any further run**. Machine-readable:
`config/temporal_addendum_04.json`. It **registers V6** (with its honest out-of-sample evidence) and
**defines V7** (the discovery-derived shrinkage). Protocol v3 stays frozen; Addendum 03 stays on
record.

## Registered V6 (primary finalist)
Seasonally-adjusted level-ETS:
- seasonal factor per service = mean over **prior years** of `rate(service, month) / rate(service,
  that year)` (ratio to the year mean); prior years only; December 2025 excluded (BURNED);
- deseasonalize the training series, fit a **level-only ETS** (`alpha = 0.3`), reseasonalize the
  target month.
- **Honest out-of-sample evidence (2022, never used to design it):** pooled **+8.90%**, unweighted
  +8.24%, CI **[+4.41%, +13.83%]**, Poisson deviance +10.55%, December **+40.7%**
  (`assets/temporal/temporal_honest_test.md`).
- Status: awaiting the 2026 clean final.

## V7 (secondary finalist) -- shrink the factor
V6 with the factor shrunk toward 1: `factor' = 1 + lambda*(factor - 1)`. The **derived `lambda = 0.5`**
discovery sweep (2024-01..2025-08):

| lambda | pooled | unweighted | concentration |
|---:|---:|---:|---:|
| 0.00 | +33.12% | +11.25% | 0.976 |
| 0.25 | +34.61% | +13.18% | 0.970 |
| **0.50** | **+35.17%** | **+13.80%** | 0.966 |
| 0.75 | +34.65% | +12.75% | 0.966 |
| 1.00 (V6) | +33.22% | +10.60% | 0.968 |

`lambda = 0.5` maximises the unweighted improvement and also improves the pooled metric over V6.
(`assets/temporal/temporal_factor_reliability.md`, `pixi run temporal-factor-reliability`.)

## Refuted on discovery (do not retry)
- **Reliability guard / service eligibility**: restricting the overlay to fewer services lost
  (pooled -3.6pp, unweighted -3.0pp); no count threshold helped.
- **Median level**: pooled -3.3%.
- **Blend with the benchmark** (0.25 / 0.5): pooled +12.6% / +24.0%, both below V6.

## Partitions and rules
- Discovery 2024-01..2025-08; observed 2024-11/12 and 2025-09/10/11; **clean final after 202512
  (2026), PENDING** (December factor from 2023-2024 only).
- Report always: pooled and unweighted WMAE, per-window, per-service, per-horizon, gain concentration
  (pooled and unweighted), win rate (weighted and unweighted), Poisson deviance, failures, fallbacks,
  cost.
- Adoption on the clean final: CI lower bound `>= 1%`, win rate `>= 0.50` both, concentration
  `<= 0.73`, improvement in `>= 2 of 3` windows, same sign on the final.

## Caveats
- V7 is developed on discovery; its gain over V6 is modest (+2pp pooled) and on the 2022 retro the
  shrinkage was a wash/negatively on the unweighted metric. V6 remains the primary candidate.
- The definitive pre-registered test is the **2026 clean final**.

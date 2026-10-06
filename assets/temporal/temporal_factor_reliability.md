# Temporal extension -- factor shrinkage diagnostic (discovery)

V7 = V6 with the seasonal factor shrunk toward 1: `factor' = 1 + lam*(factor - 1)`. Swept on
discovery months (2024-01..2025-08). Development only; the clean final is 2026.

| lam | pooled rel. | unweighted rel. | concentration |
|---|---:|---:|---:|
| 0 | +33.12% | +11.25% | 0.98 |
| 0.25 | +34.61% | +13.18% | 0.97 |
| 0.5 | +35.17% | +13.80% | 0.97 |
| 0.75 | +34.65% | +12.75% | 0.97 |
| 1 | +33.22% | +10.60% | 0.97 |

**Derived `lam = 0.5`** (max unweighted improvement; pooled also improves over `lam=1`).

## Alternatives tried and refuted on discovery (do not retry)
- **Reliability guard / service eligibility**: restricting the overlay to fewer services turned
  the metric into the breast-only case and *lost* (pooled -3.6pp, unweighted -3.0pp).
- **Median level** instead of the ETS level: pooled -3.3%.
- **Blend with the benchmark** (0.25/0.5): pooled +12.6% / +24.0%, both below V6.

# Temporal extension -- factor shrinkage diagnostic (discovery)

V6 with the seasonal factor shrunk toward 1: `factor' = 1 + lam*(factor - 1)`. Swept on
discovery months (2024-01..2025-08). Development only; the clean final is 2026.

| lam | pooled rel. | unweighted rel. | concentration |
|---|---:|---:|---:|
| 0 | +33.12% | +11.25% | 0.98 |
| 0.25 | +34.61% | +13.18% | 0.97 |
| 0.5 | +35.17% | +13.80% | 0.97 |
| 0.75 | +34.65% | +12.75% | 0.97 |
| 1 | +33.22% | +10.60% | 0.97 |
| rule | +36.39% | +14.19% | 0.97 |

## Per discovery year -- the rule (`lambda` by prior-year count)

| year | prior years | lam=0.5 | lam=0.75 | lam=1.0 |
|---|---:|---:|---:|---:|
| 2024 | 1 | +31.8%/+14.1% | +33.8%/+14.7% | +34.5%/+14.1% |
| 2025 | 2 | +40.5%/+13.3% | +36.0%/+9.5% | +31.2%/+4.9% |

With one prior year the factor is noisier and over-shrinking hurts, so 2024 prefers ~0.75; with
two prior years the factor is more stable and shrinking more helps, so 2025 prefers ~0.5. **V8**
uses `lambda = 0.75` when `n_prior <= 1`, else `0.5` (see `temporal_addendum_05.md`).

## Alternatives tried and refuted on discovery (do not retry)
- **Reliability guard / service eligibility**: restricting the overlay to fewer services lost
  (pooled -3.6pp, unweighted -3.0pp).
- **Uniform-prior-count shrinkage** (`0.5*min(1,n/2)` etc.): worse than V6 and V8.
- **Median level** instead of the ETS level: pooled -3.3%.
- **Blend with the benchmark** (0.25/0.5): pooled +12.6% / +24.0%, both below V6.

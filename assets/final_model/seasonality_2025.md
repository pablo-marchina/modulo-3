# Seasonality check -- 2025 monthly panel (#179)

> Produced by `src/final_model/seasonality.py` (`pixi run seasonality-2025`). A descriptive
> scan of the twelve 2025 reference months across the seven North Region states. This file
> is generated, not hand-written: every number comes from the same run that writes
> `seasonality_2025.json` and `seasonality_2025.png`.

## 1. What this is and its scope

- Issue #179, Artifact 8: a descriptive check of whether the 2025 monthly per-service rates
  move by more than the exposure-expected sampling noise.
- Reference months 2025-01 to 2025-12; one year only.
- Explicitly NOT an input to any prediction model, and no model file is modified. The scan
  is a description of the months that exist, not a seasonal model.
- Rows used: all panel rows, development and sealed together;
  `sealed_holdout_used = "descriptive_only"`: the scan selects nothing, so the sealed
  municipalities carry no selection risk, and the development-only robustness check
  (section 7) shows the pattern is not an artifact of including them.
- Exposure is de-duplicated to one value per (reference month, municipality, age bucket,
  SEXO) cell before any aggregation. The panel copies a cell's exposure into all five
  service rows, so a raw row sum counts every beneficiary five times.

## 2. Method

- Rate: `1000 * sum(claim_count) / sum(de-duplicated exposure)`, at the service grain
  (`SG_UF_BENEFICIARIO = "ALL"`) and at each state grain.
- Constant per-series rate null: p = sum(claim_count)/sum(exposure), E_m = p * N_m, X2 = sum((O_m - E_m)^2 / E_m), df = 11, phi = X2/df. The noise band is p*1000 +/- 1.96*1000*sqrt(p/N_m). observed-to-noise SD is the standard deviation of the twelve monthly rates over the expected Poisson sampling SD; under equal exposure its square is phi.
- Noise band: `p*1000 +/- 1.96*1000*sqrt(p/N_m)`.
- A series whose smallest expected count is below `MIN_EXPECTED_COUNT = 5` is flagged `insufficient_expected_count`; only its descriptive
  rates are reported and its X2, phi and p are withheld.
- Seasonal index: `rate[month] / pooled annual rate`, so `1.00` is the category's own 2025
  annual average.
- Verdict thresholds: once the chi-square clears `p < 0.05`, a series is tiered by its observed-to-noise SD ratio. ratio >= 3 is `well beyond`, 1.5 <= ratio < 3 is `modestly beyond`, and ratio < 1.5 is `within`, so a significant series whose rates still sit close to the sampling noise is reported `within` rather than `well beyond`. Significance alone does not lift the label: `radiotherapy` (ratio 1.42, chi-square p 0.0233) still read `within` despite clearing p, because the ratio stays below 1.5.

## 3. Service-level rates and the noise floor

| service | claims | exposure | pooled rate /1,000 | phi | p-value | obs/noise SD |
|---|---:|---:|---:|---:|---:|---:|
| breast_imaging | 252,582 | 24,181,109 | 10.4454 | 321.739 | < 1e-300 | 17.85 |
| biopsy_diagnostic | 943 | 24,181,109 | 0.0390 | 7.000 | 5.58e-12 | 2.66 |
| radiotherapy | 851 | 24,181,109 | 0.0352 | 2.013 | 0.0233 | 1.42 |
| hormonal_targeted_therapy | 2,809 | 24,181,109 | 0.1162 | 2.233 | 0.0105 | 1.50 |
| other_procedural | 144 | 24,181,109 | 0.0060 | 2.384 | 0.00601 | 1.54 |

**What drives the breast-imaging headline.** The series' phi of 321.74 is not a mid-year rise: 74.5% of its X2 comes from the two year-end months, both below the annual average. 2025-11 holds 16.1% (index 0.836) and 2025-12 holds 58.3% (index 0.689). Two explanations are consistent with this and one year of data does not separate them: (a) a holiday or elective-procedure slowdown at year end, or (b) a claims reporting lag for year-end events. The service split is hard to reconcile with a pure reporting lag: in 2025-12, `hormonal_targeted_therapy` rises (index 1.094) while `breast_imaging` (0.689), `biopsy_diagnostic` (0.667) and `other_procedural` (0.329) fall; a pure reporting lag would depress all five roughly equally.

Verdict per service:

- breast_imaging: the 2025 monthly rates move well beyond the exposure-expected noise floor (observed-to-noise SD ratio 17.85, phi 321.74, chi-square p < 1e-300).
- biopsy_diagnostic: the 2025 monthly rates move modestly beyond the exposure-expected noise floor (observed-to-noise SD ratio 2.66, phi 7.00, chi-square p = 5.58e-12).
- radiotherapy: the 2025 monthly rates move within the exposure-expected noise floor (observed-to-noise SD ratio 1.42, phi 2.01, chi-square p = 0.0233).
- hormonal_targeted_therapy: the 2025 monthly rates move modestly beyond the exposure-expected noise floor (observed-to-noise SD ratio 1.50, phi 2.23, chi-square p = 0.0105).
- other_procedural: the 2025 monthly rates move modestly beyond the exposure-expected noise floor (observed-to-noise SD ratio 1.54, phi 2.38, chi-square p = 0.00601).

this describes the 2025 monthly pattern across the seven North states; with one year it identifies that pattern and does not establish a repeating seasonal law.

## 4. October breast-imaging check

In 2025-10, `breast_imaging` reported 23,108 claims over 2,041,520 active beneficiaries, a rate of 11.3190 per 1,000 (z = 12.213, seasonal index 1.0836). The exposure-expected band is [10.3052, 10.5856] around 10.4454; the monthly rate clears that band.

October is elevated but is not distinctive within the April-October plateau: it ranks 3 of 12 months by seasonal index (2025-07 1.130, 2025-05 1.097 rank above it), and its X2 contribution, 149.2, is 4.2% of the series X2.

## 5. Seasonal index (dashboard scenario input)

The seasonal index is an optional dashboard scenario input (maps to the dashboard's SCENARIO_ALLOCATED evidence type if a surface ever consumes it); it is not used by the current model, its settings, or any prediction, and no model file is modified.

| service | 2025-01 | 2025-02 | 2025-03 | 2025-04 | 2025-05 | 2025-06 | 2025-07 | 2025-08 | 2025-09 | 2025-10 | 2025-11 | 2025-12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| breast_imaging | 0.989 | 1.010 | 0.999 | 1.055 | 1.097 | 1.004 | 1.130 | 1.065 | 1.046 | 1.084 | 0.836 | 0.689 |
| biopsy_diagnostic | 1.369 | 1.679 | 1.316 | 0.720 | 0.930 | 0.878 | 0.839 | 0.911 | 0.895 | 1.017 | 0.804 | 0.667 |
| radiotherapy | 1.030 | 0.959 | 0.900 | 0.813 | 0.875 | 1.156 | 1.127 | 1.276 | 1.257 | 0.891 | 0.780 | 0.934 |
| hormonal_targeted_therapy | 1.032 | 1.205 | 0.909 | 1.028 | 1.107 | 0.850 | 0.943 | 0.968 | 0.974 | 0.945 | 0.949 | 1.094 |
| other_procedural | 0.507 | 0.677 | 1.182 | 0.927 | 0.667 | 1.166 | 1.832 | 1.325 | 1.486 | 1.234 | 0.658 | 0.329 |

## 6. State-level view

Each state grain is tested against its own constant-rate null; rare services in small
states fall below the expected-count floor and are reported descriptively.

| state | service | pooled rate /1,000 | status | phi | p-value |
|---|---|---:|---|---:|---:|
| AC | biopsy_diagnostic | 0.0163 | insufficient_expected_count | n/a | n/a |
| AM | biopsy_diagnostic | 0.0013 | insufficient_expected_count | n/a | n/a |
| AP | biopsy_diagnostic | 0.0337 | insufficient_expected_count | n/a | n/a |
| PA | biopsy_diagnostic | 0.0784 | ok | 6.652 | 3.03e-11 |
| RO | biopsy_diagnostic | 0.0050 | insufficient_expected_count | n/a | n/a |
| RR | biopsy_diagnostic | 0.0366 | insufficient_expected_count | n/a | n/a |
| TO | biopsy_diagnostic | 0.0218 | insufficient_expected_count | n/a | n/a |
| AC | breast_imaging | 8.6010 | ok | 117.338 | 4.5e-270 |
| AM | breast_imaging | 6.5637 | ok | 121.896 | 6.92e-281 |
| AP | breast_imaging | 16.5318 | ok | 57.949 | 1.36e-129 |
| PA | breast_imaging | 12.8609 | ok | 108.710 | 1.3e-249 |
| RO | breast_imaging | 11.1263 | ok | 40.077 | 1.27e-87 |
| RR | breast_imaging | 13.2642 | ok | 81.512 | 3.29e-185 |
| TO | breast_imaging | 10.4541 | ok | 28.948 | 1.14e-61 |
| AC | hormonal_targeted_therapy | 0.2810 | ok | 3.860 | 1.35e-05 |
| AM | hormonal_targeted_therapy | 0.0060 | insufficient_expected_count | n/a | n/a |
| AP | hormonal_targeted_therapy | 0.0959 | ok | 2.347 | 0.00691 |
| PA | hormonal_targeted_therapy | 0.1961 | ok | 3.449 | 8.02e-05 |
| RO | hormonal_targeted_therapy | 0.1873 | ok | 0.832 | 0.608 |
| RR | hormonal_targeted_therapy | 0.0000 | insufficient_expected_count | n/a | n/a |
| TO | hormonal_targeted_therapy | 0.0397 | ok | 0.697 | 0.742 |
| AC | other_procedural | 0.0290 | insufficient_expected_count | n/a | n/a |
| AM | other_procedural | 0.0023 | insufficient_expected_count | n/a | n/a |
| AP | other_procedural | 0.0039 | insufficient_expected_count | n/a | n/a |
| PA | other_procedural | 0.0040 | insufficient_expected_count | n/a | n/a |
| RO | other_procedural | 0.0157 | insufficient_expected_count | n/a | n/a |
| RR | other_procedural | 0.0052 | insufficient_expected_count | n/a | n/a |
| TO | other_procedural | 0.0192 | insufficient_expected_count | n/a | n/a |
| AC | radiotherapy | 0.0000 | insufficient_expected_count | n/a | n/a |
| AM | radiotherapy | 0.0435 | ok | 0.821 | 0.619 |
| AP | radiotherapy | 0.0246 | insufficient_expected_count | n/a | n/a |
| PA | radiotherapy | 0.0342 | ok | 1.419 | 0.156 |
| RO | radiotherapy | 0.0035 | insufficient_expected_count | n/a | n/a |
| RR | radiotherapy | 0.0314 | insufficient_expected_count | n/a | n/a |
| TO | radiotherapy | 0.0570 | ok | 8.049 | 3.22e-14 |

The same run also persists the full monthly long frame under `monthly_rates` in the JSON: one aggregated row per (reference month, service, state), 40 series (5 service-grain + 35 state-grain) x 12 months = 480 rows, each with its de-duplicated exposure, claim count, rate per 1,000, expected count, z and seasonal index. These are series-month aggregates, not individual claim records.

## 7. Development-only robustness

The same monthly rates recomputed on the development rows only, compared with the full
panel. The annual pooled rate must stay within `20%` and the monthly
index within `0.40`; both are measured, and the run fails if either
bound is exceeded.

| service | full annual /1,000 | development annual /1,000 | annual rel. dev. | max monthly index dev. |
|---|---:|---:|---:|---:|
| breast_imaging | 10.4454 | 10.5826 | 1.3129% | 0.0205 |
| biopsy_diagnostic | 0.0390 | 0.0418 | 7.2873% | 0.0827 |
| radiotherapy | 0.0352 | 0.0356 | 1.1795% | 0.2560 |
| hormonal_targeted_therapy | 0.1162 | 0.1204 | 3.6146% | 0.0702 |
| other_procedural | 0.0060 | 0.0050 | 15.8159% | 0.3351 |

## 8. Regeneration

```bash
pixi run seasonality-2025
```

rewrites `seasonality_2025.json`, this report and the figure (`seasonality_2025.png`) in one
deterministic pass.

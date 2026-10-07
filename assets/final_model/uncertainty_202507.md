# Per-prediction dispersion ranges (Artifact 8, issue #177)

Reference month: 2025-07 (development data, pre-registered fit month from `config.FIT_MONTH`).

> These are **model dispersion ranges**, not confidence intervals. The resampling unit is the municipality, not the row, so the usual confidence-interval interpretation does not apply. Call them ranges everywhere.

## What this does

- Resamples the development municipalities with replacement 200 times with the fixed seed 42, and refits the stratified rate table on each draw.
- Takes the 5th and 95th percentile of every stratum rate across the draws as that stratum's dispersion range.
- Every prediction in a stratum gets that stratum's low and high; a stratum no draw produced falls back to the range of the per-draw overall mean rate.
- Checks how often the range contains the real outcome on out-of-fold development rows, split by exposure size and by service.

## Frozen constants

- Seed: `42` (the resampling seed; written down so the draws reproduce exactly).
- Draws: `200` resampled versions of the rate table.
- Range bounds: 5th and 95th percentiles.
- Resampling unit: `CD_MUNICIPIO_BENEFICIARIO` (whole municipalities, never individual rows).
- Exposure band edges: 1, 3, 7, 17, 63 (top band open, `63+`); frozen 20/40/60/80-percentile cuts of the July exposure table, so the bands do not shift with the reference month.
- Minimum municipalities for support: `3`; a stratum fed by fewer municipalities is flagged `insufficient_support`.

## Data

- Table: `data/interim/modeling_dataset_v2_202507.csv`.
- Development rows: 15,835 in 357 municipalities, 360 strata.
- Sealed-holdout rows are excluded before any fit or draw.

## The saved draws (reusable)

- Long table at `outputs/uncertainty/uncertainty_draws_202507.csv`: one row per (draw, stratum), 71,235 rows.
- SHA-256: `5d8ee142c74c8ebb1713fe14802e642df83e9167e927fc08f26de226d2759393`.
- This file is Git-ignored (row-level output). The seed above reproduces it exactly; the hash lets a reviewer confirm the reused draws match this run.

## Coverage on out-of-fold development rows

For each municipality GroupKFold fold, the point prediction and the dispersion draws are built from that fold's training municipalities only and applied to the held-out fold. Neither the prediction nor its range has seen the checked rows.

Overall: 0.838 of rows covered (13,275 of 15,835); exposure-weighted coverage 0.787; median range width 0.000 per 1,000; 59.4% of rows have a zero-width range (an all-zero stratum).

Restricting to the 6,429 rows with a range of positive width, row coverage is 0.613 and exposure-weighted coverage is 0.744. The headline figure is dominated by the 59.4% zero-width rows, which are covered by construction (their rate is 0 in every draw).

Real evidence (supported strata only, 15,825 rows): 0.839 of rows covered, exposure-weighted 0.787.

### By exposure size

| exposure_band   |   n_rows |   total_exposure |   n_covered |   row_coverage |   exposure_weighted_coverage |   mean_range_width_per_1000 |   median_range_width_per_1000 |   share_zero_width |   n_rows_positive_width |   row_coverage_positive_width |   exposure_weighted_coverage_positive_width |
|:----------------|---------:|-----------------:|------------:|---------------:|-----------------------------:|----------------------------:|------------------------------:|-------------------:|------------------------:|------------------------------:|--------------------------------------------:|
| 1 - 3           |     4245 |   7785           |        3698 |       0.871143 |                     0.86641  |                     3.16361 |                             0 |           0.610836 |                    1652 |                      0.669492 |                                    0.662219 |
| 3 - 7           |     2565 |  13620           |        2146 |       0.836647 |                     0.836564 |                     2.77149 |                             0 |           0.583236 |                    1069 |                      0.60898  |                                    0.607812 |
| 7 - 17          |     2755 |  32470           |        2283 |       0.828675 |                     0.828457 |                     2.78791 |                             0 |           0.58657  |                    1139 |                      0.585601 |                                    0.584204 |
| 17 - 63         |     3105 | 106130           |        2556 |       0.823188 |                     0.821794 |                     2.13841 |                             0 |           0.592915 |                    1264 |                      0.568829 |                                    0.568687 |
| 63+             |     3165 |      8.73668e+06 |        2592 |       0.818957 |                     0.786329 |                     1.97955 |                             0 |           0.587678 |                    1305 |                      0.610728 |                                    0.746955 |

### By service

| service                   |   n_rows |   total_exposure |   n_covered |   row_coverage |   exposure_weighted_coverage |   mean_range_width_per_1000 |   median_range_width_per_1000 |   share_zero_width |   n_rows_positive_width |   row_coverage_positive_width |   exposure_weighted_coverage_positive_width |
|:--------------------------|---------:|-----------------:|------------:|---------------:|-----------------------------:|----------------------------:|------------------------------:|-------------------:|------------------------:|------------------------------:|--------------------------------------------:|
| biopsy_diagnostic         |     3167 |      1.77934e+06 |        2990 |       0.944111 |                     0.861824 |                   0.0508287 |                       0       |           0.811809 |                     596 |                      0.724832 |                                    0.646907 |
| breast_imaging            |     3167 |      1.77934e+06 |        1291 |       0.407641 |                     0.60165  |                  12.2464    |                       3.08813 |           0.139564 |                    2725 |                      0.316697 |                                    0.627187 |
| hormonal_targeted_therapy |     3167 |      1.77934e+06 |        2765 |       0.873066 |                     0.827556 |                   0.359488  |                       0       |           0.663088 |                    1067 |                      0.635426 |                                    0.707853 |
| other_procedural          |     3167 |      1.77934e+06 |        3156 |       0.996527 |                     0.946498 |                   0.108797  |                       0       |           0.840859 |                     504 |                      0.994048 |                                    0.99478  |
| radiotherapy              |     3167 |      1.77934e+06 |        3073 |       0.970319 |                     0.697735 |                   0.219676  |                       0       |           0.514683 |                    1537 |                      0.953806 |                                    0.979812 |

### By dispersion status

| dispersion_status    |   n_rows |   total_exposure |   n_covered |   row_coverage |   exposure_weighted_coverage |   mean_range_width_per_1000 |   median_range_width_per_1000 |   share_zero_width |   n_rows_positive_width |   row_coverage_positive_width |   exposure_weighted_coverage_positive_width |
|:---------------------|---------:|-----------------:|------------:|---------------:|-----------------------------:|----------------------------:|------------------------------:|-------------------:|------------------------:|------------------------------:|--------------------------------------------:|
| insufficient_support |       10 |     15           |           0 |       0        |                     0        |                     1.14674 |                       1.14674 |           0        |                      10 |                      0        |                                     0       |
| stratum              |    15825 |      8.89666e+06 |       13275 |       0.838863 |                     0.787054 |                     2.59796 |                       0       |           0.594376 |                    6419 |                      0.613803 |                                     0.74359 |

### Thin-support strata (insufficient support)

| SG_UF_BENEFICIARIO   | category                  | age_bucket   | SEXO      |   dispersion_low_rate_per_1000 |   dispersion_high_rate_per_1000 |   n_draws_present |   n_municipalities | dispersion_status    |
|:---------------------|:--------------------------|:-------------|:----------|-------------------------------:|--------------------------------:|------------------:|-------------------:|:---------------------|
| AM                   | biopsy_diagnostic         | Unknown      | Masculino |                              0 |                               0 |               124 |                  1 | insufficient_support |
| AM                   | breast_imaging            | Unknown      | Masculino |                              0 |                               0 |               124 |                  1 | insufficient_support |
| AM                   | hormonal_targeted_therapy | Unknown      | Masculino |                              0 |                               0 |               124 |                  1 | insufficient_support |
| AM                   | other_procedural          | Unknown      | Masculino |                              0 |                               0 |               124 |                  1 | insufficient_support |
| AM                   | radiotherapy              | Unknown      | Masculino |                              0 |                               0 |               124 |                  1 | insufficient_support |
| PA                   | biopsy_diagnostic         | Unknown      | Masculino |                              0 |                               0 |               123 |                  1 | insufficient_support |
| PA                   | breast_imaging            | Unknown      | Masculino |                              0 |                               0 |               123 |                  1 | insufficient_support |
| PA                   | hormonal_targeted_therapy | Unknown      | Masculino |                              0 |                               0 |               123 |                  1 | insufficient_support |
| PA                   | other_procedural          | Unknown      | Masculino |                              0 |                               0 |               123 |                  1 | insufficient_support |
| PA                   | radiotherapy              | Unknown      | Masculino |                              0 |                               0 |               123 |                  1 | insufficient_support |

## How to read this, and limits

- The range is a property of the stratum rate estimate, so every row in a stratum shares it. It reflects variation between municipalities, so a stratum present in few municipalities gets a wide and less reliable range.
- The percentiles are taken over the refit stratum rate, so the range describes how much the estimated rate moves when municipalities are resampled. An individual held-out municipality spreads more than that, which is why the measured coverage is below the nominal 90% for some services and why this is not a confidence interval or a prediction interval.
- Zero-width ranges are real: a stratum whose rows are all zero claims has rate 0 in every draw, so its low and high are both 0. Those rows are covered for free, so coverage is reported both over all rows and over only the positive-width rows; the positive-width figure is the one that shows how much evidence the range carries.
- A stratum fed by fewer than 3 municipalities is flagged `insufficient_support`: it keeps a numeric range so it stays visible, but its rows are listed separately and excluded from the real-evidence aggregates, rather than silently taking the overall-mean range. The thin-support table additionally lists any stratum that fewer than all `n_draws` draws produced, as a diagnostic column.
- The range is built from development municipalities only and is not rechecked against the sealed holdout, which stays used once in Artifact 7.
- `n_draws_present` per stratum (in the JSON) shows how many of the 200 draws produced that stratum, and `n_municipalities` how many municipalities feed it; a small count means the range rests on few draws or few municipalities, and such strata appear in the thin-support table above.
- The 200 draws are kept so later plan-level ranges can reuse the same resampled data instead of drawing their own.

## Reproduce

```bash
pixi run uncertainty-202507
```

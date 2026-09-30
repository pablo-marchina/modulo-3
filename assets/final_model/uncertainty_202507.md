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

### By exposure size

| exposure_band   |   n_rows |   total_exposure |   n_covered |   row_coverage |   exposure_weighted_coverage |   mean_range_width_per_1000 |   median_range_width_per_1000 |   share_zero_width |
|:----------------|---------:|-----------------:|------------:|---------------:|-----------------------------:|----------------------------:|------------------------------:|-------------------:|
| 1 - 3           |     4245 |   7785           |        3698 |       0.871143 |                     0.86641  |                     3.16361 |                             0 |           0.610836 |
| 3 - 7           |     2565 |  13620           |        2146 |       0.836647 |                     0.836564 |                     2.77149 |                             0 |           0.583236 |
| 7 - 17          |     2755 |  32470           |        2283 |       0.828675 |                     0.828457 |                     2.78791 |                             0 |           0.58657  |
| 17 - 63         |     3105 | 106130           |        2556 |       0.823188 |                     0.821794 |                     2.13841 |                             0 |           0.592915 |
| 63 - 214719     |     3165 |      8.73668e+06 |        2592 |       0.818957 |                     0.786329 |                     1.97955 |                             0 |           0.587678 |

### By service

| service                   |   n_rows |   total_exposure |   n_covered |   row_coverage |   exposure_weighted_coverage |   mean_range_width_per_1000 |   median_range_width_per_1000 |   share_zero_width |
|:--------------------------|---------:|-----------------:|------------:|---------------:|-----------------------------:|----------------------------:|------------------------------:|-------------------:|
| biopsy_diagnostic         |     3167 |      1.77934e+06 |        2990 |       0.944111 |                     0.861824 |                   0.0508287 |                       0       |           0.811809 |
| breast_imaging            |     3167 |      1.77934e+06 |        1291 |       0.407641 |                     0.60165  |                  12.2464    |                       3.08813 |           0.139564 |
| hormonal_targeted_therapy |     3167 |      1.77934e+06 |        2765 |       0.873066 |                     0.827556 |                   0.359488  |                       0       |           0.663088 |
| other_procedural          |     3167 |      1.77934e+06 |        3156 |       0.996527 |                     0.946498 |                   0.108797  |                       0       |           0.840859 |
| radiotherapy              |     3167 |      1.77934e+06 |        3073 |       0.970319 |                     0.697735 |                   0.219676  |                       0       |           0.514683 |

## How to read this, and limits

- The range is a property of the stratum rate estimate, so every row in a stratum shares it. It reflects variation between municipalities, so a stratum present in few municipalities gets a wide and less reliable range.
- The percentiles are taken over the refit stratum rate, so the range describes how much the estimated rate moves when municipalities are resampled. An individual held-out municipality spreads more than that, which is why the measured coverage is below the nominal 90% for some services and why this is not a confidence interval or a prediction interval.
- Zero-width ranges are real: a stratum whose rows are all zero claims has rate 0 in every draw, so its low and high are both 0.
- The range is built from development municipalities only and is not rechecked against the sealed holdout, which stays used once in Artifact 7.
- `n_draws_present` per stratum (in the JSON) shows how many of the 200 draws produced that stratum, and `n_municipalities` how many municipalities feed it; a small count means the range rests on few draws or few municipalities.
- The 200 draws are kept so later plan-level ranges can reuse the same resampled data instead of drawing their own.

## Reproduce

```bash
pixi run uncertainty-202507
```

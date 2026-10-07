# Municipality segmentation -- July 2025 (#178)

> Produced by `src/final_model/segmentation.py` (`pixi run segment-municipalities`). Unsupervised KMeans over 450 North Region municipalities from the frozen July 2025 modeling dataset. This file is generated, not hand-written: the per-segment sentences are re-derived from the stats table and the run fails if any of the 21 clause checks disagrees. Every number here comes from the same run that writes `municipality_segmentation_202507.json`, `municipality_segment_labels_202507.csv` and `municipality_segmentation_202507.png`.

## 1. What this is and its scope

- Issue #178, Artifact 8: a descriptive segmentation of the July 2025 municipality universe.
- Reference month 2025-07 only; there is no other month in this artifact.
- Unsupervised: no target is used to fit anything, so the segments are a description, not a prediction.
- Explicitly NOT an input to any prediction model. It does not feed Artifact 7 or Artifact 8's out-of-time test; it is a separate descriptive deliverable.
- Scope is the 450 North Region municipalities present in the frozen July dataset (357 development + 93 sealed).
- The point of the artifact is a handful of simple, understandable categories for the business side and the dashboard; the card's example categories "high activity, mostly imaging" versus "low activity, spread evenly" are illustrative, and the single `segment_label` is built to be joined onto the main results table.

## 2. Leakage policy

The 357/93 split is structural.

- Fit set = the 52 development municipalities whose de-duplicated total `QT_BENEFICIARIO_ATIVO` reaches `1000` active beneficiaries (de-duplicated across the five service rows).
- The `StandardScaler`, the k search and the final KMeans centroids are fitted on that fit set alone.
- All 450 municipalities are then transformed with the fit-set scaler and assigned with `.predict()`; every municipality gets a label.
- No sealed municipality enters the fit set: the module asserts the fit set is a subset of the development ids, is non-empty and at least 30 strong, and is disjoint from the sealed ids.

## 3. Features and exposure-weighted aggregation

`19` features, in this order:

```text
obs_rate_breast_imaging
obs_rate_biopsy_diagnostic
obs_rate_radiotherapy
obs_rate_hormonal_targeted_therapy
obs_rate_other_procedural
pred_rate_breast_imaging
pred_rate_biopsy_diagnostic
pred_rate_radiotherapy
pred_rate_hormonal_targeted_therapy
pred_rate_other_procedural
age_share_<40
age_share_40-49
age_share_50-59
age_share_60-69
age_share_70+
age_share_Unknown
sex_share_Feminino
sex_share_Masculino
log_exposure
```

Each feature aggregates the row-level July dataset by municipality (`CD_MUNICIPIO_BENEFICIARIO`). `QT` below is `QT_BENEFICIARIO_ATIVO`; the five service `category` rows of one age bucket x SEXO cell share a single `QT` value, so municipality-level sums de-duplicate to one value per cell:

- `obs_rate_<service>` = `1000 * sum(claim_count) / sum(QT)` over the municipality's rows for that service.
- `pred_rate_<service>` = `sum(benchmark_rate * QT) / sum(QT)`, the exposure-weighted benchmark rate the stratified-rate benchmark predicts for the municipality's rows.
- `age_share_<bucket>` = de-duplicated `sum(QT in bucket) / sum(QT)`.
- `sex_share_<level>` = de-duplicated `sum(QT in level) / sum(QT)`.
- `log_exposure` = `log(sum(QT))` over de-duplicated cells, the municipality's true total exposure on a log scale.

A segment's service rate pools its members the same way: the sum over member rows of `rate * QT` divided by the summed `QT`.

### Why the segments do not differ by service mix

July V2 shares one exposure value across the five `category` rows of each municipality x age bucket x SEXO cell: `notebooks/2_data_pipeline.ipynb` builds the domain by cross join (`exposure_base.merge(services, how="cross")`), copying each cell's exposure into all five category rows instead of apportioning it. `documents/extras/evidence_framework_4_4.md` records that the same value is the `sample_weight` of every fit and metric, and `notebooks/7_model_comparison.ipynb` gives the reason: the same beneficiaries are the population at risk for each category.

Exposure is shared rather than apportioned by design: the data carries no service-specific population at risk -- there is no eligibility or biomarker information attributing beneficiaries to a particular service -- so nothing supports splitting a municipality's active beneficiaries across the five services, and apportioning by each service's share of claims was rejected because it would make the denominator depend on the numerator. Exposure is therefore one value per (municipality, age bucket, SEXO) cell, reused verbatim by all five service rows, so the measured per-service exposure share is exactly 0.2 for every service in all 450 municipalities. The rule that follows is that exposure must never be summed across services -- that counts each link five times -- and the module enforces it: `_cell_exposure()` de-duplicates to one value per cell before any municipality sum, and raises if a cell's exposure is ever non-constant.

Measured on this run, every service holds 0.2000 of its municipality's exposure in all 450 municipalities (min 0.2000, max 0.2000, std 0.00e+00), so the five `obs_rate_*` and the five `pred_rate_*` features share one denominator and differ only by numerator; between-municipality variation in service mix is zero by construction.

Claims are concentrated in `breast_imaging` (98.4% of all July claims; `biopsy_diagnostic` 0.273%, `radiotherapy` 0.331%, `hormonal_targeted_therapy` 0.914%, `other_procedural` 0.091%), so the two highest-volume services are `breast_imaging` in every segment (section 5). The card's example categories ('high activity, mostly imaging' vs 'low activity, spread evenly') are illustrative; the service-mix axis is inert by construction in this dataset, so the segments separate on the axes the data supports -- exposure size, age/sex mix and rate level -- which is what S1..S3 capture.

(`documents/documentation.md` carries `screening_imaging | 26,285 | 96.77%`, the raw seven-category pre-V2 claims table, a different dataset; do not compare it with the shares above.)

## 4. How k was chosen

KMeans is scored for k in 3..8 on the support-filtered fit set (52 municipalities); silhouette is Euclidean on the standardized features.

| k | inertia | silhouette |
|---:|---:|---:|
| 3 | 628.9120 | 0.2178 |
| 4 | 567.0304 | 0.2133 |
| 5 | 522.8374 | 0.1789 |
| 6 | 485.7179 | 0.1874 |
| 7 | 436.4354 | 0.1732 |
| 8 | 402.8808 | 0.1565 |

The tie-break is "highest silhouette; ties resolved toward the smaller k". Chosen k = 3 (silhouette 0.2178).

### Support-filter sensitivity note

Only the k-selection silhouettes are recomputed for the alternative support thresholds; the final model and every label use MIN_FIT_EXPOSURE = 1000 active beneficiaries (de-duplicated across the five service rows) alone.

| threshold | fit municipalities | chosen k | silhouette |
|---:|---:|---:|---:|
| 200 | 142 | 3 | 0.1831 |
| 1,000 | 52 | 3 | 0.2178 |
| 2,000 | 38 | 4 | 0.2320 |

## 5. Segments

Each segment below is described by the clauses that are re-derived from the stats table and verified on every run.

### S1

**Group description in business terms:** S1 is a high-activity group, mostly breast_imaging (98% of its observed volume).

S1 covers 144 municipalities, 76.1% of the 450 in scope. Its municipalities hold 1,533,957 active beneficiaries (de-duplicated across the five service rows), 76.1% of the July 2025 total. The two highest-volume services are breast_imaging and hormonal_targeted_therapy, at 19,162 and 179 observed claims. Against the benchmark, the segment under-predicts demand by 0.16 events per 1,000 active beneficiaries (overall -0.17). Most exposure sits in the <40 age bucket, 60.9% of the segment. Women account for 52.1% of its exposure.

### S2

**Group description in business terms:** S2 is a low-activity group, mostly breast_imaging (99% of its observed volume).

S2 covers 264 municipalities, 16.1% of the 450 in scope. Its municipalities hold 323,996 active beneficiaries (de-duplicated across the five service rows), 16.1% of the July 2025 total. The two highest-volume services are breast_imaging and hormonal_targeted_therapy, at 2,586 and 9 observed claims. Against the benchmark, the segment over-predicts demand by 1.63 events per 1,000 active beneficiaries (overall -0.17). Most exposure sits in the <40 age bucket, 71.8% of the segment. Women account for 42.1% of its exposure.

### S3

**Group description in business terms:** S3 is a high-activity group, mostly breast_imaging (98% of its observed volume).

S3 covers 42 municipalities, 7.9% of the 450 in scope. Its municipalities hold 158,524 active beneficiaries (de-duplicated across the five service rows), 7.9% of the July 2025 total. The two highest-volume services are breast_imaging and hormonal_targeted_therapy, at 2,055 and 33 observed claims. Against the benchmark, the segment over-predicts demand by 0.43 events per 1,000 active beneficiaries (overall -0.17). Most exposure sits in the <40 age bucket, 60.8% of the segment. Women account for 53.1% of its exposure.

### Segment stats

| segment | municipalities | exposure share | total exposure | median exposure | mean gap | dominant age bucket | female share |
|---|---:|---:|---:|---:|---:|---|---:|
| S1 | 144 | 76.07% | 1,533,957 | 190 | +0.1639 | <40 | 52.06% |
| S2 | 264 | 16.07% | 323,996 | 96 | -1.6276 | <40 | 42.10% |
| S3 | 42 | 7.86% | 158,524 | 258 | -0.4280 | <40 | 53.11% |

Per-service exposure-weighted observed rate, predicted rate and gap (events per 1,000 active beneficiaries):

| segment | service | observed rate | predicted rate | gap |
|---|---|---:|---:|---:|
| S1 | breast_imaging | 12.4919 | 12.3253 | +0.1666 |
| S1 | biopsy_diagnostic | 0.0411 | 0.0343 | +0.0067 |
| S1 | radiotherapy | 0.0495 | 0.0468 | +0.0028 |
| S1 | hormonal_targeted_therapy | 0.1167 | 0.1042 | +0.0125 |
| S1 | other_procedural | 0.0091 | 0.0076 | +0.0015 |
| S2 | breast_imaging | 7.9816 | 9.6178 | -1.6362 |
| S2 | biopsy_diagnostic | 0.0062 | 0.0441 | -0.0380 |
| S2 | radiotherapy | 0.0093 | 0.0294 | -0.0202 |
| S2 | hormonal_targeted_therapy | 0.0278 | 0.0675 | -0.0397 |
| S2 | other_procedural | 0.0000 | 0.0080 | -0.0080 |
| S3 | breast_imaging | 12.9633 | 13.3999 | -0.4366 |
| S3 | biopsy_diagnostic | 0.0063 | 0.0000 | +0.0063 |
| S3 | radiotherapy | 0.0063 | 0.0001 | +0.0062 |
| S3 | hormonal_targeted_therapy | 0.2082 | 0.2370 | -0.0288 |
| S3 | other_procedural | 0.0505 | 0.0430 | +0.0074 |

## 6. Labels and regeneration

`municipality_segment_labels_202507.csv` has 450 rows with columns `CD_MUNICIPIO_BENEFICIARIO`, `SG_UF_BENEFICIARIO`, `split`, `segment_label`. The CSV is the downstream join table and is git-ignored by repository policy (`.gitignore` carries `*.csv`); the committed, inspectable twin is `municipality_segment_labels_202507.json`, the same rows in the same order. Regenerate both with:

```bash
pixi run segment-municipalities
```

which rewrites the CSV, the labels JSON twin (`municipality_segment_labels_202507.json`), the segmentation JSON (`municipality_segmentation_202507.json`), this report and the figure (`municipality_segmentation_202507.png`) in one deterministic pass (seed 42).

## 7. Definition of done and acceptance criteria

The issue #178 card's own checklist, each item with this run's evidence.

| Type | Criterion | Evidence |
|---|---|---|
| DoD | Every municipality, including the ones kept aside for later testing, has a group label. | `municipality_segment_labels_202507.csv` has 450 rows and 450 unique municipality codes -- all 450 in scope, 357 development + 93 sealed -- and every row carries a non-empty `segment_label`. |
| DoD | A report and chart are saved, with a plain description of each group. | This report (`municipality_segmentation_202507.md`) and the chart `assets/final_model/figures/municipality_segmentation_202507.png` are written by the module; each segment gets a plain business line plus 21 description clauses re-derived from the same stats row. |
| DoD | The chosen number of groups, and how it was chosen, is written down clearly. | Chosen k = 3, picked by maximum silhouette on the support-filtered fit set (section 4, silhouette 0.2178); tie-break = highest silhouette; ties resolved toward the smaller k. |
| AC | The number of groups is chosen using only the training municipalities. | Silhouette is scored on the 52 development municipalities that clear the support filter (`k_selection_scope` = `development_only_and_support_filtered`); no sealed municipality enters the k search. |
| AC | The plain description of each group actually matches what the numbers show for that group. | All 21 clause checks are re-derived from the same stats row that produced the sentence, so a mismatch raises and the artifacts are not written. This catches format/refactor drift -- it is a self-consistency check of that row, not an independent check of `_segment_record`. |
| AC | The output is a single, simple label per municipality, ready to be added to other tables. | `municipality_segment_labels_202507.csv` has exactly one `segment_label` column (values S1, S2, S3) keyed by `CD_MUNICIPIO_BENEFICIARIO`; downstream tables join on its `CD_MUNICIPIO_BENEFICIARIO`/`segment_label` columns. `municipality_segment_labels_202507.json` is the committed, inspectable evidence for this AC. |

### Engineering invariants (supporting evidence)

Internal guarantees behind the checklist above, not the card's criteria.

| Invariant | Evidence |
|---|---|
| Fit set is the development municipalities with de-duplicated total QT_BENEFICIARIO_ATIVO >= MIN_FIT_EXPOSURE = 1000. | 52 of 357 development municipalities clear the threshold. |
| The StandardScaler, the k search and the final KMeans are fitted on the fit set only. | `k_selection_scope` = `final_fit_scope` = `development_only_and_support_filtered`; `n_fit_municipalities` = 52 in the JSON. |
| The fit set is non-empty and at least MIN_FIT_MUNICIPALITIES = 30. | `select_fit_municipalities` asserts n_fit = 52 >= 30. |
| No sealed holdout municipality enters the fit set. | The fit set is asserted to be a subset of the development ids and disjoint from the sealed ids before any fit. |
| All 450 municipalities are labelled by assignment with the fit-set scaler and centroids. | municipality_segment_labels_202507.csv holds 450 rows and 450 unique municipality codes. |
| k is re-picked on the fit set by max silhouette, ties to the smaller k. | Chosen k = 3 (silhouette 0.2178); tie-break = highest silhouette; ties resolved toward the smaller k. |
| The JSON records the support threshold, its unit and the fit-set size. | `fit_support_threshold` = 1000, `fit_support_unit` = `QT_BENEFICIARIO_ATIVO`, `n_fit_municipalities` = 52. |
| A sensitivity note reports the chosen k and silhouette for the 200 / 1,000 / 2,000 thresholds. | `k_selection_sensitivity.thresholds` in the JSON: 200 -> k=3 (0.1831); 1,000 -> k=3 (0.2178); 2,000 -> k=4 (0.2320). |
| The report is generated by the module and its per-segment sentences are re-derived from the stats table. | 21 clause checks are re-derived from the same stats row `describe_segment` built them from and verified on every run; a mismatch raises and the artifact is not written. They catch format/refactor drift, not a bug inside `_segment_record` that corrupts the row both sides read. |
| The figure is written to a git-trackable PNG path (not a `*.csv`). | `assets/final_model/figures/municipality_segmentation_202507.png` at dpi 150 with `bbox_inches="tight"`. |
| The segmentation is reproducible from a pixi task. | `pixi run segment-municipalities` rewrites the JSON, the CSV, this report and the figure in one deterministic pass. |

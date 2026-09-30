# Artifact 8 pre-registration: how the final model is chosen

This file fixes the test before any month other than July 2025 is scored. The commit time of this file
and of `preregistration_art8.json` is the evidence that it predates the test. The JSON is the
machine-readable copy; the two must say the same thing. Any change after the first Aug-Dec 2025 score
is a protocol deviation and has to be reported as one.

## Why an out-of-time test

The sealed municipality holdout was consumed in Artifact 7 (its lock exists), so it cannot choose the
final model. The fresh test is August to December 2025 of the same ANS TISS source, for the same North
Region states. Only July 2025 has been scored so far, and only on development rows.

## Fit scope

Every candidate is fit once on the July 2025 development rows (357 municipalities, 15,835 rows,
`split == development`), exactly as in Artifact 7, and then frozen. Nothing is refit or tuned on
Aug-Dec 2025. The four features are `SG_UF_BENEFICIARIO`, `category`, `age_bucket` and `SEXO`; the
target is `rate_per_1000` with `QT_BENEFICIARIO_ATIVO` as exposure.

## Candidates

- **The stratified rate table** (the reference). Exposure-weighted mean rate per state, service, age
  bucket and sex stratum. An unseen stratum takes the unweighted mean of the table's stratum rates, as
  in Artifact 7.
- **The five frozen Artifact 7 configurations**, read from
  `assets/model_comparison/results/decision_rule_preholdout_202507.json` and cross-checked against
  `rf_frozen_config.json`: Poisson Regression (`alpha` 0.0001), Decision Tree (`max_depth` 8,
  `min_samples_leaf` 20), Random Forest (`max_depth` none, `min_samples_leaf` 20, 300 trees),
  HGB-Poisson (`learning_rate` 0.05, `max_leaf_nodes` 31) and Gradient Boosting (`learning_rate` 0.05,
  `max_depth` 3). The settings that were never tuned are in `src/final_model/config.py`. The sha256 of
  the Artifact 7 inputs is in the JSON.
- **One AutoML champion**, filled only from `best_model` of `assets/final_model/automl_search_202507.json`
  as it stands at the end of Day 3 (2026-09-30). The file is then frozen and its hash goes into the
  out-of-time lock. The champion is refit through `best_model.refit_code` with `fitted_params` kept
  exactly as saved, including `early_stopping` and `validation_fraction`. The AutoML development score
  (1.0538) was known when this file was written.

## Test scope

The test months are 202508 to 202512, scored once by `scripts/evaluate_out_of_time_once.py`, which
writes `assets/final_model/out_of_time_lock_2025.json` and refuses to run again once it exists. The
primary population is all North Region municipalities, pooled over the months. The development
municipalities and the 93 sealed municipalities are also reported separately. A month whose ANS files
fail the completeness check is blocked and dropped; it is never filled with zeros.

## Metrics

The primary metric is exposure-weighted MAE on `rate_per_1000`. The secondary metrics are event-count
MAE and Poisson deviance. Per-service and per-month results, the dispersion range and calibration by state are
reported, but the decision uses the primary metric only.

## Decision rule

A challenger replaces the rate table only if both conditions hold:

1. Its pooled Aug-Dec primary metric on the primary population is lower than the table's by more than
   the margin.
2. Its primary metric is lower than the table's in at least 4 of the 5 test months. If months are
   blocked, it must win in ceil(0.8 x n) of the n available months, and n must be at least 3.

A month is won when the challenger's exposure-weighted MAE for that month is strictly lower than the
table's. If several challengers meet both conditions, the one with the lowest pooled metric is chosen;
ties go to the simpler model, in this order: rate table, Decision Tree, Poisson Regression, Random
Forest, HGB-Poisson, Gradient Boosting, AutoML. If none meets both conditions, or fewer than 3 months
are available, the rate table is the final model. The rule is applied once, mechanically, with no other
criterion and no re-run.

**Margin: 0.040714** (exposure-weighted MAE on `rate_per_1000`), equal to 0.1 times the rate table's development fold standard deviation (0.4071). This adapts Artifact 7's near-tie rule and does not copy it. Artifact 7 compared a candidate with the benchmark using 0.1 times that candidate's own development fold standard deviation (`near_tie_std_fraction` in `decision_rule_preholdout_202507.json`). Here one fixed margin is used for every challenger, built from the rate table's standard deviation, so all challengers are held to the same bar and the bar cannot depend on a challenger's own results.

The July fold standard deviation is the only measure of MAE variability available before the test. It comes from municipality-grouped folds, so it reflects sampling variation between municipalities. A pooled Aug-Dec MAE averages over five months and all municipalities, so its sampling noise should be smaller than one fold's, which makes the margin conservative on that side. It does not measure month-to-month drift, which is why the month-win condition is also required. The fraction 0.1 was inherited from Artifact 7, not tuned. The value was fixed here knowing that the AutoML development gain over the table (0.0485) is larger than this margin.

## Operational policy

The selected model stays frozen as fit on July development rows, and its out-of-time metrics are the
reported evidence. The operational model is the same estimator refit on all 2025 months and all
municipalities as a new version (`prediction_origin` OPERATIONAL), which produces the prediction base
and the dashboard. Its metrics are in-sample and are never quoted as independent evidence.

## What is not claimed

- A stable seasonal law. There is one year of data.
- Generalization beyond the North Region, or beyond ANS TISS data.
- Patients. The target is a claims-based utilization proxy.
- Anything about months after December 2025.

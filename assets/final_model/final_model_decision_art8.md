# Final model decision (Artifact 8)

**Selected estimator: the stratified-rate benchmark** (`stratified_rate_benchmark`). It is the final model by the pre-registered one-shot out-of-time test, applied once to August to December 2025. No challenger beats the rate table by more than the margin and in enough months.

## The decision rule and how each challenger fared

A challenger replaces the table only if its pooled exposure-weighted MAE is lower by more than 0.040714 and it is strictly lower in at least 4 of 5 months.

| Challenger | Pooled MAE | Improvement over the table | Months won | Margin met | Wins met |
|---|---:|---:|---:|:---:|:---:|
| automl_champion | 0.6688 | -0.0036 | 2 of 5 | no | no |
| hgb_poisson | 0.6712 | -0.0060 | 2 of 5 | no | no |
| decision_tree | 0.7023 | -0.0372 | 0 of 5 | no | no |
| poisson_regression | 0.7576 | -0.0925 | 0 of 5 | no | no |
| random_forest | 0.8556 | -0.1905 | 0 of 5 | no | no |
| gradient_boosting | 1.0764 | -0.4112 | 0 of 5 | no | no |
| **stratified_rate_benchmark (table)** | **0.6652** | reference | reference | | |

A negative improvement means the challenger is worse than the table.

## Evidence, kept apart

The three numbers below answer different questions and must not be mixed.

| Evidence | Exposure-weighted MAE | What it is |
|---|---:|---|
| Development, out of fold (Artifact 7) | 1.1023 (fold std 0.4071) | Municipality-grouped folds on the July development rows. |
| Sealed municipality holdout (Artifact 7) | 0.8088 | Consumed once; it did not choose this model and cannot be scored again. |
| Out of time, Aug-Dec 2025 (pooled) | 0.6652 | The one-shot test this decision rests on. |

Out of time, by month: 202508 0.4558, 202509 0.5373, 202510 0.4957, 202511 0.7770, 202512 1.0586.

## Evaluation version and operational version

- **Evaluation version (`202507`)**: stratified rate table fit on the 15,835 July 2025 development rows (357 municipalities); frozen; nothing is refit or tuned on any later month.
- **Operational version (`2025`, origin `OPERATIONAL`)**: the same estimator refit on all 238,220 rows of the twelve 2025 months, all 450 municipalities, through scoring.fit_rate_table(operational=True). Its rates are in `assets/final_model/operational_rate_table_2025.json` and its prediction base is `outputs/prediction_base_operational_2025.csv` (git-ignored). It is in-sample by construction and is never quoted as evidence; no operational performance metric is reported.

## Reported next to the decision, not deciding

- The Aug-Oct sensitivity analysis selects `stratified_rate_benchmark` as well. That window was chosen after the November and December volume drop was seen, so this is not independent confirmation.
- The volume diagnostic flags 17 state-months below 0.8 of their Aug-Oct average.
- The local 18,005-series classical benchmark is recorded in `assets/final_model/classical_benchmark_18005.{json,md}`. Its strongest course-official candidate is `AGTabularWeighted::temporal_full::LightGBM_r42`, but that benchmark is model-discovery evidence rather than the Artifact 8 production decision: it does not replace the pre-registered out-of-time lock, operational scoring path, operational rate table, or dashboard prediction-base contract.

## Limitations

- The target is a claims-based utilization proxy, not a count of patients.
- November and December 2025 look partly incomplete: the all-states claim volume is 0.787 and 0.6521 of the Aug-Oct average. They stay in the registered decision and in the operational fit; the Aug-Oct sensitivity analysis, which was chosen after that drop was seen, selects the same model and is not independent confirmation.
- One year of one source (ANS TISS): no stable seasonal law is claimed, and nothing beyond the North Region or beyond December 2025.
- No tuned or automatic challenger beat the transparent rate table, so the estimate is a lookup of observed rates by state, service, age bucket and sex.
- The 18,005-series benchmark strengthens the next-challenger discussion, but it does not yet supply a committed production scorer or decision record that can replace the current Artifact 8 model in this delivery.

## Reproduce

`pixi run build-final-decision` reads the lock and the frozen Artifact 7 files and rescores nothing; the lock itself was written once by `pixi run evaluate-out-of-time`.

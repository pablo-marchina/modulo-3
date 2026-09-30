# Classical benchmark evidence on 18,005 series

This artifact records the useful local benchmark evidence for the final Artifact 8 delivery. It is intentionally lightweight: it keeps the manifest-level results and excludes model binaries, zipped benchmark folders and generated dumps.

## Scope

- Experiment: `V3_PROMOTED_FULL_BENCHMARK`.
- Input universe: 18,005 series.
- Evaluation months: January to December 2025.
- Predictions expected per model: 216,060.
- Prediction rows loaded in the analysis: 1,944,540.
- Recorded failures: 0.

The benchmark is model-discovery evidence. It is not a replacement for the pre-registered Artifact 8 production decision unless a candidate also has a complete operational scoring path, a final decision record and a dashboard-ready prediction base.

## Course-official boundary

The course estimator is restricted to the TAPI classical-ML boundary. Under that boundary, the relevant candidates from the local benchmark are:

| Rank | Candidate | Family | WMAE |
|---:|---|---|---:|
| 1 | `AGTabularWeighted::temporal_full::LightGBM_r42` | LightGBM | 0.410529 |
| 2 | `AGTabular::temporal_full::CatBoost_r60` | CatBoost | 0.414037 |
| 3 | `AGClassicalTS::AutoETS` | ETS | 0.415447 |
| 4 | `Baseline::moving_average_3` | Baseline | 0.423770 |
| 5 | `Baseline::last_value` | Baseline | 0.464157 |
| 6 | `AGTabularWeighted::temporal_full::RandomForest_r127` | Random Forest | 0.504503 |
| 7 | `Baseline::seasonal_naive` | Baseline | 0.543854 |

Chronos and TimesFM are useful experimental context for model discovery, but they are not promoted as the course-official estimator because the final delivery is restricted to classical ML.

## Final-delivery interpretation

The strongest TAPI-compliant benchmark candidate in this local evidence is `AGTabularWeighted::temporal_full::LightGBM_r42`. It improves the model-discovery narrative, but it does not replace the production Artifact 8 model in this branch.

The final production model remains `stratified_rate_benchmark` because it is the only candidate that currently has all of the following committed together:

- a pre-registered one-shot out-of-time decision record;
- an operational scoring path in `src/final_model/scoring.py`;
- an operational rate table and prediction-base contract for the dashboard;
- a notebook and documentation path that can be executed and reviewed without model binaries.

This preserves a single production model while still using the 18,005-series benchmark to strengthen the final discussion and identify the next classical challenger to operationalize.

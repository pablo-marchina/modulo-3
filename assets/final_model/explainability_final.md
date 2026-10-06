# Explain how the final model makes its decisions -- July 2025 fit, August-December 2025 out-of-time (#180)

> Companion report to `scripts/build_final_model_explainability.py` (`pixi run explain-final-model`),
> which refits the frozen rate table and writes `explainability_final_202507.json` plus four figures.
> Every number below is copied from that JSON, from the frozen out-of-time lock it reads, or from the
> three committed Artifact 7 explainability files; nothing here is recalculated by hand.
> `pixi run test-explainability` re-checks each table against its source.

**How to read the source marks.** `NEW` marks evidence produced by the Artifact 8 out-of-time test on
August to December 2025 (`out_of_time_lock_2025.json`), surfaced through
`explainability_final_202507.json`. `REUSED` marks Artifact 7 development-fold evidence, read from the
committed Artifact 7 files and not recomputed here. `DESC` marks the Artifact 8 descriptive 2025
seasonality scan (`seasonality_2025.md`), cited for context only and never used by the model.

## 1. Which model this explains, and why

The report explains **`stratified_rate_benchmark`** (`explainability_final_202507.json` ->
`explained_model.selected`): a stratified state x service category x age bucket x sex table of
exposure-weighted mean observed claim rates, applied as a lookup, labelled "the Artifact 8 final
model" (`explained_model.label`). It fits no parameters and needs no machine-learning runtime.

It won on the pre-registered out-of-time decision rule (`explained_model.selection_rule`). The rule
selects a challenger only if it beats the rate table on the pooled primary metric by more than the
margin and wins enough of the five test months. The closest challenger, `automl_champion`
(`explained_model.best_challenger_estimator` = `histgb`), scored **0.6688** pooled against the rate
table's **0.6652** and won **2 of 5** months; the margin is
**0.0407** and **4 of 5** months are required (`decision_summary.*`). `hgb_poisson` also won 2 of 5.
Every one of the six challengers is recorded `qualifies = false`. The lock's reason is
`no challenger beats the rate table by more than the margin and in enough months`
(`decision_summary.reason`).

**The conditional complex-model branch does not apply.** Issue #180 asks for a more complex model's
most important factors only if a more complex model was chosen. The chosen model is the transparent
rate table, not a complex model, so that branch does not apply and no new-test permutation importance
is produced for the selected model. The only complex-model importance shown in this report is the
Artifact 7 Random Forest development evidence, reused as a comparison in section 5.

Fitted-table facts (`fitted_rate_table.*`, `NEW`):

| quantity | value |
|---|---:|
| fitted strata | 360 |
| fallback rate /1,000 | 3.8612 |
| July development rows | 15835 |
| development municipalities | 357 |
| total exposure (beneficiary links) | 1779336 |
| exposure weight sum (5 services) | 8896680 |
| baseline rate /1,000 | 2.4264 |
| fit source sha256 (lf) | `59e75d55ddb24cacc82aba69275f7824ca8003269747310c49635200153e675f` |
| fit hash matches lock | True |

Exposure is one value per (municipality, age bucket, sex) cell, copied into all five service rows
(`fitted_rate_table.source.exposure_grain`), so the two exposure rows differ by grain:
`beneficiary_links` counts each distinct cell once (**1,779,336**), while `exposure_weight_sum` is the
raw five-service row sum (**8,896,680**) that the exposure-weighted metrics weight by.

The table is refit exactly as the out-of-time test fit it (`src/final_model/scoring.py`,
`fit_rate_table` on the July development rows). The fit file's LF-normalized sha256 matches the hash
the lock recorded (`fitted_rate_table.matches_lock_source_hash`), so the explanation provably
describes the scored model.

## 2. Single-factor effects (`NEW`)

Method (`attribute_effects.method`): direct standardization. With the other three attributes held at
the July development exposure mix, `effect(A=v) = sum_o T_(v,o) * W(o) / sum_o W(o)`, where `o` ranges
over the other three attributes, `T` is the fitted table and `W(o)` is that combination's marginal
exposure. A level present in only part of the support is renormalized over the strata it has, with no
imputation. The baseline (`attribute_effects.baseline_rate_per_1000`) is the exposure-weighted mean of
the fitted table, **2.4264 per 1,000**.

Source: `explainability_final_202507.json` -> `attribute_effects.factors.<attribute>.levels[]`
(`effect_rate_per_1000`, `shift`, `ratio`, `n_strata_present`, `renormalized_exposure`).

| attribute | level | standardized rate /1,000 | shift vs baseline | ratio to baseline | strata present | renormalized exposure |
|---|---|---:|---:|---:|---:|---:|
| SG_UF_BENEFICIARIO | AC | 2.0104 | -0.4160 | 0.829 | 50 | 8896665 |
| SG_UF_BENEFICIARIO | AM | 1.5454 | -0.8810 | 0.637 | 55 | 8896680 |
| SG_UF_BENEFICIARIO | AP | 3.6696 | 1.2432 | 1.512 | 50 | 8896665 |
| SG_UF_BENEFICIARIO | PA | 2.9925 | 0.5661 | 1.233 | 55 | 8896680 |
| SG_UF_BENEFICIARIO | RO | 2.5886 | 0.1622 | 1.067 | 50 | 8896665 |
| SG_UF_BENEFICIARIO | RR | 3.9535 | 1.5271 | 1.629 | 50 | 8896665 |
| SG_UF_BENEFICIARIO | TO | 2.5364 | 0.1100 | 1.045 | 50 | 8896665 |
| category | breast_imaging | 11.9376 | 9.5112 | 4.920 | 72 | 8896680 |
| category | biopsy_diagnostic | 0.0343 | -2.3921 | 0.014 | 72 | 8896680 |
| category | radiotherapy | 0.0410 | -2.3854 | 0.017 | 72 | 8896680 |
| category | hormonal_targeted_therapy | 0.1096 | -2.3168 | 0.045 | 72 | 8896680 |
| category | other_procedural | 0.0096 | -2.4169 | 0.004 | 72 | 8896680 |
| age_bucket | <40 | 0.9947 | -1.4317 | 0.410 | 70 | 8896680 |
| age_bucket | 40-49 | 4.8743 | 2.4478 | 2.009 | 70 | 8896680 |
| age_bucket | 50-59 | 5.3563 | 2.9299 | 2.207 | 70 | 8896680 |
| age_bucket | 60-69 | 4.6565 | 2.2301 | 1.919 | 70 | 8896680 |
| age_bucket | 70+ | 2.6303 | 0.2039 | 1.084 | 70 | 8896680 |
| age_bucket | Unknown | 0.0000 | -2.4264 | 0.000 | 10 | 3679865 |
| SEXO | Feminino | 4.5579 | 2.1314 | 1.878 | 175 | 8896665 |
| SEXO | Masculino | 0.1427 | -2.2837 | 0.059 | 185 | 8896680 |

![Standardized rate by attribute level, others held at the July 2025 exposure mix](figures/explainability_final_attribute_effects_202507.png)

*Figure 1 -- Standardized rate per 1,000 for each level of the four attributes, with the 2.4264
baseline as the dashed line (`NEW`).*

Reading the table:

- **Service category separates the most.** `breast_imaging` standardizes to 11.9376 (4.920x the
  baseline); the four non-imaging services sit between 0.0096 and 0.1096, far below it. Once the
  other attributes are held at the mix, the category is the axis that moves the estimate most.
- **Age peaks in the 50s.** `50-59` (5.3563, 2.207x) and `40-49` (4.8743, 2.009x) are the highest
  buckets; `<40` (0.9947, 0.410x) and the sparse `Unknown` bucket (0.0000 over only 10 of the 70
  possible other-key strata) are the lowest.
- **Sex is asymmetric.** `Feminino` standardizes to 4.5579 (1.878x); `Masculino` to 0.1427 (0.059x),
  reflecting the breast-cancer care journey the services cover.
- **State is a second-order axis.** `RR` (3.9535) and `AP` (3.6696) are the highest, `AM` (1.5454) and
  `AC` (2.0104) the lowest, a range narrower than the category or age axes once the other attributes
  are fixed.

`Unknown` is a real level of the fitted table, not an imputation: it is present in 10 of the 70
age-by-other-key strata, over a renormalized exposure of 3,679,865 links, and standardizes to 0
because those strata observed no claims.

## 3. Rate summary by service (`NEW`)

The observed rate is `1000 * sum(claim_count) / sum(exposure)` on the same July development rows the
table was fit on. The standardized rate is the `category` effect from section 2. Because exposure is
one value per (municipality, age bucket, sex) cell shared by the five services, the observed and
standardized rates agree to the precision reported here for every service; both are reported so the
check is visible.

Source: `explainability_final_202507.json` -> `service_rate_summary[]`.

| service | observed rate /1,000 | standardized rate /1,000 | standardized shift | standardized ratio | rows | exposure | strata |
|---|---:|---:|---:|---:|---:|---:|---:|
| breast_imaging | 11.9376 | 11.9376 | 9.5112 | 4.920 | 3167 | 1779336 | 72 |
| biopsy_diagnostic | 0.0343 | 0.0343 | -2.3921 | 0.014 | 3167 | 1779336 | 72 |
| radiotherapy | 0.0410 | 0.0410 | -2.3854 | 0.017 | 3167 | 1779336 | 72 |
| hormonal_targeted_therapy | 0.1096 | 0.1096 | -2.3168 | 0.045 | 3167 | 1779336 | 72 |
| other_procedural | 0.0096 | 0.0096 | -2.4169 | 0.004 | 3167 | 1779336 | 72 |

![Rate by service: observed July development vs standardized effect](figures/explainability_final_rate_by_service_202507.png)

*Figure 2 -- Observed July development rate against the standardized `category` effect, per service,
with the 2.4264 baseline (`NEW`).*

`breast_imaging` alone carries a rate three orders of magnitude above the four other services and
accounts for the whole positive side of the baseline; the summary is the service-level view of the
category row in section 2.

## 4. Out-of-time error by month and by service (`NEW`)

Errors are the selected model's primary metric `exposure_weighted_mae` and secondary metric
`event_count_mae` on all municipalities (`population = "all"`), copied verbatim from the frozen lock
with a `lock:results[i]` pointer for each row (`out_of_time_errors.entries[].source`). The five test
months are August to December 2025, plus the pooled row over all five.

Source: `explainability_final_202507.json` -> `out_of_time_errors.entries[]`, which points into
`out_of_time_lock_2025.json` -> `results[]`.

| month | all-services exposure_weighted_mae | all-services event_count_mae |
|---|---:|---:|
| 2025-08 | 0.4558 | 0.2324 |
| 2025-09 | 0.5373 | 0.2750 |
| 2025-10 | 0.4957 | 0.2547 |
| 2025-11 | 0.7770 | 0.3980 |
| 2025-12 | 1.0586 | 0.5421 |
| pooled | 0.6652 | 0.3405 |

![Out-of-time error by month: rate table vs best challenger](figures/explainability_final_error_by_month_2025.png)

*Figure 3 -- Primary error per test month for the rate table, with the best challenger
(`automl_champion`) overlaid for context (`NEW`).*

| service | pooled exposure_weighted_mae | pooled event_count_mae |
|---|---:|---:|
| breast_imaging | 3.1608 | 1.6182 |
| biopsy_diagnostic | 0.0305 | 0.0156 |
| radiotherapy | 0.0373 | 0.0191 |
| hormonal_targeted_therapy | 0.0826 | 0.0423 |
| other_procedural | 0.0147 | 0.0075 |

![Out-of-time error by service: rate table vs best challenger, pooled](figures/explainability_final_error_by_service_2025.png)

*Figure 4 -- Pooled primary error per service for the rate table against the best challenger
(`NEW`).*

The pooled error is 0.6652 events per 1,000 links, and it rises overall from 0.4558 in 2025-08 to
1.0586 in 2025-12, with a dip in 2025-10 (0.4957, below 2025-09's 0.5373). November and December are
the two weakest months, consistent with the year-end dip in breast-imaging activity reported in
`seasonality_2025.md` (2025-11 seasonal index 0.836, 2025-12 index 0.689, the two months holding
74.5% of the breast-imaging X2; cause not identified in `seasonality_2025.md`). Both the rate table
and the challenger degrade there. The two models are close: `automl_champion` wins August (0.4533 vs
0.4558) and November (0.7753 vs 0.7770), while the rate table wins September, October and December,
so the rate table keeps the pooled lead (0.6652 vs 0.6688). The error is concentrated in
`breast_imaging` (3.1608 pooled), the one service whose observed rate is not near zero; the four rare
services average well under 0.1, where predicting close to zero is already accurate. The per-service
figures and the challenger overlay in figures 3 and 4 are drawn from the lock's raw `results[]`, and
the verifier re-checks that those raw rows equal the extracted `out_of_time_errors` and
`challenger_out_of_time_errors` entries.

## 5. Earlier Artifact 7 explainability: `REUSED`, not recalculated

This section reuses the three committed Artifact 7 files and refits nothing. The ranks are the
reconciled ones (impurity importance, grouped permutation importance, and cross-family ablation), and
the two figures are the committed Artifact 7 figures.

Sources: `assets/model_comparison/results/feature_importance.md` (means and ranks),
`assets/model_comparison/results/explainability_feature_review.md` (reconciled ablation ranks), and
`assets/model_comparison/results/feature_ablation_summary.md` (the mean relative MAE rise per dropped
attribute group).

| attribute | impurity mean | permutation mean | impurity rank | permutation rank | ablation rank min | ablation rank max | mean MAE rise % |
|---|---:|---:|---:|---:|---:|---:|---:|
| category | 0.2796 | 2.6673 | 3 | 1 | 1 | 1 | 220.29 |
| SEXO | 0.3070 | 1.8844 | 2 | 2 | 2 | 2 | 106.23 |
| age_bucket | 0.3653 | 1.4906 | 1 | 3 | 3 | 3 | 67.20 |
| SG_UF_BENEFICIARIO | 0.0481 | 0.0395 | 4 | 4 | 4 | 4 | 8.35 |

![Artifact 7 Random Forest candidate: permutation importance by original attribute](../model_comparison/figures/explainability_feature_importance.png)

*Figure 5 -- REUSED: Artifact 7 Random Forest permutation importance on the development folds,
`assets/model_comparison/figures/explainability_feature_importance.png`.*

![Artifact 7 feature ablation: mean relative MAE rise when an attribute group is dropped](../model_comparison/figures/partner_review_feature_ablation.png)

*Figure 6 -- REUSED: Artifact 7 cross-family feature ablation,
`assets/model_comparison/figures/partner_review_feature_ablation.png`.*

The two out-of-sample views agree on every rank: `category` first, then `SEXO`, then `age_bucket`,
with `SG_UF_BENEFICIARIO` last. Impurity importance is the one view that disagrees, placing
`age_bucket` first; it measures training-error reduction inside the fitted trees, not dependency on
held-out municipalities. The five candidate families drop `category` hardest (mean relative MAE rise
220.29%), then `SEXO` (106.23%) and `age_bucket` (67.20%), and `SG_UF_BENEFICIARIO` least (8.35%).

This Artifact 7 block is development-fold evidence about the Random Forest candidate and the other
tuned families. It is not a new-test result and does not describe the rate table; it is reused beside
the new-test evidence only for comparison, and it is never recomputed here.

## 6. Traceability

Every number in this report maps to a file and a key. `NEW` rows are read from this task's JSON and
the lock it reads; `REUSED` rows are read from the committed Artifact 7 files; `DESC` rows are read
from the committed Artifact 8 seasonality report.

| report number(s) | source file | key / column | mark |
|---|---|---|---|
| fitted strata, fallback, rows, municipalities, exposure, baseline, hash | `assets/final_model/explainability_final_202507.json` | `fitted_rate_table.*`, `attribute_effects.baseline_rate_per_1000`, `explained_model.*` | NEW |
| attribute effects (sections 1-2) | `assets/final_model/explainability_final_202507.json` | `attribute_effects.factors.<attribute>.levels[]` | NEW |
| service rate summary (section 3) | `assets/final_model/explainability_final_202507.json` | `service_rate_summary[]` | NEW |
| errors by month and service (section 4) | `assets/final_model/explainability_final_202507.json` | `out_of_time_errors.entries[]`, `challenger_out_of_time_errors.entries[]` | NEW |
| frozen error values behind section 4 | `assets/final_model/out_of_time_lock_2025.json` | `results[]`, one row per `entries[].source` in each block | NEW |
| decision summary and challengers (section 1) | `assets/final_model/explainability_final_202507.json` | `decision_summary.*` | NEW |
| challenger estimator `histgb` (section 1) | `assets/final_model/explainability_final_202507.json` | `explained_model.best_challenger_estimator` | NEW |
| year-end breast-imaging dip (section 4) | `assets/final_model/seasonality_2025.md` | section 3 seasonal indexes 0.836 / 0.689 and the 74.5% X2 share | DESC |
| impurity and permutation means and ranks (section 5) | `assets/model_comparison/results/feature_importance.md` | `impurity_mean`, `permutation_mean`, `impurity_rank`, `permutation_rank` | REUSED |
| ablation ranks (section 5) | `assets/model_comparison/results/explainability_feature_review.md` | `ablation_rank_min`, `ablation_rank_max` | REUSED |
| mean MAE rise % (section 5) | `assets/model_comparison/results/feature_ablation_summary.md` | mean of `pct_change_mae` per `dropped_group` | REUSED |

## 7. Out of scope

- **No recalculation of earlier explainability.** The Artifact 7 impurity, permutation and ablation
  evidence of section 5 is reused as committed; no notebook, model or fold is re-run for it.
- **No re-test on the final held-out data.** The sealed municipality holdout is not scored, read or
  resampled here. The August to December 2025 months in section 4 are the new out-of-time test, which
  is a different scope from the sealed holdout.
- **No re-selection and no refit of the challengers.** The selected model is the frozen rate table;
  section 1 only reads the frozen decision, and the rate table itself is refit solely to reproduce
  the scored model and checked against the lock's source hash.

## 8. Regeneration

```bash
pixi run explain-final-model   # rewrites explainability_final_202507.json and the four NEW figures
pixi run test-explainability   # re-checks this report against the JSON, the lock and the Artifact 7 files
```

The JSON and the four `NEW` figures are written by `pixi run explain-final-model`. This report is
checked, not rewritten, by the verifier.

**Lock provenance.** The frozen out-of-time lock this report reads is the official one produced by
the single authorized out-of-time run in merge request !191 (`out_of_time_lock_2025.json`, created
2026-10-05T22:31:26Z on commit `4e73a0d`). This merge request does not carry a lock: the file is
left untracked so the committed artifacts trace to that one run instead of a duplicate. The
verifier (`pixi run test-explainability`) reads the lock from the working tree, so the lock must be
present locally to run the check.

# Artifact 7: Final Rubric and Submission QA Report

Audited state: `develop` at commit `73e337a` (Thursday, September 24, 2026).
Method: the instructor's own procedure (notebook JSON inspection, number tracing, citation regex, repository hygiene), run through the QA harness and confirmed by hand where the harness could be wrong.
Scope: this report reads the artifacts and changes none of them. Every verdict below refers to the audited commit, not to work still in open merge requests.

## 1. What this audit does not yet see

Four merge requests were open when the audit ran. Their content is not on `develop`, so none of it counts toward a verdict until it merges.

| MR | Content | Owner | Effect on this report |
|---|---|---|---|
| !130 | Final Section 4.4 | Anna | Expected to close most of Criterion 1 and the documentation half of Criterion 2a (checked against its branch, see Section 5) |
| !129 | Development evidence visuals | Oscar | Not audited |
| !127 | Sealed municipality holdout, evaluated once | Matheus | Not audited; the holdout result is not yet on `develop` |
| !120 | QA harness used by this audit | Leonardo | The harness runs from its branch until merged (see Section 7) |

## 2. Evidence map, criterion by criterion

Notebook references are cell indices in `notebooks/7_model_comparison.ipynb` (0-based, as stored in the JSON). Document references are line numbers in `documents/documentation.md`.

| Criterion | Points | Notebook evidence | Section 4.4 evidence | Verdict today |
|---|---|---|---|---|
| 1. Metric selection and justification | 3 | Cell 6 (metric hierarchy); cell 20 (evaluation interface); cell 22 computes Poisson deviance on the real V2 data | Lines 963 to 981 justify MAE, RMSE and R² for the V1 table of 143 strata. The 4.4.1 heading (line 993) is followed directly by 4.4.2 (line 995), with no V2 justification. Poisson deviance is never named. | Partial |
| 2a. At least three models with metrics | 3 (shared) | Benchmark: cells 21 and 22. Poisson Regression: cells 33 to 36. Gradient family: cells 37 and 38. Random Forest: cells 39 to 43. Decision Tree: cells 58 to 61. Final comparison: cells 63 and 64. | 4.4.3 has content (lines 999 to 1019); 4.4.2 (lines 995 to 998) and 4.4.4 (lines 1020 to 1023) are headings with almost no text | Partial: notebook met, documentation thin |
| 2a. Explainability | (shared) | Random Forest impurity and permutation importance: cells 49 to 52. Feature ablation: cells 54 to 57. | 4.4.5 spans lines 1024 to 1027 only | Partial: notebook met, documentation thin |
| 2b. Hyperparameter optimization with a named algorithm | 2 | Grouped framework with `ParameterGrid` and `GroupKFold`: cells 23 to 32. Per-model searches: cells 34, 40 and 61. | 4.4.6 (lines 1028 to 1046) names grid search and shows the searched configurations | Met, with one stale caption (line 1043, see Section 3) |
| 2c. Clarity and text-code integration | 2 | Every section opens with markdown, except that cells 40 to 43 run four code cells in a row; cell 43 freezes the Random Forest configuration with no markdown before it. Execution counts are not sequential (Section 3). | 4.4.7 heading at line 1047 with no text before 4.5 at line 1049 | Partial |

## 3. Deduction checks

| Check | Result | Location |
|---|---|---|
| Placeholders | Notebook clean. Section 4.4 has near-empty subsections 4.4.1, 4.4.2, 4.4.4, 4.4.5 and 4.4.7. | documentation.md lines 993 to 1049 |
| Sequential execution | Fail. Counts run 1 to 24, then 23 and 24 again, then 25 to 29: the ablation cells were executed in a different session from the explainability cells. | Cells 50 and 52 carry 23 and 24; cells 55 and 56 carry 23 and 24 again |
| Error outputs | Pass: none | Notebook 7 |
| Stale V1 claims in 4.4 | Fail. The opening of 4.4 argues from the V1 table (143 strata, a 21-row validation split, `demand_rate`). The caption at line 1043 describes three candidate families and a `LinearRegression` baseline; the notebook fits five families and a Poisson GLM. | Lines 963 to 981; line 1043 |
| Stale V1 names in the notebook | To confirm with the owner. `demand_rate` appears in the modeling and tuning interfaces (cells 18 and 24) although the V2 target is `rate_per_1000`. `SG_UF` is the V2 beneficiary-state feature and is not stale. | Cells 18 and 24 |
| Numbers without a printed output | 20.3% (line 979) has no printed source; the notebook prints 4,045 (cells 22, 30, 34 and others) but not the share. 0.0225 and 1.2367 (line 973) trace to notebook 6, not to notebook 7. | Lines 973 and 979 |
| Citation markers resolve | Pass: 8 of 8 | documentation.md |
| Citation order | Fail: references [36] to [39] first appear out of numeric sequence | documentation.md |
| Named methods without a reference | Fail: Cochran's rule and permutation importance are named in the prose with no numbered reference | Hypotheses paragraphs; 4.4.4 area |
| GitLab issue numbers in prose | Fail | Lines 907, 942 (three markers), 957, 1003 and 1045 |
| Repeated bolded paragraph openers | Fail: 7 paragraphs | Including lines 863 to 875 and 965 to 981 |
| Em dashes | Document passes. Notebook markdown headings use them. | Notebook cells 0, 10 and 44 |
| Private identifiers in tracked files | Fail: public `docs.google.com` link | documentation.md line 318 |
| Partner Drive link in notebook 1 | Not matched by the harness pattern; the instructor listed it as the highest-priority carry-over and it needs a manual check | `notebooks/1_data_download.ipynb` |

## 4. Status of the three open Artifact 6 writing items

These carry a pending 0.3 deduction into the Sprint 4 grade if left uncorrected.

1. GitLab issue numbers in the analytical prose: **open.** Still present at lines 907, 942 and 957 in 4.3, and now also at lines 1003 and 1045 in 4.4.
2. Cochran's rule named without a reference: **open.**
3. Repetitive bolded paragraph openers: **open.** Seven paragraphs still follow the pattern.

## 5. What !130 changes, checked against its branch

Read from `origin/docs(#143)/complete-section-4.4` without merging.

It closes the V2 metric justification: exposure-weighted MAE as the primary metric, event-count MAE and Poisson deviance as secondary (its lines 989 to 992). It fills the benchmark and Poisson challenger (its lines 998 to 1002), the tree and gradient-boosting subsections, and explainability with the ablation table and figure (its lines 1033 to 1055).

It does not close, and in one case worsens, three items. The V1 opening of 4.4 is still present (its lines 963 to 973). New issue numbers enter the 4.4 prose inside references to notebook sections, "(#145)", "(#152)" and "(#150)" (its lines 1000, 1002 and 1010). Those section names also do not match the notebook, whose headings carry no issue numbers ("Validation against the real V2 dataset", "Poisson Regression candidate", "Random Forest candidate tuning"). All issue numbers in 4.3 remain.

## 6. Blocking gaps, ordered by points at risk

| # | Gap | Points at risk | Artifact | Owner |
|---|---|---|---|---|
| 1 | No V2 metric justification on `develop`; Poisson deviance never named | Up to 3.0 (Criterion 1) | Section 4.4 | Anna, by merging !130 |
| 2 | Model and explainability subsections thin on `develop` | Up to 3.0 (Criterion 2a, documentation half) | Section 4.4 | Anna, by merging !130 |
| 3 | Writing deduction: issue numbers (including the new ones in !130), Cochran, bold openers, citation order, uncited permutation importance | 0.3 already carried, cap 3.0 | Section 4.3 and 4.4 | Maria Clara (final editorial and Vancouver pass); Anna for the references added in !130 |
| 4 | Notebook 7 not executed top to bottom in one session | Up to 2.0 (Criterion 2c), and every notebook-backed item under the instructor's rule | Notebook 7 | Pablo (final Colab assembly) |
| 5 | Four code cells without markdown (cells 40 to 43); 4.4.7 empty | Up to 2.0 (Criterion 2c) | Notebook 7 and Section 4.4 | Matheus for cells 40 to 43; Anna for 4.4.7 |
| 6 | V1 argument and stale caption inside 4.4; 20.3% with no printed source | Writing deduction and traceability | Section 4.4 | Anna |
| 7 | Public `docs.google.com` link at line 318; partner Drive link in notebook 1 to verify | Hygiene, the instructor's highest-priority carry-over | documentation.md; notebook 1 | Maria Clara for line 318; Pablo for notebook 1 |

The fix for gap 4 is one clean run of notebook 7 in the pixi environment, committed with its outputs, and it must happen after every other notebook change has merged, or it will break again.

## 7. How to reproduce this audit

```bash
git checkout 73e337a
git checkout "origin/feat(#147)/build-artifact-7-automated-qa-harness" -- src/qa/
python3 src/qa/artifact7_qa.py
```

The second line is only needed until !120 merges. Adding `--execute` re-runs the notebook the way the instructor does and requires `pixi install` first. After the open merge requests land, the same command re-runs the audit on the new `develop`.

## 8. Known limits of the harness in this run

Four harness results were corrected by hand before entering the report, and the configuration should be updated in the harness so they do not recur. It reads "R2" literally and misses "R²". It counts the section numbers 4.3 and 4.4 as untraced values. It lists `SG_UF` as V1 vocabulary, although it is a V2 feature. It looks for result tables in `results/`, while the project writes them to `assets/model_comparison/results/`, so the schema check was skipped.

## Appendix: harness output at `73e337a`

```text
Artifact 7 QA harness
notebook:   notebooks/7_model_comparison.ipynb (found)
document:   documents/documentation.md (found)
note:       section 4.4 is still the template placeholder

Criterion 1 - metric selection and justification (3 pts)
  FAIL metrics_declared              metrics used in the notebook but absent from section 4.4
       Poisson deviance
       R2
  PASS primary_metric_agrees         'exposure-weighted MAE' named in both

Criterion 2a - three models, metrics and explainability (3 pts)
  PASS three_models_fitted           Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, Gradient Boosting
  PASS models_documented             every fitted model is named in section 4.4
  PASS explainability_present        feature_importances_, permutation_importance
  PASS fold_dispersion_reported      fold variability is reported

Criterion 2b - hyperparameter optimization (2 pts)
  PASS search_method_named           notebook: ParameterGrid, section: grid search
  PASS search_space_visible          best_config

Criterion 2c - clarity and text-code integration (2 pts)
  FAIL markdown_around_model_cells   cell 43: no markdown before

Deduction - writing quality, AI use and Vancouver citations (up to 3.0 pts)
  PASS citations_resolve             8 markers all resolve
  FAIL citation_order                [36] [37] [38] [39]
  FAIL no_issue_numbers              line 907: (#114); line 942: (#107) (#92) (#112); line 957: (#114); line 1003: (#150); line 1045: (#150)
  FAIL named_methods_cited           Cochran; permutation importance
  FAIL no_repeated_bold_openers      7 paragraphs open with a bolded mini-heading
  PASS no_em_dashes                  no em dashes
  PASS no_ai_phrases                 no stock AI phrasing found

Execution and portability
  PASS no_error_outputs              no error cells
  PASS outputs_present               31 executed cells
  FAIL execution_counts_sequential   the notebook was not run top to bottom in one clean session
  PASS no_absolute_paths             paths are portable
  PASS no_placeholders               no placeholders
  SKIP clean_run                     pass --execute to re-run the notebook

Traceability
  FAIL numbers_traced_to_outputs     0.0225, 1.2367, 20.3, 4.3, 4.4

Frozen V2 decisions
  FAIL no_stale_v1_claims            notebook: demand_rate, SG_UF, 70/15/15, LinearRegression
                                     section 4.4: demand_rate, SG_UF, LinearRegression

Repository hygiene
  FAIL no_private_urls               documents/documentation.md:318 docs.google.com
  PASS no_tracked_data_archives      no tracked data archives
  PASS no_ai_session_files           no AI session files

Result schema
  SKIP result_tables_schema          results/ does not exist yet

16 passed, 10 failed, 2 skipped
```

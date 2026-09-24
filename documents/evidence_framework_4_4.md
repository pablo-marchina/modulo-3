# Section 4.4 Evidence Framework & Terminology (Source of Truth)

> Purpose: single reference for what counts as "done" in §4.4. Definitions are frozen here and referenced (not redefined) everywhere else, including `documentation.md` §4.4. Notebook evidence is located by section heading in `notebooks/6_modeling.ipynb` (never by cell number, which shifts as cells are added); paragraph references stay as placeholders until the §4.4 prose exists.

---

## 1. Frozen Terminology

These five definitions are canonical. Any other section that uses these terms must link back here rather than restate or reword them. `Utilization proxy` and `exposure` are confirmed against the canonical V2 modeling table in `notebooks/2_data_pipeline.ipynb`, and `model selection` against `notebooks/7_model_comparison.ipynb`; `valid zeros` is not frozen yet (see the open decision below).

| Term | Canonical Definition |
|---|---|
| **Utilization proxy** | `claim_count`: the number of distinct `ID_EVENTO_ATENCAO_SAUDE` values (health-care events, not line items of the ANS detail table) observed in a cell of the canonical V2 modeling grain (`CD_MUNICIPIO_BENEFICIARIO × category × age_bucket × SEXO`, with the beneficiary state `SG_UF_BENEFICIARIO` carried alongside each municipality). The grain is built from beneficiary exposure first, so a cell with active beneficiaries and no observed event stays in the table with `claim_count = 0`. It is an event-based claims measure, not a count of unique patients, and it is an observable proxy with no externally verified ground truth. Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset". |
| **Exposure** | `QT_BENEFICIARIO_ATIVO`: active beneficiary links, summed across operators and plans to the demographic cell `CD_MUNICIPIO_BENEFICIARIO × age_bucket × SEXO`; only cells with a positive sum enter the modeling domain. It is a beneficiary count, not beneficiary-months, because the data covers a single reference month (July 2025). It normalizes the proxy into the V2 regression target: `rate_per_1000 = claim_count / QT_BENEFICIARIO_ATIVO × 1000`, i.e. claim events per 1,000 active beneficiaries. The same exposure value is reused across the five modeled service categories of a demographic cell, and it is the `sample_weight` of every fit and every metric in `7_model_comparison.ipynb`. Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset". |
| **Valid zeros** | **Not frozen, team decision pending.** Working definition: a stratum where beneficiaries exist and the utilization proxy is genuinely zero (no demand occurred), as opposed to a zero caused by missing, unreported, or suppressed ANS data. The pipeline does not currently retain these rows; see "Open decision: valid zeros" below. |
| **Model selection** | The comparison, within §4.4 only, of one transparent production benchmark and five tuned ML challengers under the evaluation metrics fixed in §4.4.1, using the same V2 target, domain, and municipality-grouped folds for every row. The benchmark is the stratified-rate benchmark (`notebooks/evaluation_benchmark.py`): an exposure-weighted mean rate per state × category × age bucket × sex, with no fitting and no hyperparameters. The challengers are Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, and Gradient Boosting, each an algorithm plus a hyperparameter configuration selected by municipality-grouped validation. §4.4 names, on development evidence, the *selected tuned candidate* (the best challenger) and the *recommended MVP estimator* (the model proposed for deployment), which need not be the same model; §4.5 confirms the recommendation on the sealed holdout and ties it to the business case. Corrected from an earlier draft that named Poisson Regression as the benchmark, to match the unified comparison (#158), which scores Poisson as a candidate and the stratified-rate model as the benchmark. Updated from the earlier three-model (Regression, Decision Tree, Random Forest) V1 roster once the V2 grouped hyperparameter-tuning framework (#140) confirmed the actual candidate set; see `notebooks/7_model_comparison.ipynb`, sections "Hyperparameter-tuning interface" and "Unified development model comparison". |
| **Partner-facing limitations** | Limitations of the model/approach that are meaningful and communicable to Daiichi Sankyo (a non-technical business audience), e.g., regional data granularity, proxy accuracy, generalizability, as distinct from purely technical/internal limitations discussed elsewhere. |

**Action item before this is truly frozen:** record the `valid zeros` decision below, and re-check `partner-facing limitations` against the team's draft notes.

### Open decision: valid zeros

The draft definition says zeros must not be dropped, but the pipeline drops them. `training_table` is built by a left join that starts from the observed claim strata (`claim_counts`), and the notebook asserts `claim_count > 0` for every row, so a stratum with beneficiaries and zero claim events never gets a row.

| Quantity | Value |
|---|---|
| Possible strata (7 states × 5 categories × 5 age buckets × 2 sexes) | 350 |
| Strata in `training_table` (observed claim strata) | 143 |
| Strata missing from `training_table` | 207 (59.1% of the grid) |

All 70 demographic cells (7 × 5 × 2) have a denominator row, so the 207 missing strata are cells with an exposure figure and no observed claim event.

The team has to decide which reading holds and record it here:

- **Real zero demand.** The 207 strata are valid zeros. The training table would have to be rebuilt from the full 350-stratum grid with `demand_rate = 0` for the missing rows, which changes the split, every metric, and every number already quoted in §4.3 and §4.4.
- **Unreported or unobservable.** The 207 strata are missing data, not zeros. They stay out of training, `valid zeros` is redefined as "zeros are never observed in this table", and the limitation is documented: the model is trained only on strata with at least one claim event and does not estimate demand for the rest.

| Field | Entry |
|---|---|
| Decision | **Pending** (not decided yet) |
| Decided by / date | TBD |
| Rationale | TBD |

Until this is filled in, §4.4 must describe the training table as "observed claim strata only (143 of 350)" and must not state that zeros were retained.

---

## 2. Section 4.4 Skeleton

The seven subsections do not map 1:1 to the four rubric criteria: several subsections serve more than one criterion, and criterion 2c spans almost all of them. The forward map is the table in §3; the reverse map below lets coverage be checked from either side.

- 4.4.1 Evaluation Metric Selection & Justification
- 4.4.2 Transparent Production Benchmark ([#140](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/140))
- 4.4.3 Tuned ML Challengers: Tree-Based Models ([#140](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/140))
- 4.4.4 Tuned ML Challengers: Gradient-Boosting Models ([#140](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/140))
- 4.4.5 Model Explainability
- 4.4.6 Hyperparameter Optimization Summary
- 4.4.7 Comparison Discussion & Text–Code Integration

**Renamed from the V1 skeleton (#142).** 4.4.2–4.4.4 previously named the three V1 baselines one per subsection (Regression Baseline [#93](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/93), Decision Tree Baseline [#111](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/111), Random Forest Candidate [#114](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/114)). The V2 grouped hyperparameter-tuning framework ([#140](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/140)) replaced that three-model roster with five candidates built and tuned together in one notebook section, so the subsections were regrouped by role (the one benchmark with the Poisson challenger, then the tree-based and boosting challengers by model family) instead of one candidate per subsection. The old issue links are kept in this paragraph for traceability; #140 is the current source for all five candidates.

**Explainability decision.** Explainability lives in §4.4.5. Rubric criterion 2a requires it alongside the candidate models, which makes it §4.4 evidence, and the frozen artifacts are the feature-group ablation across all five challengers ("Feature-ablation study") and the Poisson challenger's coefficient readout ("Result and interpretation (#152)"). The impurity-importance table pre-registered in "Explainability interface" was not produced, and §4.4.5 says so. §4.5 keeps only a short cross-reference to §4.4.5 (and any business-facing reading tied to the §4.1 personas); it does not repeat or redo the analysis.

### Reverse map: subsection → criteria

| Subsection | Criteria it serves | Status |
|---|---|---|
| 4.4.1 Evaluation Metric Selection & Justification | 1 | ☑ Done |
| 4.4.2 Transparent Production Benchmark | 2a, 2c | ☑ Done |
| 4.4.3 Tuned ML Challengers: Tree-Based Models | 2a, 2c | ☑ Done |
| 4.4.4 Tuned ML Challengers: Gradient-Boosting Models | 2a, 2c | ☑ Done |
| 4.4.5 Model Explainability | 2a, 2c | ☑ Done |
| 4.4.6 Hyperparameter Optimization Summary | 2b, 2c | ☑ Done |
| 4.4.7 Comparison Discussion & Text–Code Integration | 2c | ☑ Done |

Coverage check: every subsection serves at least one criterion (no orphaned subsection), and every criterion (1, 2a, 2b, 2c) appears in at least one row above (no criterion without a home).

---

## 3. Criterion → Evidence Map

Notebook references are section headings in `notebooks/7_model_comparison.ipynb` (V2 candidates, tuning, and explainability interfaces) and, for criterion 1, the shared V2 evaluation module `notebooks/evaluation_benchmark.py` (`METRIC_HIERARCHY`).

| # | Grading Criterion | Points | Evidence Required | Notebook Section Ref | Doc Paragraph Ref | Status |
|---|---|---|---|---|---|---|
| 1 | Metric selection is justified based on what matters for the problem | 3 | Written justification explicitly tying metric choice(s) to the demand-prediction problem (e.g., why MAE/RMSE/R² over alternatives) | `METRIC_HIERARCHY` (`evaluation_benchmark.py`); "5. Metric hierarchy" (`7_model_comparison.ipynb`) | §4.4(a) for the V1 set; §4.4.1 for the V2 hierarchy | ☑ Done |
| 2a | ≥3 candidate models presented with metrics; ≥1 supervised model has explainability | 3 | Table/output of the benchmark and all 5 challengers' metrics side by side + an explainability artifact for at least one supervised model | Models named: "Hyperparameter-tuning interface" (`7_model_comparison.ipynb`). Metrics table: "Unified development model comparison" (`7_model_comparison.ipynb`; `unified_development_model_comparison_202507.md`). Explainability: "Feature-ablation study" and "Result and interpretation (#152)" (`7_model_comparison.ipynb`) | §4.4.2–4.4.4 (models), §4.4.5 (ablation table + figure, Poisson coefficients), §4.4.7 (comparison table) | ☑ Done |
| 2b | Models optimized via a hyperparameter search algorithm (Grid/Random Search, etc.) | 2 | Code cell showing the search setup (param grid, CV, best params) for each of the 5 models | "Hyperparameter-tuning interface" and "The grouped tuning runner" (`7_model_comparison.ipynb`), plus "Poisson Regression candidate (#152)" for the widened Poisson grid: all five challenger families are searched by the same municipality-grouped procedure | §4.4.6, procedure and summary table with best params per family | ☑ Done |
| 2c | Clarity of text + integration between text and Colab code | 2 | Each model's write-up in the doc directly references its corresponding notebook section/output (no orphaned prose, no unreferenced code) | n/a, cross-check only | §4.4.1–4.4.7, inline notebook-section references | ☑ Done |

**Source:** [TBD: rubric name, version, and link]. The rubric is not stored in this repository, so this table cannot yet be checked for completeness. Once the source is cited, confirm that every rubric line maps to a row here and that the point values (3 + 3 + 2 + 2 = 10) match the rubric's total.

**2b's earlier open point is resolved.** The criterion read "for each of the 3 models" against a V1 roster where the Regression baseline (plain `LinearRegression`) had no tunable hyperparameters. In V2, all five candidates are tuned challengers and all go through the same grouped search procedure, so no candidate is exempt from 2b. The stratified-rate benchmark is the reference the candidates are measured against, not a candidate, and has no hyperparameters to search.

**Fill-in rule:** replace every `TBD` with the actual notebook section heading or document paragraph once that evidence exists. No criterion ships without a concrete pointer, "somewhere in the notebook" doesn't satisfy Acceptance Criteria. If a notebook heading is renamed, update it here. Set Status to `☑ Done` only when both the notebook evidence and the §4.4 prose exist.

---

## 4. Notes for Reviewers

- If a term above needs a different definition once the actual data/pipeline is confirmed, edit it here only, don't redefine it inline in §4.4.1–4.4.7.
- `documentation.md` §4.4 points to this file; the definitions and the criterion map live here, not there.
- This document does not contain the evidence itself (per ticket scope), only the map of what's required and where it will live.

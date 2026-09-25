# Section 4.4 Evidence Framework & Terminology (Source of Truth)

> Purpose: single reference for what counts as "done" in §4.4. Definitions are frozen here and referenced (not redefined) everywhere else, including `documentation.md` §4.4. Notebook evidence is located by section heading in `notebooks/6_modeling.ipynb` (never by cell number, which shifts as cells are added); paragraph references stay as placeholders until the §4.4 prose exists.

---

## 1. Frozen Terminology

These five definitions are canonical. Any other section that uses these terms must link back here rather than restate or reword them. `Utilization proxy`, `exposure`, and `valid zeros` are confirmed against the canonical V2 modeling table in `notebooks/2_data_pipeline.ipynb`, and `model selection` against `notebooks/7_model_comparison.ipynb`.

| Term | Canonical Definition |
|---|---|
| **Utilization proxy** | `claim_count`: the number of distinct `ID_EVENTO_ATENCAO_SAUDE` values (health-care events, not line items of the ANS detail table) observed in a cell of the canonical V2 modeling grain (`CD_MUNICIPIO_BENEFICIARIO × category × age_bucket × SEXO`, with the beneficiary state `SG_UF_BENEFICIARIO` carried alongside each municipality). The grain is built from beneficiary exposure first, so a cell with active beneficiaries and no observed event stays in the table with `claim_count = 0`. It is an event-based claims measure, not a count of unique patients, and it is an observable proxy with no externally verified ground truth. Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset". |
| **Exposure** | `QT_BENEFICIARIO_ATIVO`: active beneficiary links, summed across operators and plans to the demographic cell `CD_MUNICIPIO_BENEFICIARIO × age_bucket × SEXO`; only cells with a positive sum enter the modeling domain. It is a beneficiary count, not beneficiary-months, because the data covers a single reference month (July 2025). It normalizes the proxy into the V2 regression target: `rate_per_1000 = claim_count / QT_BENEFICIARIO_ATIVO × 1000`, i.e. claim events per 1,000 active beneficiaries. The same exposure value is reused across the five modeled service categories of a demographic cell, and it is the `sample_weight` of every fit and every metric in `7_model_comparison.ipynb`. Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset". |
| **Valid zeros** | A cell of the canonical V2 modeling grain with positive exposure (`QT_BENEFICIARIO_ATIVO > 0`) and no observed health-care event, kept in the modeling domain with `claim_count = 0` and `rate_per_1000 = 0`. The V2 pipeline starts from beneficiary exposure, crosses every valid municipality × age bucket × sex profile with the modeled service categories, and left-joins the distinct event counts, so these cells are never dropped; the notebook asserts that zero-event rows are present so that positive-only modeling cannot return unnoticed. A valid zero means zero *observed* claim events for that cell in the reference month: claims data cannot separate genuinely absent demand from demand that was never billed, and that reading is stated as a partner-facing limitation. In the rebaselined snapshot, 19,066 of the 19,880 modeling rows (95.9%) are valid zeros (`assets/modeling/manifests/modeling_dataset_v2_202507.expected.json`). Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset". |
| **Model selection** | The comparison, within §4.4 only, of one transparent production benchmark and five tuned ML challengers under the evaluation metrics fixed in §4.4.1, using the same V2 target, domain, and municipality-grouped folds for every row. The benchmark is the stratified-rate benchmark (`notebooks/evaluation_benchmark.py`): an exposure-weighted mean rate per state × category × age bucket × sex, with no fitting and no hyperparameters. The challengers are Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, and Gradient Boosting, each an algorithm plus a hyperparameter configuration selected by municipality-grouped validation. §4.4 names, on development evidence, the *selected tuned candidate* (the best challenger) and the *recommended MVP estimator* (the model proposed for deployment), which need not be the same model; §4.5 confirms the recommendation on the sealed holdout and ties it to the business case. Corrected from an earlier draft that named Poisson Regression as the benchmark, to match the unified comparison (#158), which scores Poisson as a candidate and the stratified-rate model as the benchmark. Updated from the earlier three-model (Regression, Decision Tree, Random Forest) V1 roster once the V2 grouped hyperparameter-tuning framework (#140) confirmed the actual candidate set; see `notebooks/7_model_comparison.ipynb`, sections "Hyperparameter-tuning interface" and "Unified development model comparison". |
| **Partner-facing limitations** | Limitations of the model/approach that are meaningful and communicable to Daiichi Sankyo (a non-technical business audience), e.g., regional data granularity, proxy accuracy, generalizability, as distinct from purely technical/internal limitations discussed elsewhere. |

**Action item before this is truly frozen:** re-check `partner-facing limitations` against the team's draft notes.

### Resolved: valid zeros (V1 → V2)

An earlier version of this file recorded `valid zeros` as a pending decision. That decision described the V1 `training_table` used in §4.3, which was built from the observed claim strata (`claim_counts`) and asserted `claim_count > 0`, so 207 of its 350 possible state × category × age bucket × sex strata (59.1%), all with exposure, had no row and only 143 observed claim strata were modeled.

The canonical V2 modeling table replaced that design and settles the question in favor of keeping the zeros: it is built from beneficiary exposure first, so every cell with positive exposure and no observed event stays in the domain with `claim_count = 0` (see the definition above). Every §4.4 result is computed on this zero-inclusive V2 domain. The V1 description ("observed claim strata only, 143 of 350") applies to §4.3 only and must not be used in §4.4.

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

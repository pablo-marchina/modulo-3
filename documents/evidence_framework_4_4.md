# Section 4.4 Evidence Framework & Terminology (Source of Truth)

> Purpose: single reference for what counts as "done" in §4.4. Definitions are frozen here and referenced (not redefined) everywhere else, including `documentation.md` §4.4. Notebook evidence is located by section heading in `notebooks/7_model_comparison.ipynb` (never by cell number, which shifts as cells are added).

---

## 1. Frozen Terminology

These five definitions are canonical. Any other section that uses these terms must link back here rather than restate or reword them. `Utilization proxy`, `exposure`, and `valid zeros` are confirmed against the canonical V2 modeling table in `notebooks/2_data_pipeline.ipynb`, and `model selection` against `notebooks/7_model_comparison.ipynb`.

| Term | Canonical Definition |
|---|---|
| **Utilization proxy** | `claim_count`: the number of distinct `ID_EVENTO_ATENCAO_SAUDE` values (health-care events, not line items of the ANS detail table) observed in a cell of the canonical V2 modeling grain (`CD_MUNICIPIO_BENEFICIARIO × category × age_bucket × SEXO`, with the beneficiary state `SG_UF_BENEFICIARIO` carried alongside each municipality). The grain is built from beneficiary exposure first, so a cell with active beneficiaries and no observed event stays in the table with `claim_count = 0`. It is an event-based claims measure, not a count of unique patients, and it is an observable proxy with no externally verified ground truth. Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset". |
| **Exposure** | `QT_BENEFICIARIO_ATIVO`: active beneficiary links, summed across operators and plans to the demographic cell `CD_MUNICIPIO_BENEFICIARIO × age_bucket × SEXO`; only cells with a positive sum enter the modeling domain. It is a beneficiary count, not beneficiary-months, because the data covers a single reference month (July 2025). It normalizes the proxy into the V2 regression target: `rate_per_1000 = claim_count / QT_BENEFICIARIO_ATIVO × 1000`, i.e. claim events per 1,000 active beneficiary links. The same exposure value is reused across the five modeled service categories of a demographic cell, and it is the `sample_weight` of every fit and every metric in `7_model_comparison.ipynb`. Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset". |
| **Valid zeros** | A cell of the V2 grain with positive exposure and no observed event, kept in the modeling table with `claim_count = 0` and `rate_per_1000 = 0`. The V2 domain is built from exposure first and events are attached afterward, so every such cell is present, not only cells where an event occurred. A valid zero means zero observed events in the ANS sources for that month; it is not evidence that the beneficiaries had no clinical need, since claims data cannot separate "no demand" from "demand that was never billed". On the accepted snapshot, 19,066 of the 19,880 rows are valid zeros. Source: `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset"; counts printed by `7_model_comparison.ipynb`, section "Dataset fingerprint (accepted V2 lock)". |
| **Model selection** | The comparison, within §4.4 only, of the transparent stratified-rate benchmark and five tuned candidate models (Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, Gradient Boosting) under the metrics fixed in §4.4.1 and the validation protocol fixed in §4.4.2, with the same V2 target, development folds, and encoding for every candidate. Each candidate is an algorithm plus the hyperparameter configuration selected by municipality-grouped validation on development data only. Choosing and justifying the final recommended model is §4.5's job, not §4.4's. Source: `notebooks/7_model_comparison.ipynb`, sections "Hyperparameter-tuning interface" and "Final model comparison". |
| **Partner-facing limitations** | Limitations of the model/approach that are meaningful and communicable to Daiichi Sankyo (a non-technical business audience), e.g., regional data granularity, proxy accuracy, generalizability, as distinct from purely technical/internal limitations discussed elsewhere. |

### Valid zeros decision (V2)

The V1 training table started from observed claim strata, so a stratum with beneficiaries and no claim event never had a row (143 of 350 possible strata). The V2 modeling table resolves that open decision by construction.

| Field | Entry |
|---|---|
| Decision | Zeros are retained as valid zeros: every exposed cell of the V2 grain has a row, with `claim_count = 0` when no event is observed. |
| Where it is implemented | `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset", which builds the domain from beneficiary exposure and attaches events afterward. |
| Rationale | A model trained only on cells where demand occurred has no basis for predicting "none" and tends to over-predict where nothing happens, and its evaluation is never tested on cells whose true answer is zero. |
| Consequence for §4.4 | Most rows are zero, which is why the primary metric is an exposure-weighted MAE and why percentage errors are excluded (§4.4.1). |
| Remaining limitation | A valid zero is zero observed events, not proof of zero need (see the definition above). |

---

## 2. Section 4.4 Skeleton

The seven subsections do not map 1:1 to the four rubric criteria: several subsections serve more than one criterion, and criterion 2c spans almost all of them. The forward map is the table in §3; the reverse map below lets coverage be checked from either side.

- 4.4.1 Evaluation Metrics and Selection Criterion
- 4.4.2 Validation Protocol
- 4.4.3 Candidate Models and the Production Benchmark ([#140](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/140))
- 4.4.4 Tuned ML Challengers: Gradient-Boosting Models ([#140](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/140))
- 4.4.5 Model Explainability
- 4.4.6 Hyperparameter Optimization Summary
- 4.4.7 Comparison Discussion & Text–Code Integration

**Renamed from the V1 skeleton (#142).** 4.4.2–4.4.4 previously named the three V1 baselines one per subsection (Regression Baseline [#93](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/93), Decision Tree Baseline [#111](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/111), Random Forest Candidate [#114](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/114)). The V2 grouped hyperparameter-tuning framework ([#140](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/140)) replaced that three-model roster with five candidates built and tuned together in one notebook section, so the subsections were regrouped by role (the one benchmark, then the four challengers split by model family) instead of one candidate per subsection. The old issue links are kept in this paragraph for traceability; #140 is the current source for all five candidates.

**Explainability decision.** Explainability lives in §4.4.5. Rubric criterion 2a requires it alongside the candidate models, which makes it §4.4 evidence, and the artifact (aggregated feature importance for the tree-based challengers, §4.4.3) is already produced by the notebook. §4.5 keeps only a short cross-reference to §4.4.5 (and any business-facing reading tied to the §4.1 personas); it does not repeat or redo the analysis.

### Reverse map: subsection → criteria

| Subsection | Criteria it serves | Status |
|---|---|---|
| 4.4.1 Evaluation Metrics and Selection Criterion | 1 | ☑ Done |
| 4.4.2 Validation Protocol | 1, 2b | ☑ Done |
| 4.4.3 Candidate Models and the Production Benchmark | 2a, 2c | ☑ Done |
| 4.4.4 Tuned ML Challengers: Gradient-Boosting Models | 2a, 2c | ☑ Done |
| 4.4.5 Model Explainability | 2a, 2c | ☑ Done |
| 4.4.6 Hyperparameter Optimization Summary | 2b, 2c | ☑ Done |
| 4.4.7 Comparison Discussion & Text–Code Integration | 2c | ☑ Done |

Coverage check: every subsection serves at least one criterion (no orphaned subsection), and every criterion (1, 2a, 2b, 2c) appears in at least one row above (no criterion without a home).

---

## 3. Criterion → Evidence Map

Notebook references are section headings in `notebooks/7_model_comparison.ipynb`; metric formulas live in the shared module `notebooks/evaluation_benchmark.py`.

| # | Grading Criterion | Points | Evidence Required | Notebook Section Ref | Doc Paragraph Ref | Status |
|---|---|---|---|---|---|---|
| 1 | Metric selection is justified based on what matters for the problem | 3 | Written justification tying the primary metric (out-of-fold exposure-weighted MAE on `rate_per_1000`), the secondary metrics (event-count MAE, Poisson deviance), and the diagnostics to the zero-heavy, exposure-varying demand problem, with formulas, units, and the reason MAPE is excluded; the grouped validation protocol that produces every score | "5. Metric hierarchy" and "4. Grouped validation" (methodology), "Evaluation interface" and "Validation against the real V2 dataset" (`7_model_comparison.ipynb`); `METRIC_DEFINITIONS` in `evaluation_benchmark.py` | §4.4.1 (metrics, all paragraphs), §4.4.2 (validation protocol) | ☑ Done |
| 2a | ≥3 candidate models presented with metrics; ≥1 supervised model has explainability | 3 | Table/output of the benchmark and all 5 challengers' metrics side by side + an explainability artifact for at least one supervised model | Models named: "Hyperparameter-tuning interface" (`7_model_comparison.ipynb`). Metrics table: "Unified development model comparison" (`7_model_comparison.ipynb`; `unified_development_model_comparison_202507.md`). Explainability: "Feature-ablation study" and "Result and interpretation (#152)" (`7_model_comparison.ipynb`) | §4.4.3–4.4.4 (models), §4.4.5 (ablation table + figure, Poisson coefficients), §4.4.7 (comparison table) | ☑ Done |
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

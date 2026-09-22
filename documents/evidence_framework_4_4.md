# Section 4.4 Evidence Framework & Terminology (Source of Truth)

> Purpose: single reference for what counts as "done" in §4.4. Definitions are frozen here and referenced (not redefined) everywhere else, including `documentation.md` §4.4. Notebook evidence is located by section heading in `notebooks/6_modeling.ipynb` (never by cell number, which shifts as cells are added); paragraph references stay as placeholders until the §4.4 prose exists.

---

## 1. Frozen Terminology

These five definitions are canonical. Any other section that uses these terms must link back here rather than restate or reword them. Three are confirmed against `notebooks/6_modeling.ipynb`; `valid zeros` is not frozen yet (see the open decision below).

| Term | Canonical Definition |
|---|---|
| **Utilization proxy** | `claim_count`: the number of distinct `ID_EVENTO_ATENCAO_SAUDE` values (health-care events, not line items of the ANS detail table) observed in a stratum (`SG_UF × category × age_bucket × SEXO`). It is an event-based claims measure, not a count of unique patients, and it is an observable proxy with no externally verified ground truth. Source: `6_modeling.ipynb`, section "Stratified training table". |
| **Exposure** | `QT_BENEFICIARIO_ATIVO`: active beneficiary links, summed to the demographic cell `SG_UF × SEXO × age_bucket`. It is a beneficiary count, not beneficiary-months, because the data covers a single reference month (July 2025). It normalizes the proxy into a rate: `demand_rate = claim_count / QT_BENEFICIARIO_ATIVO × 1000`, i.e. claim events per 1,000 active beneficiaries. The same exposure value is reused across the five service categories of a demographic cell. Source: `6_modeling.ipynb`, section "Stratified training table". |
| **Valid zeros** | **Not frozen, team decision pending.** Working definition: a stratum where beneficiaries exist and the utilization proxy is genuinely zero (no demand occurred), as opposed to a zero caused by missing, unreported, or suppressed ANS data. The pipeline does not currently retain these rows; see "Open decision: valid zeros" below. |
| **Model selection** | The comparison, within §4.4 only, of the three candidate models (Regression, Decision Tree, Random Forest; algorithm plus tuned hyperparameter configuration) under the evaluation metrics fixed in §4.4.1, using the same target, split, and encoding for every candidate. Choosing and justifying the final recommended model is §4.5's job, not §4.4's. |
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
- 4.4.2 Regression Baseline ([#93](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/93))
- 4.4.3 Decision Tree Baseline ([#111](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/111))
- 4.4.4 Random Forest Candidate ([#114](https://git.inteli.edu.br/graduacao/2026-2a/t24/g03/-/issues/114))
- 4.4.5 Model Explainability
- 4.4.6 Hyperparameter Optimization Summary
- 4.4.7 Comparison Discussion & Text–Code Integration

**Explainability decision.** Explainability lives in §4.4.5. Rubric criterion 2a requires it alongside the candidate models, which makes it §4.4 evidence, and the artifact (aggregated Random Forest feature importance) is already produced by the notebook. §4.5 keeps only a short cross-reference to §4.4.5 (and any business-facing reading tied to the §4.1 personas); it does not repeat or redo the analysis.

### Reverse map: subsection → criteria

| Subsection | Criteria it serves | Status |
|---|---|---|
| 4.4.1 Evaluation Metric Selection & Justification | 1 | ☐ Open |
| 4.4.2 Regression Baseline | 2a, 2c | ☐ Open |
| 4.4.3 Decision Tree Baseline | 2a, 2c | ☐ Open |
| 4.4.4 Random Forest Candidate | 2a, 2c | ☐ Open |
| 4.4.5 Model Explainability | 2a, 2c | ☐ Open |
| 4.4.6 Hyperparameter Optimization Summary | 2b, 2c | ☐ Open |
| 4.4.7 Comparison Discussion & Text–Code Integration | 2c | ☐ Open |

Coverage check: every subsection serves at least one criterion (no orphaned subsection), and every criterion (1, 2a, 2b, 2c) appears in at least one row above (no criterion without a home).

---

## 3. Criterion → Evidence Map

Notebook references are section headings in `notebooks/6_modeling.ipynb`.

| # | Grading Criterion | Points | Evidence Required | Notebook Section Ref | Doc Paragraph Ref | Status |
|---|---|---|---|---|---|---|
| 1 | Metric selection is justified based on what matters for the problem | 3 | Written justification explicitly tying metric choice(s) to the demand-prediction problem (e.g., why MAE/RMSE/R² over alternatives) | "Shared metrics module" | §4.4.1, ¶TBD | ☐ Open |
| 2a | ≥3 candidate models presented with metrics; ≥1 supervised model has explainability | 3 | Table/output of all 3 models' metrics side by side + explainability artifact (e.g., feature importance plot, SHAP output) for the explainable model | Metrics: "Full model comparison". Explainability: the feature-importance code cell ("Feature-importance analysis, RF candidate") under "Model comparison: predicted vs. actual on the test set" (no heading of its own yet) | §4.4.2–4.4.5, table + figure | ☐ Open |
| 2b | Models optimized via a hyperparameter search algorithm (Grid/Random Search, etc.) | 2 | Code cell showing the search setup (param grid, CV, best params) for each of the 3 models | Regression: "Regression baseline" (no search, `LinearRegression` has no tunable hyperparameters). Decision Tree: "Decision Tree baseline" (`max_depth` grid). Random Forest: "Random Forest candidate" and "Random Forest hyperparameter selection" | §4.4.6, summary table | ☐ Open |
| 2c | Clarity of text + integration between text and Colab code | 2 | Each model's write-up in the doc directly references its corresponding notebook section/output (no orphaned prose, no unreferenced code) | n/a, cross-check only | §4.4.2–4.4.7, inline notebook-section references | ☐ Open |

**Source:** [TBD: rubric name, version, and link]. The rubric is not stored in this repository, so this table cannot yet be checked for completeness. Once the source is cited, confirm that every rubric line maps to a row here and that the point values (3 + 3 + 2 + 2 = 10) match the rubric's total.

**Open point on 2b:** the criterion is written as "for each of the 3 models", but the Regression baseline has no search. Confirm against the rubric whether it requires all three models or only some, and adjust this row accordingly.

**Fill-in rule:** replace every `TBD` with the actual notebook section heading or document paragraph once that evidence exists. No criterion ships without a concrete pointer, "somewhere in the notebook" doesn't satisfy Acceptance Criteria. If a notebook heading is renamed, update it here. Set Status to `☑ Done` only when both the notebook evidence and the §4.4 prose exist.

---

## 4. Notes for Reviewers

- If a term above needs a different definition once the actual data/pipeline is confirmed, edit it here only, don't redefine it inline in §4.4.1–4.4.7.
- `documentation.md` §4.4 points to this file; the definitions and the criterion map live here, not there.
- This document does not contain the evidence itself (per ticket scope), only the map of what's required and where it will live.

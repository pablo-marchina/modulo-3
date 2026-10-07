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
| **Model selection** | The comparison, within §4.4 only, of the transparent stratified-rate benchmark and five tuned candidate models (Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, Gradient Boosting) under the metrics fixed in §4.4.1 and the validation protocol fixed in §4.4.2, with the same V2 target, development folds, and encoding for every candidate. Each candidate is an algorithm plus the hyperparameter configuration selected by municipality-grouped validation on development data only. The recommended MVP estimator is named in §4.4.7; §4.5 ties that choice to the business case. Source: `notebooks/7_model_comparison.ipynb`, sections "Hyperparameter-tuning interface" and "Final model comparison". |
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

- 4.4.1 Evaluation Metrics and Selection Criterion
- 4.4.2 Validation Protocol
- 4.4.3 Candidate Models
- 4.4.4 Hyperparameter Optimization
- 4.4.5 Comparative Results
- 4.4.6 Model Explainability
- 4.4.7 Interpretation, Limitations and Reproducibility

**Renamed from the V1 skeleton.** The V1 skeleton named the three V1 baselines one per subsection (Regression, Decision Tree, Random Forest). The V2 grouped hyperparameter-tuning framework replaced that roster with the stratified-rate benchmark and five candidates built and tuned together in one notebook section, so the subsections follow the analysis instead: metrics, validation, candidates, optimization, comparative results, explainability, and interpretation.

**Explainability decision.** Explainability lives in §4.4.6, next to the candidate models it explains, and the artifact (Random Forest impurity and permutation importance, §4.4.6) is already produced by the notebook. §4.5 keeps only a short cross-reference to §4.4.6 (and any business-facing reading tied to the §4.1 personas); it does not repeat or redo the analysis.

---

## 3. Notes for Reviewers

- If a term above needs a different definition once the actual data/pipeline is confirmed, edit it here only, don't redefine it inline in §4.4.1–4.4.7.
- `documentation.md` §4.4 points to this file; the definitions live here, not there.
- This document does not contain the evidence itself (per ticket scope), only the definitions and the section skeleton.

# Partner-Feedback Interpretation (#156)

> **Evidence basis.** This document interprets four topics raised in partner feedback against the analyses frozen at the current state of `develop`: Medicina de Grupo, temporal/seasonality handling, the gradient-model comparison, and the project's remaining limitations. No analysis was run, re-run, or extended to produce it. Every figure quoted below is traceable to a committed notebook output or a committed export in `assets/`; the full list is in §5, Evidence Register.
>
> **What this document does not do.** It does not select the final model (that is §4.5's job, per the frozen definition of *model selection* in [evidence_framework_4_4.md](evidence_framework_4_4.md)), it does not change any frozen result, and it does not edit the sections of `documentation.md` that the four topics touch. Where a frozen artifact contradicts another frozen artifact, the contradiction is reported in §4 rather than silently resolved.

---

## 0. How to Read This Document

The acceptance criterion behind this write-up is that a reader can tell a supported finding apart from a proxy indicator or an open constraint. Every claim below therefore carries one of three labels, and each topic closes with an evidence-status table that applies them explicitly.

| Label | Meaning |
|---|---|
| **Supported** | The frozen analyses directly establish the claim, at the grain and on the sample the analysis actually ran on. A supported claim can be quoted to a reviewer or a partner with its numbers attached. |
| **Proxy** | The frozen analyses establish something about an observable stand-in, not about the quantity of real interest. The measurement is real; the inferential step from it to the business question is assumed, not demonstrated. |
| **Unresolved** | The frozen analyses do not settle the question either way, because the data cannot answer it, because a team decision is still pending, or because two frozen artifacts disagree. An unresolved item is not a negative finding; it is an absence of evidence, and it is recorded so that no downstream section treats it as settled. |

A recurring failure mode this labeling is meant to prevent: a statistically significant result on a proxy being reported as if it were a confirmed result on the underlying quantity. Several findings below are significant at very small p-values and still only qualify as **Proxy**, because significance speaks to sampling variability alone and says nothing about whether the measured stand-in tracks the quantity the partner cares about.

---

## 1. Medicina de Grupo and the Vertical-Integration Premise

### 1.1 What the frozen analysis contains

Hypothesis 3 in `notebooks/5_hypotheses.ipynb` [35] tests whether operator modality is associated with how much of a patient's treatment journey an operator's claims capture. Modality (`NM_MODALIDADE`) is used as a literature-informed stand-in for vertical integration [32], because no source available to this project flags an individual operator as vertically integrated. `Medicina De Grupo` maps to "Plausibly integrated," on the basis that the modality is historically associated with owning its own provider network; `Seguradora Especializada Em Saúde` maps to "Not integrated"; and `Cooperativa Médica`, `Autogestão`, and `Filantropia` map to "Mixed / indeterminate."

The test runs at event grain: the 27,162 line items of `breast_cancer_north_202507.csv` aggregate to 25,967 events, and an event counts as screening only when every one of its line items is `screening_imaging`, so the 5 events mixing a screening and a non-screening line are counted as non-screening.

| Modality proxy | Non-screening | Screening | Total | Non-screening share |
|---|---:|---:|---:|---:|
| `Not integrated` | 9 | 1,549 | 1,558 | 0.58% |
| `Mixed / indeterminate` | 291 | 18,328 | 18,619 | 1.56% |
| `Plausibly integrated` (Medicina de Grupo) | 576 | 5,214 | 5,790 | 9.95% |

*Frozen Hypothesis 3 contingency table, reproduced from §4.2.3 of `documentation.md` and `notebooks/5_hypotheses.ipynb` [35]. Chi-square test of independence [28]: chi2 = 992.41, 2 degrees of freedom, p = 3.17 x 10^-216, N = 25,967 events, Cramér's V [29] = 0.195.*

![Non-screening claim share by vertical-integration proxy](../assets/hypotheses/03_modality_x_category_h3.png)

### 1.2 Interpretation

**The association is real and its direction matches the premise.** The three modality groups order exactly as the project's business premise predicts, with `Medicina de Grupo` at the top (9.95% non-screening share), `Mixed / indeterminate` in the middle (1.56%), and `Not integrated` at the bottom (0.58%). The gap between the extremes is roughly 17-fold, and the chi-square result places it far outside what sampling variation alone would produce. This is **Supported**: within these 25,967 July 2025 events, non-screening capture genuinely varies by operator modality.

**What it does not establish is that vertical integration is the cause.** Three distinct gaps separate the frozen result from the business claim, and they compound rather than substitute for one another.

First, the exposure variable is modality, not integration. The mapping from `Medicina de Grupo` to "plausibly integrated" is a modality-level historical tendency drawn from the literature [32], not a verified per-operator flag, so the group labeled "Plausibly integrated" almost certainly contains both integrated and non-integrated operators in unknown proportion. Any operator-level statement therefore remains **Proxy**.

Second, the source behind the mapping [32] is an exploratory study of operators in the São Paulo region, Brazil's largest and most vertically consolidated private health market. This project analyzes the North Region, whose operator mix differs. Whether the São Paulo modality-to-integration tendency transfers to the North is not tested anywhere in the frozen set, which makes the transfer itself an **Unresolved** assumption rather than a caveat on an otherwise-sound mapping.

Third, the design is correlational and no confounder is controlled. Operator size, regional footprint, plan mix, and local coding practice are all plausible alternative explanations for the same ordering, and none of them is held fixed. The frozen analyses offer no basis for ranking the causal story above these alternatives.

**Effect size deserves as much attention as the p-value.** Cramér's V is 0.195, a modest association on a table with N in the tens of thousands. The p-value of 3.17 x 10^-216 reflects the sample size at least as much as the strength of the relationship. The honest reading is that modality explains a real but limited share of the variation in whether an event is screening or non-screening, which is why §4.2.3 states the result "provides evidence consistent with, though it does not prove" the premise. That phrasing is the correct strength and should not be upgraded in later sections.

**The `Not integrated` figure is the least stable number in the table.** At 1,558 events it is the smallest of the three groups, and its 0.58% share rests on just 9 non-screening events. A shift of a handful of events would move that percentage noticeably. The three-group ordering does not depend on this cell, but any statement quoting 0.58% as a precise operator-level rate would.

**Medicina de Grupo validates the premise; it does not enter the model.** This distinction is easy to lose and matters for the partner conversation. §4.3(b) excludes `NM_MODALIDADE` from the feature set for a structural reason, not a statistical one: modality is an attribute of the operator, while the model predicts on a (state x care category x age group x sex) stratum, and two patients in the same stratum can be covered by operators of different modalities, so the feature has no single well-defined value per training row. The frozen V2 feature preparation confirms this still holds in the current pipeline: `prepare_features` in `notebooks/7_model_comparison.ipynb` [46] one-hot encodes exactly `SG_UF_BENEFICIARIO`, `category`, `age_bucket`, and `SEXO`, and nothing else. Hypothesis 3 is therefore evidence about why the project is worth doing, not evidence feeding the model that does it.

### 1.3 Evidence status

| Claim | Status | Basis |
|---|---|---|
| Non-screening capture share differs across the three modality groups in this dataset | **Supported** | chi2 = 992.41, dof = 2, p = 3.17 x 10^-216, N = 25,967 events [35] |
| The ordering runs `Not integrated` < `Mixed` < `Plausibly integrated` | **Supported** | 0.58% / 1.56% / 9.95%, frozen contingency table [35] |
| The association is modest in strength, not just significant | **Supported** | Cramér's V = 0.195 [29,35] |
| `Medicina de Grupo` operators are vertically integrated | **Proxy** | Modality-level tendency from [32]; no per-operator integration flag exists in any project source |
| The São Paulo modality-to-integration tendency applies to North Region operators | **Unresolved** | [32] is scoped to São Paulo; no frozen analysis tests transfer to the North |
| Vertical integration causes the capture difference | **Unresolved** | Correlational design; operator size, footprint, plan mix, and coding practice uncontrolled [35] |
| The 0.58% `Not integrated` share is a stable operator-level rate | **Unresolved** | 9 non-screening events in a 1,558-event group; small-cell caution applies [35] |
| Modality belongs in the model's feature set | **Not supported, and deliberately so** | Grain mismatch, §4.3(b); `prepare_features` encodes only `SG_UF_BENEFICIARIO`, `category`, `age_bucket`, `SEXO` [46] |

---

## 2. Temporal and Seasonality Handling

### 2.1 What the frozen analysis contains

Every dataset in the frozen set is anchored to a single reference month, July 2025 (`202507`). The column inventory in §4.2.1 records `DT_REALIZACAO` as carrying **1 unique value across all 25,967 events**, with 0.00% missing. The `REFERENCE_MONTH` constant driving every path and export in `notebooks/7_model_comparison.ipynb` [46] is `202507`, and the committed gradient export is named `gradient_family_comparison_202507.md` accordingly.

Three downstream consequences are already recorded in the frozen documentation and pipeline:

1. **`DT_REALIZACAO` is dropped from the feature matrix.** §4.2.2 excludes it on the stated ground that it "carries no temporal variation in a single-month dataset," alongside the two identifier columns.
2. **The V1 split is random, not chronological.** §4.3(a) states the reason directly: `training_table` represents a single reference month, "so there is no time axis a chronological train/test boundary could use."
3. **Exposure is a headcount, not person-time.** The frozen definition in [evidence_framework_4_4.md](evidence_framework_4_4.md) fixes `QT_BENEFICIARIO_ATIVO` as "a beneficiary count, not beneficiary-months, because the data covers a single reference month."

The V2 protocol generalizes the split without adding a time axis. `GroupKFold` partitions on `CD_MUNICIPIO_BENEFICIARIO` [46,47], which is a spatial and hierarchical grouping. The methodological source the project cites for this choice, Roberts et al. [45], treats temporal, spatial, hierarchical, and phylogenetic structure together; the project applies its spatial and hierarchical arm and, necessarily, not its temporal one.

### 2.2 Interpretation

**The handling of the absent time axis is correct and internally consistent.** This is the part that is **Supported**, and it is worth stating plainly because it is a design decision rather than an oversight. A single-month dataset admits no chronological holdout, and the frozen pipeline responds by declining to construct one rather than by manufacturing a pseudo-temporal split out of a constant column. The temporal column is dropped instead of encoded, the split rationale is documented rather than assumed, and the exposure definition is explicitly stated in headcount rather than person-time units so that no downstream rate is accidentally read as an annualized figure. Each of those three choices is the right one given the data, and each is traceable to a frozen artifact.

**No seasonality analysis exists in the frozen set, and none could.** This is the central point of this topic and it is **Unresolved**, not merely a limitation of a completed analysis. Seasonality is variation across months; the data contains one month. There is consequently no frozen basis for any of the following, and none should appear in later sections or in partner materials:

- that July 2025 is a typical, high, or low month for breast-cancer-journey claims in the North Region;
- that the demand rates reported anywhere in §4.3 or §4.4 would hold in another month;
- that seasonality is absent, weak, or strong in this domain;
- that a seasonal adjustment has been applied, considered against data, or shown to be unnecessary.

The last of these is the one most at risk of being asserted by omission. Silence about seasonality in a model write-up is easily read as "checked and found unimportant." The frozen position is different and should be stated as such: not measured, not measurable from this data, and therefore an open constraint carried forward.

**The partner-facing consequence is specific.** Any forecast the model produces describes the demand structure of a July. Because the target is a rate per 1,000 active beneficiaries computed from a single month's events, scaling it to a quarter or a year requires a multiplier the frozen analyses do not supply and cannot validate. Presenting an annualized figure would attribute to the model a temporal claim its evidence base does not contain.

**One cross-source comparison inherits this constraint.** Hypothesis 2 sets the observed July claim rate alongside INCA's *Estimativa 2023* incidence figures [31], which are annual, age-adjusted, per-100,000-women estimates. §4.2.3 already reports that comparison as epidemiological context rather than proof, on the ground that claims-per-consultation and cases-per-100,000 are methodologically different quantities. The single-month anchor is an additional reason the two cannot be reconciled arithmetically: no frozen analysis converts one month of claims into an annual rate. The existing hedged framing is correct; what this document adds is that the temporal mismatch is a second, independent reason for it.

**The planned mitigation is currently blocked, and the risk register should be read accordingly.** Opportunity **O04** in §4.1.5.5 proposes triangulating validity through "temporal and geographic holdouts" among other layers, and risk **R04** relies on that triangulation as its mitigation. The geographic half is implemented: the V2 protocol's municipality-grouped split with 93 sealed municipalities is exactly a geographic holdout. The temporal half cannot be implemented on single-month data at all. This does not invalidate the mitigation, but it does mean R04's residual exposure is larger than the register's wording implies, since one of the two named holdout types is unavailable rather than pending.

### 2.3 Evidence status

| Claim | Status | Basis |
|---|---|---|
| The dataset covers exactly one reference month (July 2025) | **Supported** | `DT_REALIZACAO` has 1 unique value, 0.00% missing, §4.2.1; `REFERENCE_MONTH = 202507` [46] |
| A chronological train/test split is impossible on this data | **Supported** | §4.3(a); no time axis exists to split on |
| The pipeline handles the absent time axis explicitly rather than by omission | **Supported** | `DT_REALIZACAO` dropped from the feature matrix (§4.2.2); random-split rationale documented (§4.3(a)); exposure fixed as headcount, not beneficiary-months ([evidence_framework_4_4.md](evidence_framework_4_4.md)) |
| The validation protocol controls for spatial and hierarchical structure | **Supported** | Municipality `GroupKFold` with per-fold overlap checks [45,46,47] |
| July 2025 is representative of other months | **Unresolved** | No multi-month data; no frozen analysis addresses representativeness |
| Seasonality is absent or negligible in this demand signal | **Unresolved** | Not tested and not testable on single-month data; absence of a finding is not a null finding |
| Reported demand rates can be annualized or projected to another period | **Unresolved** | No frozen analysis supplies or validates a monthly-to-annual multiplier |
| O04's temporal-holdout mitigation for R04 is available | **Unresolved** | Geographic holdout implemented (93 sealed municipalities); temporal holdout not constructible from this data |

---

## 3. Gradient-Model Comparison

### 3.1 What the frozen analysis contains

The section "Gradient-family comparison (HGB-Poisson vs. classical GradientBoosting)" in `notebooks/7_model_comparison.ipynb` [46] tunes two gradient-boosting families through the same `tune_from_v2_frame` runner, the same `RANDOM_STATE`, the same 5-fold municipality `GroupKFold`, the same holdout guard, and the same `exposure_weighted_mae` from `evaluation_benchmark.py` [47]. Both runs report keeping 15,810 development rows and excluding 4,045 sealed-holdout rows. The committed export is `assets/model_comparison/results/gradient_family_comparison_202507.md`.

| Model | Best params | CV train MAE | CV test MAE | CV std | Train-val gap |
|---|---|---:|---:|---:|---:|
| `hgb_poisson` | `{'learning_rate': 0.1, 'max_leaf_nodes': 31}` | 0.4009 | **1.0101** | 0.5345 | +0.6092 |
| `gradient_boosting` | `{'learning_rate': 0.05, 'max_depth': 3}` | 0.8618 | 1.4477 | 0.3438 | +0.5859 |

*Out-of-fold exposure-weighted MAE on the development folds, per `gradient_family_comparison_202507.md`. Lower is better.*

Per-fold validation MAE for the two winning configurations, from the same frozen run:

| Model | Fold 0 | Fold 1 | Fold 2 | Fold 3 | Fold 4 |
|---|---:|---:|---:|---:|---:|
| `hgb_poisson` | 0.4806 | 0.5473 | 0.9567 | 1.0944 | 1.9712 |
| `gradient_boosting` | 1.2277 | 1.1656 | 1.3306 | 1.3983 | 2.1162 |

![Gradient-family ranking by exposure-weighted CV test MAE](../assets/model_comparison/figures/ranking_gradient_family_ranking.png)

![Gradient-family train-versus-validation MAE](../assets/model_comparison/figures/overfitting_gradient_family_overfitting.png)

### 3.2 Interpretation

**HGB-Poisson outperforms classical GradientBoosting, and the margin is unusually well-evidenced for this project.** Its CV test MAE of 1.0101 is 0.4376 below the classical family's 1.4477, roughly 30% lower. More importantly, the advantage does not rest on the averaged number alone. `hgb_poisson` wins on **every one of the five folds**, and the separation is complete across the search grid: the worst of the four `hgb_poisson` configurations (1.1014) still scores better than the best of the four `gradient_boosting` configurations (1.4477). A ranking that survives fold-by-fold and grid-wide is materially stronger than one resting on a mean, and this one is **Supported**.

**The comparison is confounded by design, which bounds what the win explains.** The notebook states this plainly and it must be carried forward rather than dropped. The two families differ on at least four axes simultaneously: loss function (Poisson versus squared error), splitting strategy (histogram-based versus exact), early stopping (enabled versus disabled), and the search grid itself (`max_leaf_nodes` in {15, 31} versus `max_depth` in {2, 3}). Each difference is fixed by the shared `MODEL_FACTORIES` configuration rather than chosen by this comparison. The consequence is precise: the result supports "HGB-Poisson as this project configures it beats classical GradientBoosting as this project configures it," and it does **not** support "the Poisson loss is why." Attributing the win to the count-appropriate loss is an intuitive reading and a plausible one, but it is **Unresolved** in the frozen set, because no single-variable ablation was run. Given that the target is an event-based rate, the Poisson-loss explanation is the most natural hypothesis; it remains a hypothesis.

**The headline win nearly vanishes against the project's own baseline.** This is the most consequential thing the frozen numbers say, and it is easy to miss when the two gradient families are read only against each other. The stratified-rate benchmark from `evaluation_benchmark.py` [47], a lookup table that averages observed rates by state, category, age bucket, and sex, scores **1.0110** out-of-fold under the same protocol. `hgb_poisson` scores 1.0101. The best gradient model beats a lookup table by **0.0009 MAE, under one tenth of one percent**. Placing every candidate scored under the shared protocol side by side makes the picture clear:

| Candidate (development folds, same protocol) | CV test MAE |
|---|---:|
| `hgb_poisson` | 1.0101 |
| Stratified-rate benchmark (#145) | 1.0110 |
| Poisson Regression, widened alpha grid (#152) | 1.0920 |
| Random Forest, frozen config (#150) | 1.4144 |
| `gradient_boosting` | 1.4477 |

*All values are out-of-fold exposure-weighted MAE on the development folds, computed by the shared module [47]. Sources: `gradient_family_comparison_202507.md`, `rf_frozen_config.json`, and the #152 and #145 notebook outputs [46].*

The notebook's own #152 commentary reaches the same conclusion from the Poisson Regression side, noting that none of the five families clears the benchmark by much. What the gradient comparison adds is that this holds even for the strongest candidate in the frozen set. That a 200-iteration boosted ensemble is practically indistinguishable from a stratified average is a finding about the signal available at this grain, not a defect in the tuning, and it is **Supported** by the numbers above.

**Dispersion moves in the opposite direction from the mean.** `hgb_poisson` has the better average and the worse spread: CV std 0.5345 against 0.3438, and a fold range of 1.4906 against 0.9506. Its per-fold trajectory climbs steadily, from 0.4806 on fold 0 to 1.9712 on fold 4, a factor of roughly four across municipality groups. Both families peak on fold 4, which points to a property of that fold's municipalities rather than to instability in either algorithm, but the more flexible model is the one that swings more between the easy and the hard folds. On the evidence available, the better mean and the worse worst case belong to the same model, and a selection decision that weighted stability differently could reasonably prefer the steadier candidate. Resolving that trade-off is §4.5's decision, not this document's.

**The two families overfit to a comparable degree, despite the gap in accuracy.** Train-to-validation gaps are +0.6092 for `hgb_poisson` and +0.5859 for `gradient_boosting`, a difference of 0.02 MAE. The accuracy advantage therefore does not come from better generalization behavior in the usual sense; both families fit their training folds substantially closer than their validation folds, and `hgb_poisson` is marginally the wider of the two. Its lower training error (0.4009 against 0.8618) simply moves both ends of the comparison down together.

**The `fit_*` columns must not be read as performance.** The committed export carries six `fit_*` columns produced by refitting each winner on the full development set and scoring it on those same rows. They are in-sample by construction and optimistic, and the notebook labels them "for reference only, do not rank on them." Two of them are nonetheless informative about the problem rather than the models: even in-sample, `fit_r2` reaches only 0.0980 for `hgb_poisson` and 0.0916 for `gradient_boosting`, and `fit_rmse` sits above 32 for both. A model explaining under 10% of the variance of the unweighted target on its own training rows, while posting an exposure-weighted MAE near 1.0, is a reminder that the two numbers describe different things: the headline metric is exposure-weighted and the R-squared is not, so strata with few beneficiaries carry far more influence in the latter. Quoting the favorable metric without the unfavorable one would misrepresent the frozen result.

**The sealed holdout was not touched by this comparison.** Both families were tuned and ranked on development folds only, with the boundary re-verified before any fit. The ranking above is consequently a development-fold ranking and not a final, unbiased performance estimate. Section 4.4.7 remains the place where a holdout-scored comparison would belong. See §4.4 below for a frozen-set inconsistency on exactly this point.

### 3.3 Evidence status

| Claim | Status | Basis |
|---|---|---|
| `hgb_poisson` outperforms `gradient_boosting` under the shared protocol | **Supported** | CV test MAE 1.0101 vs 1.4477; `hgb_poisson` wins all 5 folds; worst `hgb_poisson` config (1.1014) beats best `gradient_boosting` config (1.4477) [46] |
| Both families were scored under identical folds, seed, guard, and metric | **Supported** | Same `tune_from_v2_frame` call, `RANDOM_STATE`, 5-fold municipality `GroupKFold`, `exposure_weighted_mae` [46,47] |
| The best gradient model is effectively tied with the stratified-rate benchmark | **Supported** | 1.0101 vs 1.0110, a 0.0009 MAE difference, both out-of-fold under the same protocol [46,47] |
| `hgb_poisson` is the more fold-dispersed of the two | **Supported** | CV std 0.5345 vs 0.3438; fold range 1.4906 vs 0.9506 [46] |
| The two families overfit comparably | **Supported** | Train-val gap +0.6092 vs +0.5859 [46] |
| The Poisson loss is the cause of the advantage | **Unresolved** | Loss, splitter, early stopping, and search grid all differ at once; no single-variable ablation exists [46] |
| The `fit_*` metrics indicate real predictive performance | **Not supported** | In-sample refit on the rows fitted, optimistic by construction; notebook marks them reference-only [46] |
| `hgb_poisson` is the project's final model | **Unresolved** | Development-fold ranking only; sealed holdout untouched; final selection is §4.5's scope |

---

## 4. Remaining Limitations

The limitations below are the ones that survive the frozen analyses and constrain how any result in this project should be read. They are grouped by kind, because they carry different consequences: a pending decision can be closed by the team, a data constraint cannot be closed at all within this dataset, and an artifact discrepancy is a reconciliation task with a definite answer that no frozen artifact currently provides.

### 4.1 Open team decisions

**The `valid zeros` question is still pending, and it is the largest open item in the project.** [evidence_framework_4_4.md](evidence_framework_4_4.md) records the decision as undecided, with neither owner nor date. The frozen arithmetic is stark: the full grid of 7 states x 5 categories x 5 age buckets x 2 sexes contains 350 possible strata, `training_table` holds 143 of them, and **207 strata (59.1% of the grid) are absent**. All 70 demographic cells have a denominator, so every one of those 207 is a stratum with a known beneficiary population and no observed claim event. The two readings on the table lead to different projects: if they are genuine zero demand, the training table must be rebuilt from all 350 strata, which changes the split and every metric already quoted in §4.3 and §4.4; if they are unreported or unobservable, they stay out and the model is documented as estimating demand only for strata that already show at least one claim event. Until this is recorded, §4.4 must describe the training table as "observed claim strata only (143 of 350)" and must not state that zeros were retained. **Unresolved**, and blocking for any partner-facing statement about coverage.

**The rubric behind the criterion-to-evidence map is uncited.** The evidence framework's §3 carries `[TBD: rubric name, version, and link]` and notes that the rubric is not stored in the repository, so the map cannot be checked for completeness. A related open point sits under criterion 2b, where the criterion is written as applying to all three models but the Regression baseline has no hyperparameter search. **Unresolved**.

### 4.2 Data constraints that cannot be closed within this dataset

**No ground truth exists for the target.** Risk **R04** states it directly: the true provider-level number and allocation of potential patients in the non-verticalized market are not observed. Strong metrics against `demand_rate` demonstrate that a model reproduces held-out values of a proxy, not that its predictions are clinically or commercially accurate. **Proxy**, permanently, unless an external validation source is obtained.

**The target counts claim events, not patients.** The frozen definition fixes `claim_count` as distinct `ID_EVENTO_ATENCAO_SAUDE` values, an event-based claims measure with no externally verified ground truth, and risk **R02** carries the same caution. One patient generating several events and several patients generating one each are indistinguishable at this grain. **Proxy**.

**Single-month coverage.** Treated in full in §2 above. **Unresolved** for anything temporal.

**Regional scope.** Every analysis runs on the seven North Region states. Hypothesis 2's comparison sample (BA, GO, MG, RS) was chosen to keep data volume manageable rather than by a formal per-state representativeness criterion, so a different state per region could shift the pooled comparison rate. Nothing in the frozen set supports extending any finding to other Brazilian regions. **Unresolved** beyond the North.

**Small cells persist after every grouping decision.** Age brackets were collapsed from 13 to 5, and three sparse care categories were grouped into `other_procedural`, precisely to reach reliable cell counts. Even so, `other_procedural` holds 12 strata in the V1 table, Hypothesis 1's youngest bucket rests on 65 events, and Hypothesis 3's `Not integrated` group on 1,558. Risk **R10** applies throughout: percentages computed within these groups should not be presented with more precision than their denominators support. **Supported** as a caution; the underlying counts are frozen facts.

### 4.3 Structural limitations of the current comparison

**Two modeling grains coexist and their metrics are not comparable.** §4.3 reports V1: 143 state-level strata, a 70/15/15 random split, and metrics on `demand_rate`, where Random Forest reaches test MAE 4.23. §4.4 reports V2: a municipality-level table, 5-fold municipality `GroupKFold`, and exposure-weighted MAE, where Random Forest reaches 1.4144. These numbers share a name and measure different things on different tables. Any summary placing 4.23 and 1.4144 in one table, or describing the second as an improvement on the first, would be wrong. **Supported** as a constraint; both sets of numbers are frozen and correct within their own grain.

**Most of §4.4 is unwritten and no final selection exists.** Subsections 4.4.1, 4.4.2, 4.4.3, 4.4.5, and 4.4.7 are empty headings, and §4.5 still holds its template block. Only the Random Forest candidate (§4.4.4) and the hyperparameter optimization summary (§4.4.6) carry content, and that summary still lists "to be fixed in §4.4.2" and "to be fixed in §4.4.3" for the Poisson Regression and Decision Tree rows even though #152 produced a tuned Poisson result. No candidate has been selected as final. **Unresolved**.

### 4.4 Discrepancies between frozen artifacts

These four items are reported rather than resolved, per this task's scope. Each has a definite answer that the frozen artifacts do not currently agree on, and each is a concrete follow-up.

**The sealed holdout has been treated asymmetrically across candidates.** §4.4.4 and `rf_frozen_config.json` both record the Random Forest as never touching the holdout (`"sealed_holdout_used": false`), and §4.4.4 states that it "remains reserved for the final comparison in §4.4.7." The #152 Poisson Regression cell, however, scores its final model on the holdout and prints `sealed_holdout (read-only, final model): exposure_weighted_mae=0.7742`. One candidate therefore has a holdout number in the frozen record before the final comparison exists and the others do not. The single-use discipline described in §4.4(b) has not been broken in the sense that matters most, since the holdout did not inform any hyperparameter choice, but the candidates are no longer on equal footing for §4.4.7, and the team should decide whether that figure is retained, set aside, or regenerated for all candidates together.

**The manifest-backed half of the holdout guard appears inert on the real V2 frame.** `verify_holdout_boundary` returns the size of the union of two sealed sets, the split manifest's and the caller's. The notebook prints the authoritative manifest set as **93 municipalities**, and `rf_frozen_config.json` records `"sealed_holdout_municipalities_verified": 186`. Since 186 is exactly 93 + 93, the two sets share no element, which implies the manifest's ids and the frame's `CD_MUNICIPIO_BENEFICIARIO` values are not comparable as written, most plausibly a dtype or zero-padding mismatch, given that the manifest is read with `dtype={GROUP_COLUMN: str}`. The guard still blocks leakage, because the caller-supplied set is derived from the same frame and does match. What does not currently hold is the defense-in-depth property the function's own docstring claims, that the manifest is "applied even when the caller passes an empty or wrong set." Confirming this requires executing code and is therefore outside this task's scope; the arithmetic above is what the frozen artifacts show.

**Row counts do not reconcile.** §4.4(b) describes the V2 modeling table as 19,880 rows with 4,045 sealed-holdout rows at 20.3%. Every framework run in `7_model_comparison.ipynb` prints "kept 15,810 development rows, excluded 4,045 sealed_holdout rows," and 15,810 + 4,045 = 19,855, leaving **25 rows** in neither partition. `require_development_only` keeps only rows labeled `development` and counts only rows labeled `sealed_holdout`, so any row with a missing or differently-spelled split label would be dropped silently from both. The 19,880 figure appears in prose but not in any committed notebook output, so the frozen set does not establish which of the two totals is right.

**Two Poisson figures in prose do not match their own cell outputs.** The #152 result commentary states `cv_test_mae=1.0911` for `alpha=0.0003` and `1.0914` for `alpha=0.0001`. The executed outputs in the same notebook give 1.091963 and 1.092816, which round to 1.0920 and 1.0928. The executed values are authoritative. The discrepancy is small and does not change the ranking in §3.2, where the correct 1.0920 is used, but the prose should be corrected before §4.4.2 quotes it.

### 4.5 The partner-facing subset

[evidence_framework_4_4.md](evidence_framework_4_4.md) defines *partner-facing limitations* as those meaningful and communicable to a non-technical business audience, as distinct from internal technical ones. Applying that filter, five of the items above belong in partner materials, and they can be stated without any modeling vocabulary:

1. **The model describes one month.** All results come from July 2025, and nothing in the analysis shows whether other months look the same.
2. **It counts claims, not patients.** The underlying measure is billed healthcare events, so one patient with several events is not distinguishable from several patients with one each.
3. **There is no verified answer to check against.** No source gives the true number of potential patients per provider, so accuracy is measured against an observable stand-in rather than against truth.
4. **Roughly three fifths of the possible patient groups show no claims at all.** 207 of 350 possible combinations of state, service, age, and sex have a covered population but no observed event, and the team has not yet decided whether those represent genuine zero demand or missing data. This is the open item most likely to change the reported numbers.
5. **The scope is the North Region.** Findings should not be extended to other regions without new data.

The items in §4.3 and §4.4 above are internal: they concern how the project's own artifacts are reconciled and do not change what the partner should understand about the model's reach.

---

## 5. Evidence Register

Every claim in this document traces to one of the artifacts below. All were committed before this write-up began; none was produced, re-run, or modified for it.

| Artifact | Used for |
|---|---|
| `notebooks/5_hypotheses.ipynb` [35] | Hypothesis 3 contingency table, chi-square and Cramér's V, modality mapping, known-limitations list (§1) |
| `documents/documentation.md` §4.2.1 | `DT_REALIZACAO` cardinality and column inventory (§2) |
| `documents/documentation.md` §4.2.2 | Exclusion of `DT_REALIZACAO` from the feature matrix (§2) |
| `documents/documentation.md` §4.2.3 | Frozen Hypothesis 3 table and its published caveats (§1), Hypothesis 2 framing (§2) |
| `documents/documentation.md` §4.3(a), §4.3(b) | Random-split rationale, V1 split and metrics, `NM_MODALIDADE` exclusion (§1, §2, §4) |
| `documents/documentation.md` §4.4(b), §4.4.4, §4.4.6 | V2 protocol, sealed-holdout description, Random Forest write-up, row counts (§3, §4) |
| `documents/evidence_framework_4_4.md` | Frozen terminology, `valid zeros` open decision and its 143/350 arithmetic, partner-facing definition, uncited rubric (§2, §4) |
| `notebooks/7_model_comparison.ipynb` [46] | Gradient-family comparison and fold table, #152 Poisson outputs, #145 benchmark value, holdout guard and `prepare_features` (§1, §3, §4) |
| `notebooks/evaluation_benchmark.py` [47] | Shared metric definitions and the stratified-rate benchmark (§3) |
| `assets/model_comparison/results/gradient_family_comparison_202507.md` | Gradient comparison table including the `fit_*` columns (§3) |
| `assets/model_comparison/results/rf_frozen_config.json`, `rf_frozen_config.md` | Random Forest frozen configuration, `sealed_holdout_used`, municipalities-verified count (§3, §4) |
| `assets/model_comparison/results/rf_tuning_fold_dispersion.md`, `rf_tuning_complexity_evidence.md` | Random Forest dispersion and complexity evidence (§3) |
| `assets/hypotheses/03_modality_x_category_h3.png` | Hypothesis 3 figure (§1) |
| `assets/model_comparison/figures/ranking_gradient_family_ranking.png`, `overfitting_gradient_family_overfitting.png` | Gradient-family ranking and overfitting figures (§3) |
| `documents/documentation.md` §4.1.5.4, §4.1.5.5 | Risks R02, R04, R10 and opportunity O04 (§2, §4) |

Citation numbers in square brackets follow the Vancouver sequence already established in §6 of `documentation.md`. No new source is introduced by this document, so the sequence is unchanged and still ends at [47].

# Partner-Feedback Interpretation

> **Evidence basis.** This document interprets four topics raised in partner feedback against the analyses frozen at the current state of `develop`: Medicina de Grupo, temporal/seasonality handling, the gradient-model comparison, and the project's remaining limitations. No analysis was run, re-run, or extended to produce it. Every figure quoted below is traceable to a committed notebook output or a committed export in `assets/`; the full list is in §5, Evidence Register.
>
> **Snapshot.** All model figures are read from the rebaselined 19,880-row `modeling_dataset_v2_202507.csv` produced by the reviewed V2 rebaseline, which supersedes the earlier snapshot. Every candidate number therefore comes from the unified development-only comparison and the per-candidate packages that feed it, not from the pre-rebaseline exports. §3 and §4 were revised against that snapshot; §1's evidence is unaffected, since the hypothesis notebook and its figures are unchanged.
>
> **Citations.** Bracketed numbers refer to the References list of `documentation.md`.
>
> **What this document does not do.** It does not select the final model (that is §4.5's job, per the frozen definition of *model selection* in [evidence_framework_4_4.md](evidence_framework_4_4.md)), it does not change any frozen result, and it does not edit the sections of `documentation.md` that the four topics touch. Where a frozen artifact contradicts another frozen artifact, the contradiction is reported in §4 rather than silently resolved.

---

## 0. How to Read This Document

The acceptance criterion behind this write-up is that a reader can tell a supported finding apart from a proxy indicator or an open constraint. Every claim below therefore carries one of four labels, and each of the four topics closes with an evidence-status table that applies them explicitly (§1.3, §2.3, §3.3, §4.6).

| Label | Meaning |
|---|---|
| **Supported** | The frozen analyses directly establish the claim, at the grain and on the sample the analysis actually ran on. A supported claim can be quoted to a reviewer or a partner with its numbers attached. |
| **Proxy** | The frozen analyses establish something about an observable stand-in, not about the quantity of real interest. The measurement is real; the inferential step from it to the business question is assumed, not demonstrated. |
| **Unresolved** | The frozen analyses do not settle the question either way, because the data cannot answer it, because a team decision is still pending, or because two frozen artifacts disagree. An unresolved item is not a negative finding; it is an absence of evidence, and it is recorded so that no downstream section treats it as settled. |
| **Not supported** | The frozen analyses positively establish that the claim does not hold, or that the artifact it rests on cannot carry it. This is distinct from **Unresolved**: evidence exists, and it points against the claim rather than being silent on it. |

A recurring failure mode this labeling is meant to prevent: a statistically significant result on a proxy being reported as if it were a confirmed result on the underlying quantity. Several findings below are significant at very small p-values and still only qualify as **Proxy**, because significance speaks to sampling variability alone and says nothing about whether the measured stand-in tracks the quantity the partner cares about.

---

## 1. Medicina de Grupo and the Vertical-Integration Premise

### 1.1 What the frozen analysis contains

Hypothesis 3 in `notebooks/5_hypotheses.ipynb` [36] tests whether operator modality is associated with how much of a patient's treatment journey an operator's claims capture. Modality (`NM_MODALIDADE`) is used as a literature-informed stand-in for vertical integration [33], because no source available to this project flags an individual operator as vertically integrated. `Medicina De Grupo` maps to "Plausibly integrated," on the basis that the modality is historically associated with owning its own provider network; `Seguradora Especializada Em Saúde` maps to "Not integrated"; and `Cooperativa Médica`, `Autogestão`, and `Filantropia` map to "Mixed / indeterminate."

The test runs at event grain: the 27,162 line items of `breast_cancer_north_202507.csv` aggregate to 25,967 events, and an event counts as screening only when every one of its line items is `screening_imaging`, so the 5 events mixing a screening and a non-screening line are counted as non-screening.

| Modality proxy | Non-screening | Screening | Total | Non-screening share |
|---|---:|---:|---:|---:|
| `Not integrated` | 9 | 1,549 | 1,558 | 0.58% |
| `Mixed / indeterminate` | 291 | 18,328 | 18,619 | 1.56% |
| `Plausibly integrated` (Medicina de Grupo) | 576 | 5,214 | 5,790 | 9.95% |

*Frozen Hypothesis 3 contingency table, reproduced from §4.2.3 of `documentation.md` and `notebooks/5_hypotheses.ipynb` [36]. Chi-square test of independence [28]: chi2 = 992.41, 2 degrees of freedom, p = 3.17 x 10^-216, N = 25,967 events, Cramér's V [29] = 0.195.*

![Non-screening claim share by vertical-integration proxy](../../assets/hypotheses/03_modality_x_category_h3.png)

### 1.2 Interpretation

**The association is real and its direction matches the premise.** The three modality groups order exactly as the project's business premise predicts, with `Medicina de Grupo` at the top (9.95% non-screening share), `Mixed / indeterminate` in the middle (1.56%), and `Not integrated` at the bottom (0.58%). The gap between the extremes is roughly 17-fold, and the chi-square result places it far outside what sampling variation alone would produce. This is **Supported**: within these 25,967 July 2025 events, non-screening capture genuinely varies by operator modality.

**What it does not establish is that vertical integration is the cause.** Three distinct gaps separate the frozen result from the business claim, and they compound rather than substitute for one another.

First, the exposure variable is modality, not integration. The mapping from `Medicina de Grupo` to "plausibly integrated" is a modality-level historical tendency drawn from the literature [33], not a verified per-operator flag, so the group labeled "Plausibly integrated" almost certainly contains both integrated and non-integrated operators in unknown proportion. Any operator-level statement therefore remains **Proxy**.

Second, the source behind the mapping [33] is an exploratory study of operators in the São Paulo region, Brazil's largest and most vertically consolidated private health market. This project analyzes the North Region, whose operator mix differs. Whether the São Paulo modality-to-integration tendency transfers to the North is not tested anywhere in the frozen set, which makes the transfer itself an **Unresolved** assumption rather than a caveat on an otherwise-sound mapping.

Third, the design is correlational and no confounder is controlled. Operator size, regional footprint, plan mix, and local coding practice are all plausible alternative explanations for the same ordering, and none of them is held fixed. The frozen analyses offer no basis for ranking the causal story above these alternatives.

**Effect size deserves as much attention as the p-value.** Cramér's V is 0.195, a modest association on a table with N in the tens of thousands. The p-value of 3.17 x 10^-216 reflects the sample size at least as much as the strength of the relationship. The honest reading is that modality explains a real but limited share of the variation in whether an event is screening or non-screening, which is why §4.2.3 states the result "provides evidence consistent with, though it does not prove" the premise. That phrasing is the correct strength and should not be upgraded in later sections.

**The `Not integrated` figure is the least stable number in the table.** At 1,558 events it is the smallest of the three groups, and its 0.58% share rests on just 9 non-screening events. A shift of a handful of events would move that percentage noticeably. The three-group ordering does not depend on this cell, but any statement quoting 0.58% as a precise operator-level rate would.

**Medicina de Grupo validates the premise; it does not enter the model.** This distinction is easy to lose and matters for the partner conversation. §4.3(b) excludes `NM_MODALIDADE` from the feature set for a structural reason, not a statistical one: modality is an attribute of the operator, while the model predicts on a (state x care category x age group x sex) stratum, and two patients in the same stratum can be covered by operators of different modalities, so the feature has no single well-defined value per training row. The frozen V2 feature preparation confirms this still holds in the current pipeline: `prepare_features` in `notebooks/7_model_comparison.ipynb` [38] one-hot encodes exactly `SG_UF_BENEFICIARIO`, `category`, `age_bucket`, and `SEXO`, and nothing else. Hypothesis 3 is therefore evidence about why the project is worth doing, not evidence feeding the model that does it.

### 1.3 Evidence status

| Claim | Status | Basis |
|---|---|---|
| Non-screening capture share differs across the three modality groups in this dataset | **Supported** | chi2 = 992.41, dof = 2, p = 3.17 x 10^-216, N = 25,967 events [36] |
| The ordering runs `Not integrated` < `Mixed` < `Plausibly integrated` | **Supported** | 0.58% / 1.56% / 9.95%, frozen contingency table [36] |
| The association is modest in strength, not just significant | **Supported** | Cramér's V = 0.195 [29,36] |
| `Medicina de Grupo` operators are vertically integrated | **Proxy** | Modality-level tendency from [33]; no per-operator integration flag exists in any project source |
| The São Paulo modality-to-integration tendency applies to North Region operators | **Unresolved** | [33] is scoped to São Paulo; no frozen analysis tests transfer to the North |
| Vertical integration causes the capture difference | **Unresolved** | Correlational design; operator size, footprint, plan mix, and coding practice uncontrolled [36] |
| The 0.58% `Not integrated` share is a stable operator-level rate | **Unresolved** | 9 non-screening events in a 1,558-event group; small-cell caution applies [36] |
| Modality belongs in the model's feature set | **Not supported** | Excluded deliberately on a grain mismatch, not a statistical result, §4.3(b); `prepare_features` encodes only `SG_UF_BENEFICIARIO`, `category`, `age_bucket`, `SEXO` [38] |

---

## 2. Temporal and Seasonality Handling

### 2.1 What the frozen analysis contains

The primary evidence for this topic is the dedicated temporal-coverage and seasonality audit in [extras/temporal_coverage_audit.md](temporal_coverage_audit.md) (the temporal-coverage audit), which establishes line by line, from the committed notebooks, which periods the project covers. This section interprets that audit rather than restating its evidence table, and adds the labeling and the downstream consequences for §4.4 and partner materials.

Every dataset in the frozen set is anchored to a single reference month, July 2025 (`202507`). The column inventory in §4.2.1 records `DT_REALIZACAO` as carrying **1 unique value across all 25,967 events**, with 0.00% missing. The `REFERENCE_MONTH` constant driving every path and export in `notebooks/7_model_comparison.ipynb` [38] is `202507`, and the committed gradient export is named `gradient_family_comparison_202507.md` accordingly. The audit confirms the same anchor at every upstream stage: the ANS sources are pulled for `202507`, the pipeline rejects rows whose `ID_CMPT_MOVEL` differs from the reference month rather than silently mixing a second month, and every analysis-ready file carries the period in its own filename.

The audit also establishes a **second, independent temporal limitation** that the column inventory alone does not make obvious. `DT_REALIZACAO` reads like an event date, but every value in `breast_cancer_north_202507.csv` is exactly `2025-07`: month only, seven characters, with no day component anywhere in the file. Its `n_unique = 1` is therefore the granularity of the field itself, not a loss introduced by processing. The two limits are independent, and this matters for planning: extending the extraction to more months would answer the seasonality question and would leave this one untouched, because the field would still carry no day.

Three downstream consequences are already recorded in the frozen documentation and pipeline:

1. **`DT_REALIZACAO` is dropped from the feature matrix.** §4.2.2 excludes it on the stated ground that it "carries no temporal variation in a single-month dataset," alongside the two identifier columns.
2. **The V1 split is random, not chronological.** §4.3(a) states the reason directly: `training_table` represents a single reference month, "so there is no time axis a chronological train/test boundary could use."
3. **Exposure is a headcount, not person-time.** The frozen definition in [evidence_framework_4_4.md](evidence_framework_4_4.md) fixes `QT_BENEFICIARIO_ATIVO` as "a beneficiary count, not beneficiary-months, because the data covers a single reference month."

The V2 protocol generalizes the split without adding a time axis. `GroupKFold` partitions on `CD_MUNICIPIO_BENEFICIARIO` [38,39], which is a spatial and hierarchical grouping. The methodological source the project cites for this choice, Roberts et al. [44], treats temporal, spatial, hierarchical, and phylogenetic structure together; the project applies its spatial and hierarchical arm and, necessarily, not its temporal one.

### 2.2 Interpretation

**The handling of the absent time axis is correct and internally consistent.** This is the part that is **Supported**, and it is worth stating plainly because it is a design decision rather than an oversight. A single-month dataset admits no chronological holdout, and the frozen pipeline responds by declining to construct one rather than by manufacturing a pseudo-temporal split out of a constant column. The temporal column is dropped instead of encoded, the split rationale is documented rather than assumed, and the exposure definition is explicitly stated in headcount rather than person-time units so that no downstream rate is accidentally read as an annualized figure. Each of those three choices is the right one given the data, and each is traceable to a frozen artifact.

**No seasonality analysis exists in the frozen set, and none could.** This is the central point of this topic and it is **Unresolved**, not merely a limitation of a completed analysis. Seasonality is variation across months; the data contains one month. There is consequently no frozen basis for any of the following, and none should appear in later sections or in partner materials:

- that July 2025 is a typical, high, or low month for breast-cancer-journey claims in the North Region;
- that the demand rates reported anywhere in §4.3 or §4.4 would hold in another month;
- that seasonality is absent, weak, or strong in this domain;
- that a seasonal adjustment has been applied, considered against data, or shown to be unnecessary.

The last of these is the one most at risk of being asserted by omission. Silence about seasonality in a model write-up is easily read as "checked and found unimportant." The frozen position is different and should be stated as such: not measured, not measurable from this data, and therefore an open constraint carried forward.

**The audit's wording constraints apply to this document too, and to anything downstream of it.** the temporal-coverage audit fixes an explicit list of phrasings that the evidence does not license, covering §4.4, the Colab, and any partner-facing material: seasonality and its variants as an asserted pattern, monthly or temporal trend, evolution over the period, "stable across months," "no seasonal effect was found," and any distribution of events across days, weeks, or any unit finer than the reference month. The last of those follows from the month-only granularity in §2.1 rather than from the single-month coverage, which is why the audit lists the two limits separately. Naming seasonality in order to record that it cannot be assessed, as this section does, is not what the list rules out; asserting a pattern, or asserting its absence, is.

**The partner-facing consequence is specific.** Any forecast the model produces describes the demand structure of a July. Because the target is a rate per 1,000 active beneficiaries computed from a single month's events, scaling it to a quarter or a year requires a multiplier the frozen analyses do not supply and cannot validate. Presenting an annualized figure would attribute to the model a temporal claim its evidence base does not contain.

**One cross-source comparison inherits this constraint.** Hypothesis 2 sets the observed July claim rate alongside INCA's *Estimativa 2023* incidence figures [32], which are annual, age-adjusted, per-100,000-women estimates. §4.2.3 already reports that comparison as epidemiological context rather than proof, on the ground that claims-per-consultation and cases-per-100,000 are methodologically different quantities. The single-month anchor is an additional reason the two cannot be reconciled arithmetically: no frozen analysis converts one month of claims into an annual rate. The existing hedged framing is correct; what this document adds is that the temporal mismatch is a second, independent reason for it.

**The planned mitigation is currently blocked, and the risk register should be read accordingly.** Opportunity **O04** in §4.1.5.5 proposes triangulating validity through "temporal and geographic holdouts" among other layers, and risk **R04** relies on that triangulation as its mitigation. The geographic half is implemented: the V2 protocol's municipality-grouped split with 93 sealed municipalities is exactly a geographic holdout. The temporal half cannot be implemented on single-month data at all. This does not invalidate the mitigation, but it does mean R04's residual exposure is larger than the register's wording implies, since one of the two named holdout types is unavailable rather than pending.

### 2.3 Evidence status

| Claim | Status | Basis |
|---|---|---|
| The dataset covers exactly one reference month (July 2025) | **Supported** | `DT_REALIZACAO` has 1 unique value, 0.00% missing, §4.2.1; `REFERENCE_MONTH = 202507` [38]; line-by-line audit in [extras/temporal_coverage_audit.md](temporal_coverage_audit.md) |
| `DT_REALIZACAO` carries no day component, only the month | **Supported** | Every value is exactly `2025-07`; the audit attributes `n_unique = 1` to the field's own granularity, not to processing |
| Anything can be described at a grain finer than the month | **Not supported** | No day component exists in the source field, so no within-month distribution can be computed at all |
| A chronological train/test split is impossible on this data | **Supported** | §4.3(a); no time axis exists to split on |
| The pipeline handles the absent time axis explicitly rather than by omission | **Supported** | `DT_REALIZACAO` dropped from the feature matrix (§4.2.2); random-split rationale documented (§4.3(a)); exposure fixed as headcount, not beneficiary-months ([evidence_framework_4_4.md](evidence_framework_4_4.md)) |
| The validation protocol controls for spatial and hierarchical structure | **Supported** | Municipality `GroupKFold` with per-fold overlap checks [38,39,44] |
| July 2025 is representative of other months | **Unresolved** | No multi-month data; no frozen analysis addresses representativeness |
| Seasonality is absent or negligible in this demand signal | **Unresolved** | Not tested and not testable on single-month data; absence of a finding is not a null finding |
| Reported demand rates can be annualized or projected to another period | **Unresolved** | No frozen analysis supplies or validates a monthly-to-annual multiplier |
| O04's temporal-holdout mitigation for R04 is available | **Unresolved** | Geographic holdout implemented (93 sealed municipalities); temporal holdout not constructible from this data |

---

## 3. Gradient-Model Comparison

### 3.1 What the frozen analysis contains

The section "Gradient-family comparison (HGB-Poisson vs. classical GradientBoosting)" in `notebooks/7_model_comparison.ipynb` [38] tunes two gradient-boosting families through the same `tune_from_v2_frame` runner, the same `RANDOM_STATE`, the same 5-fold municipality `GroupKFold`, the same holdout guard, and the same `exposure_weighted_mae` from `evaluation_benchmark.py` [39]. On the rebaselined snapshot both runs report keeping 15,835 development rows and excluding 4,045 sealed-holdout rows, which sum to the table's full 19,880. The committed export is `assets/model_comparison/results/gradient_family_comparison_202507.md`.

| Model | Best params | CV train MAE | CV test MAE | CV std | Train-val gap |
|---|---|---:|---:|---:|---:|
| `hgb_poisson` | `{'learning_rate': 0.05, 'max_leaf_nodes': 31}` | 0.3620 | **1.1070** | 0.4373 | +0.7450 |
| `gradient_boosting` | `{'learning_rate': 0.05, 'max_depth': 3}` | 0.8823 | 1.5407 | 0.3355 | +0.6584 |

*Out-of-fold exposure-weighted MAE on the development folds, per `gradient_family_comparison_202507.md`. Lower is better.*

Per-fold validation MAE for the two winning configurations, from the same frozen run:

| Model | Fold 0 | Fold 1 | Fold 2 | Fold 3 | Fold 4 |
|---|---:|---:|---:|---:|---:|
| `hgb_poisson` | 0.5739 | 1.2602 | 0.8919 | 1.8655 | 0.9436 |
| `gradient_boosting` | 1.2485 | 1.5453 | 1.3706 | 2.1842 | 1.3551 |

![Gradient-family ranking by exposure-weighted CV test MAE](../../assets/model_comparison/figures/ranking_submission_202507_gradient_family_comparison.png)

![Gradient-family train-versus-validation MAE](../../assets/model_comparison/figures/overfitting_submission_202507_gradient_family_overfitting.png)

### 3.2 Interpretation

**HGB-Poisson outperforms classical GradientBoosting, and the margin is unusually well-evidenced for this project.** Its CV test MAE of 1.1070 is 0.4337 below the classical family's 1.5407, roughly 28% lower. More importantly, the advantage does not rest on the averaged number alone. `hgb_poisson` wins on **every one of the five folds**, and the separation is complete across the search grid: the worst of the four `hgb_poisson` configurations (1.1716) still scores better than the best of the four `gradient_boosting` configurations (1.5407). A ranking that survives fold-by-fold and grid-wide is materially stronger than one resting on a mean, and this one is **Supported**. It is also the one conclusion in this section that the reviewed V2 rebaseline left intact: both families' absolute scores moved, the winning HGB configuration changed from `learning_rate=0.1` to `0.05`, and the ordering did not budge.

**The comparison is confounded by design, which bounds what the win explains.** The notebook states this plainly and it must be carried forward rather than dropped. The two families differ on at least four axes simultaneously: loss function (Poisson versus squared error), splitting strategy (histogram-based versus exact), early stopping (enabled versus disabled), and the search grid itself (`max_leaf_nodes` in {15, 31} versus `max_depth` in {2, 3}). Each difference is fixed by the shared `MODEL_FACTORIES` configuration rather than chosen by this comparison. The consequence is precise: the result supports "HGB-Poisson as this project configures it beats classical GradientBoosting as this project configures it," and it does **not** support "the Poisson loss is why." Attributing the win to the count-appropriate loss is an intuitive reading and a plausible one, but it is **Unresolved** in the frozen set, because no single-variable ablation was run. Given that the target is an event-based rate, the Poisson-loss explanation is the most natural hypothesis; it remains a hypothesis.

**The headline win does not survive contact with the project's own baseline.** This is the most consequential thing the frozen numbers say, and it is easy to miss when the two gradient families are read only against each other. The stratified-rate benchmark from `evaluation_benchmark.py` [39], a lookup table that averages observed rates by state, category, age bucket, and sex, scores **1.1023** out-of-fold under the same protocol. `hgb_poisson` scores 1.1070, which is **0.0047 worse, not better**. The unified comparison in the reviewed V2 rebaseline ranks all five candidates against that benchmark on one table:

| Candidate (development folds, same protocol) | CV test MAE | Delta vs benchmark |
|---|---:|---:|
| Stratified-rate benchmark (the stratified-rate benchmark analysis) | **1.1023** | 0.0000 |
| `hgb_poisson` (the gradient-family comparison) | 1.1070 | +0.0047 (+0.43%) |
| Poisson Regression, `alpha=0.0001` (the Poisson candidate analysis) | 1.1385 | +0.0362 (+3.28%) |
| Decision Tree, `max_depth=8, min_samples_leaf=20` (the Decision Tree tuning analysis) | 1.2541 | +0.1518 (+13.77%) |
| Random Forest, `max_depth=None, min_samples_leaf=20` (the Random Forest tuning analysis) | 1.3503 | +0.2480 (+22.50%) |
| `gradient_boosting` (the gradient-family comparison) | 1.5407 | +0.4384 (+39.77%) |

*Out-of-fold exposure-weighted MAE on the development folds, from `unified_development_model_comparison_202507.md` (the reviewed V2 rebaseline). A positive delta is worse than the benchmark. No candidate posts a negative delta.*

**No tuned candidate beats the lookup table.** The benchmark ranks first outright, and the reviewed V2 rebaseline applies a predeclared fold-variability heuristic to the closest contender rather than leaving the gap to interpretation: the threshold for a near-tie is 10% of the candidate's own fold standard deviation, here 0.0437, and the observed difference of 0.0047 falls an order of magnitude inside it. The frozen conclusion is therefore that the development evidence does not establish a meaningful improvement over the benchmark in either direction. That a 200-iteration boosted ensemble is practically indistinguishable from a stratified average is a finding about the signal available at this grain, not a defect in the tuning, and it is **Supported**.

The direction of that tiny delta deserves one note of caution in its own right. It reversed under the reviewed V2 rebaseline, having previously favored `hgb_poisson` by a similarly negligible margin. A quantity that changes sign when the underlying snapshot is rebuilt is not measuring a stable difference between the two approaches, which is precisely what the near-tie heuristic exists to formalize. Neither the earlier sign nor the current one should be quoted as a finding; the near-tie is the finding.

**Dispersion moves in the opposite direction from the mean.** `hgb_poisson` has the better average and the worse spread: CV std 0.4373 against 0.3355, and a fold range of 1.2916 against 0.9357. Its per-fold scores swing from 0.5739 on fold 0 to 1.8655 on fold 3, a factor of roughly three across municipality groups. Both families peak on fold 3, which points to a property of that fold's municipalities rather than to instability in either algorithm, but the more flexible model is the one that swings more between the easy and the hard folds. On the evidence available, the better mean and the worse worst case belong to the same model, and a selection decision that weighted stability differently could reasonably prefer the steadier candidate. Resolving that trade-off is §4.5's decision, not this document's.

**The two families overfit to a comparable degree, and the more accurate one slightly more.** Train-to-validation gaps are +0.7450 for `hgb_poisson` and +0.6584 for `gradient_boosting`. The accuracy advantage therefore does not come from better generalization behavior in the usual sense; both families fit their training folds substantially closer than their validation folds, and `hgb_poisson` is the wider of the two by 0.087 MAE. Its much lower training error (0.3620 against 0.8823) moves both ends of the comparison down together. For context, the benchmark's own gap is +0.7692, wider than either gradient family, so a large train-to-validation gap is a property of this problem at this grain rather than something the boosted models introduce.

**The `fit_*` columns must not be read as performance.** The committed export carries six `fit_*` columns produced by refitting each winner on the full development set and scoring it on those same rows. They are in-sample by construction and optimistic, and the notebook labels them "for reference only, do not rank on them." Two of them are nonetheless informative about the problem rather than the models: even in-sample, `fit_r2` reaches only 0.0988 for `hgb_poisson` and 0.0918 for `gradient_boosting`, and `fit_rmse` sits near 32 for both. A model explaining under 10% of the variance of the unweighted target on its own training rows, while posting an exposure-weighted MAE near 1.0, is a reminder that the two numbers describe different things: the headline metric is exposure-weighted and the R-squared is not, so strata with few beneficiaries carry far more influence in the latter. Quoting the favorable metric without the unfavorable one would misrepresent the frozen result.

**The sealed holdout was not touched by this comparison.** Both families were tuned and ranked on development folds only, with the boundary re-verified before any fit. The ranking above is consequently a development-fold ranking and not a final, unbiased performance estimate. Section 4.4.7 of `documentation.md` remains the place where a holdout-scored comparison would belong. See this document's §4.4 for a frozen-set inconsistency on exactly this point.

### 3.3 Evidence status

| Claim | Status | Basis |
|---|---|---|
| `hgb_poisson` outperforms `gradient_boosting` under the shared protocol | **Supported** | CV test MAE 1.1070 vs 1.5407; `hgb_poisson` wins all 5 folds; worst `hgb_poisson` config (1.1716) beats best `gradient_boosting` config (1.5407) [38] |
| Both families were scored under identical folds, seed, guard, and metric | **Supported** | Same `tune_from_v2_frame` call, `RANDOM_STATE`, 5-fold municipality `GroupKFold`, `exposure_weighted_mae` [38,39] |
| The best gradient model is effectively tied with the stratified-rate benchmark | **Supported** | 1.1070 vs 1.1023, a 0.0047 MAE difference against a 0.0437 near-tie threshold (the reviewed V2 rebaseline) [38,39] |
| Any tuned candidate beats the stratified-rate benchmark | **Not supported** | The benchmark ranks first; every candidate's delta is positive, from +0.0047 to +0.4384 (the reviewed V2 rebaseline) |
| The sign of the `hgb_poisson`-to-benchmark delta is a stable result | **Not supported** | It reversed under the reviewed V2 rebaseline; the near-tie, not the direction, is the finding |
| `hgb_poisson` is the more fold-dispersed of the two | **Supported** | CV std 0.4373 vs 0.3355; fold range 1.2916 vs 0.9357 [38] |
| The two families overfit comparably, with `hgb_poisson` marginally wider | **Supported** | Train-val gap +0.7450 vs +0.6584; the benchmark's own gap is wider still at +0.7692 [38] |
| The Poisson loss is the cause of the advantage | **Unresolved** | Loss, splitter, early stopping, and search grid all differ at once; no single-variable ablation exists [38] |
| The `fit_*` metrics indicate real predictive performance | **Not supported** | In-sample refit on the rows fitted, optimistic by construction; notebook marks them reference-only [38] |
| `hgb_poisson` is the project's final model | **Unresolved** | Development-fold ranking only; sealed holdout untouched; final selection is §4.5's scope |

---

## 4. Remaining Limitations

The limitations below are the ones that survive the frozen analyses and constrain how any result in this project should be read. They are grouped by kind, because they carry different consequences: a pending decision can be closed by the team, a data constraint cannot be closed at all within this dataset, and an artifact discrepancy is a reconciliation task with a definite answer that no frozen artifact currently provides.

### 4.1 Open team decisions

**The `valid zeros` question is still pending, and it is the largest open item in the project.** [evidence_framework_4_4.md](evidence_framework_4_4.md) records the decision as undecided, with neither owner nor date. The frozen arithmetic is stark: the full grid of 7 states x 5 categories x 5 age buckets x 2 sexes contains 350 possible strata, `training_table` holds 143 of them, and **207 strata (59.1% of the grid) are absent**. All 70 demographic cells have a denominator, so every one of those 207 is a stratum with a known beneficiary population and no observed claim event. The two readings on the table lead to different projects: if they are genuine zero demand, the training table must be rebuilt from all 350 strata, which changes the split and every metric already quoted in §4.3 and §4.4; if they are unreported or unobservable, they stay out and the model is documented as estimating demand only for strata that already show at least one claim event. Until this is recorded, §4.4 must describe the training table as "observed claim strata only (143 of 350)" and must not state that zeros were retained. **Unresolved**, and blocking for any partner-facing statement about coverage.

**The rubric behind the criterion-to-evidence map is uncited.** The evidence framework's §3 carries `the course-supplied Artifact 7 rubric` and notes that the rubric is not stored in the repository, so the map cannot be checked for completeness. A related open point sits under criterion 2b, where the criterion is written as applying to all three models but the Regression baseline has no hyperparameter search. **Unresolved**.

### 4.2 Data constraints that cannot be closed within this dataset

**No ground truth exists for the target.** Risk **R04** states it directly: the true provider-level number and allocation of potential patients in the non-verticalized market are not observed. Strong metrics against `demand_rate` demonstrate that a model reproduces held-out values of a proxy, not that its predictions are clinically or commercially accurate. **Proxy**, permanently, unless an external validation source is obtained.

**The target counts claim events, not patients.** The frozen definition fixes `claim_count` as distinct `ID_EVENTO_ATENCAO_SAUDE` values, an event-based claims measure with no externally verified ground truth, and risk **R02** carries the same caution. One patient generating several events and several patients generating one each are indistinguishable at this grain. **Proxy**.

**Single-month coverage.** Treated in full in §2 above. **Unresolved** for anything temporal.

**Regional scope.** Every analysis runs on the seven North Region states. Hypothesis 2's comparison sample (BA, GO, MG, RS) was chosen to keep data volume manageable rather than by a formal per-state representativeness criterion, so a different state per region could shift the pooled comparison rate. Nothing in the frozen set supports extending any finding to other Brazilian regions. **Unresolved** beyond the North.

**Small cells persist after every grouping decision.** Age brackets were collapsed from 13 to 5, and three sparse care categories were grouped into `other_procedural`, precisely to reach reliable cell counts. Even so, `other_procedural` holds 12 strata in the V1 table, Hypothesis 1's youngest bucket rests on 65 events, and Hypothesis 3's `Not integrated` group on 1,558. Risk **R10** applies throughout: percentages computed within these groups should not be presented with more precision than their denominators support. **Supported** as a caution; the underlying counts are frozen facts.

### 4.3 Structural limitations of the current comparison

**Two modeling grains coexist and their metrics are not comparable.** §4.3 reports V1: 143 state-level strata, a 70/15/15 random split, and metrics on `demand_rate`, where Random Forest reaches test MAE 4.18. §4.4 reports V2: a municipality-level table, 5-fold municipality `GroupKFold`, and exposure-weighted MAE, where Random Forest reaches 1.3503. These numbers share a name and measure different things on different tables. Any summary placing 4.18 and 1.3503 in one table, or describing the second as an improvement on the first, would be wrong. **Supported** as a constraint; both sets of numbers are frozen and correct within their own grain.

**Model figures are snapshot-dependent, and the current snapshot is the rebaselined one.** the reviewed V2 rebaseline rebuilt `modeling_dataset_v2_202507.csv` from the reviewed ANS source snapshot, and every candidate's score moved: Random Forest went from 1.4144 to 1.3503, `hgb_poisson` from 1.0101 to 1.1070, and the benchmark from 1.0110 to 1.1023. The selected configurations moved too, with `hgb_poisson` switching from `learning_rate=0.1` to `0.05`. Any figure quoted from a pre-rebaseline export is stale, and the rebuild is reproducible via `pixi run rebuild-modeling-v2` and `pixi run reproduce-art7` rather than being a one-off. **Supported** as a constraint on how these numbers are cited.

**Several §4.4 subsections remain unwritten and no final selection exists.** Subsections 4.4.1, 4.4.5, and 4.4.7 are still empty headings, and §4.5 holds its template block. The picture has improved since this document was first drafted: §4.4.6's summary now carries tuned results for all three families rather than "to be fixed" placeholders, the Decision Tree is tuned (the Decision Tree tuning analysis), and the reviewed V2 rebaseline produces a unified development-only comparison across all five candidates. What that comparison explicitly does not do is select: it is scored on development folds only, and it records `sealed_holdout_used: False` for every row. No candidate has been selected as final, and the sealed holdout remains unopened. **Unresolved**.

### 4.4 Discrepancies between frozen artifacts

One item remains open. Three others that an earlier draft of this document recorded were resolved by the reviewed V2 rebaseline before this section was finalized, and are listed at the end for traceability rather than as live issues.

The open item carries two labels, because the observation and its resolution are different claims. The *discrepancy itself* is **Supported**: it is readable directly off two committed artifacts that disagree, and no judgment is needed to see it. *Which side is correct*, or what should be done about it, is **Unresolved**, because settling it requires executing code, which is outside this task's scope. Reporting the discrepancy is not a stance on its resolution.

**The manifest-backed half of the holdout guard appears inert on the real V2 frame.** `verify_holdout_boundary` returns the size of the union of two sealed sets, the split manifest's and the caller's. The notebook prints the authoritative manifest set as **93 municipalities**, and `rf_frozen_config.json` records `"sealed_holdout_municipalities_verified": 186`. Since 186 is exactly 93 + 93, the two sets share no element, which implies the manifest's ids and the frame's `CD_MUNICIPIO_BENEFICIARIO` values are not comparable as written, most plausibly a dtype or zero-padding mismatch, given that the manifest is read with `dtype={GROUP_COLUMN: str}`. The guard still blocks leakage, because the caller-supplied set is derived from the same frame and does match. What does not currently hold is the defense-in-depth property the function's own docstring claims, that the manifest is "applied even when the caller passes an empty or wrong set." Confirming this requires executing code and is therefore outside this task's scope; the arithmetic above is what the frozen artifacts show. The 93-against-186 arithmetic is **Supported**. Whether the manifest check is in fact inert on the real frame is **Unresolved** until someone runs it.

#### Resolved before this section was finalized

These three are recorded because an earlier draft reported them as open, and a reader comparing drafts should be able to see what happened to them. All three are **Supported** as having been resolved; none needs further action.

**Asymmetric sealed-holdout handling, resolved.** An earlier snapshot had the Poisson candidate cell printing a holdout score (`exposure_weighted_mae=0.7742`) while the Random Forest recorded `"sealed_holdout_used": false`, leaving the candidates on unequal footing. That score is no longer produced anywhere in `7_model_comparison.ipynb`, and the reviewed V2 rebaseline's unified comparison records `sealed_holdout_used: False` for every row, stating that the holdout "remains unopened and unscored by this section." The candidates are now on equal footing.

**Row counts, reconciled.** An earlier snapshot printed "kept 15,810 development rows, excluded 4,045," which summed to 19,855 against the 19,880 quoted in §4.4.2, leaving 25 rows in neither partition. On the rebaselined table the framework prints 15,835 development rows and 4,045 sealed-holdout rows, which sum exactly to 19,880. The gap is closed.

**Poisson candidate prose figures, superseded.** An earlier draft noted that the Poisson candidate commentary quoted `1.0911` and `1.0914` where its own cells output `1.0920` and `1.0928`. The Poisson section has since been re-run on the rebaselined snapshot and now selects `alpha=0.0001` at `cv_test_mae=1.1385`, so both the prose and the figures it disagreed with have been replaced.

### 4.5 The partner-facing subset

[evidence_framework_4_4.md](evidence_framework_4_4.md) defines *partner-facing limitations* as those meaningful and communicable to a non-technical business audience, as distinct from internal technical ones. Applying that filter, five of the items above belong in partner materials, and they can be stated without any modeling vocabulary:

1. **The model describes one month.** All results come from July 2025, and nothing in the analysis shows whether other months look the same.
2. **It counts claims, not patients.** The underlying measure is billed healthcare events, so one patient with several events is not distinguishable from several patients with one each.
3. **There is no verified answer to check against.** No source gives the true number of potential patients per provider, so accuracy is measured against an observable stand-in rather than against truth.
4. **Roughly three fifths of the possible patient groups show no claims at all.** 207 of 350 possible combinations of state, service, age, and sex have a covered population but no observed event, and the team has not yet decided whether those represent genuine zero demand or missing data. This is the open item most likely to change the reported numbers.
5. **The scope is the North Region.** Findings should not be extended to other regions without new data.

The items in §4.3 and §4.4 above are internal: they concern how the project's own artifacts are reconciled and do not change what the partner should understand about the model's reach.

### 4.6 Evidence status

| Claim | Status | Basis |
|---|---|---|
| 207 of 350 possible strata (59.1%) are absent from `training_table` | **Supported** | Grid arithmetic in [evidence_framework_4_4.md](evidence_framework_4_4.md); all 70 demographic cells carry a denominator |
| Those 207 strata represent genuine zero demand rather than missing data | **Unresolved** | Team decision recorded as pending, with neither owner nor date |
| The criterion-to-evidence map is complete against the rubric | **Unresolved** | `the course-supplied Artifact 7 rubric`; the rubric is not stored in this repository |
| `demand_rate` measures true patient demand | **Proxy** | R04; no observed provider-level ground truth exists for the target |
| `claim_count` counts patients | **Proxy** | Frozen definition counts distinct `ID_EVENTO_ATENCAO_SAUDE` events, not people; R02 |
| Results hold outside July 2025 | **Unresolved** | Single reference month; see §2 of this document |
| Results extend beyond the North Region | **Unresolved** | Seven North states only; H2's comparison sample (BA, GO, MG, RS) is a convenience sample [36] |
| Percentages within the smallest groups should be read with caution | **Supported** | `other_procedural` 12 strata, H1's youngest bucket 65 events, H3's `Not integrated` 1,558 events; R10 |
| V1 and V2 metrics are comparable to one another | **Not supported** | Different grain, split, and target scaling; test MAE 4.18 and exposure-weighted MAE 1.3503 measure different things on different tables |
| Candidate figures are stable across dataset snapshots | **Not supported** | Every score and two selected configurations moved under the reviewed V2 rebaseline |
| A final model has been selected | **Supported** | §4.4.5 records the frozen decision (no tuned candidate clears the predeclared margin on the development folds or the sealed holdout, so the stratified-rate benchmark is the recommended MVP estimator) and §4.5 justifies it |
| The §4.4 holdout-guard discrepancy exists as described | **Supported** | 93-municipality manifest against a 186 union count, readable off two committed artifacts |
| Whether the manifest check is genuinely inert | **Unresolved** | Confirming it requires executing code, outside this task's scope |
| The three other discrepancies an earlier draft reported are still open | **Not supported** | All three were resolved by the reviewed V2 rebaseline; see §4.4 |

---

## 5. Evidence Register

Every claim in this document traces to one of the artifacts below. All were committed before this write-up began; none was produced, re-run, or modified for it.

| Artifact | Used for |
|---|---|
| `notebooks/5_hypotheses.ipynb` [36] | Hypothesis 3 contingency table, chi-square and Cramér's V, modality mapping, known-limitations list (§1) |
| `documents/documentation.md` §4.2.1 | `DT_REALIZACAO` cardinality and column inventory (§2) |
| `documents/documentation.md` §4.2.2 | Exclusion of `DT_REALIZACAO` from the feature matrix (§2) |
| `documents/documentation.md` §4.2.3 | Frozen Hypothesis 3 table and its published caveats (§1), Hypothesis 2 framing (§2) |
| `documents/documentation.md` §4.3(a), §4.3(b) | Random-split rationale, V1 split and metrics, `NM_MODALIDADE` exclusion (§1, §2, §4) |
| `documents/documentation.md` §4.4.2, §4.4.4, §4.4.5 | V2 protocol, sealed-holdout description, Random Forest write-up, row counts (§3, §4) |
| `documents/extras/evidence_framework_4_4.md` | Frozen terminology, the V2 `valid zeros` decision (which replaced the V1 143/350 open decision), partner-facing definition (§2, §4) |
| `documents/extras/temporal_coverage_audit.md` (the temporal-coverage audit) | Primary evidence for temporal coverage: the line-by-line period audit, the month-only `DT_REALIZACAO` granularity, and the wording constraints (§2) |
| `assets/model_comparison/results/unified_development_model_comparison_202507.md` (the reviewed V2 rebaseline) | Cross-candidate ranking, benchmark deltas, the near-tie heuristic, and the development-only/`sealed_holdout_used` status (§3, §4) |
| `notebooks/7_model_comparison.ipynb` [38] | Gradient-family comparison and fold table, the Poisson candidate analysis Poisson outputs, the stratified-rate benchmark analysis benchmark value, holdout guard and `prepare_features` (§1, §3, §4) |
| `src/evaluation/evaluation_benchmark.py` [39] | Shared metric definitions and the stratified-rate benchmark (§3) |
| `assets/model_comparison/results/gradient_family_comparison_202507.md` | Gradient comparison table including the `fit_*` columns (§3) |
| `assets/model_comparison/results/rf_frozen_config.json`, `rf_frozen_config.md` | Random Forest frozen configuration, `sealed_holdout_used`, municipalities-verified count (§3, §4) |
| `assets/model_comparison/results/rf_tuning_fold_dispersion.md`, `rf_tuning_complexity_evidence.md` | Random Forest dispersion and complexity evidence (§3) |
| `assets/hypotheses/03_modality_x_category_h3.png` | Hypothesis 3 figure (§1) |
| `assets/model_comparison/figures/ranking_submission_202507_gradient_family_comparison.png`, `overfitting_submission_202507_gradient_family_overfitting.png` | Gradient-family ranking and overfitting figures (§3) |
| `documents/documentation.md` §4.1.5.4, §4.1.5.5 | Risks R02, R04, R10 and opportunity O04 (§2, §4) |

Citation numbers in square brackets follow the Vancouver sequence already established in §6 of `documentation.md`. No new source is introduced by this document, so the sequence is unchanged and still ends at [39].

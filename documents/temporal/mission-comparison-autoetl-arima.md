# Temporal Forecasting Extension — Plan v3

**Status:** draft pending freeze (see section 13).
**Supersedes:** v1 (original plan) and v2 (consolidated with gates).
**Golden rule:** no value in this document marked `[FILL IN]` may be defined after any run on validation or final data.

---

## 1. Objective, central question and primary hypothesis

The current official model is the **stratified-rate benchmark**. The goal is not to replace it prematurely, but to determine whether classical temporal models add predictive value and whether they should become an official component.

Pablo's earlier result (AutoETS performing well) is an **unverified exploratory signal**. His implementation, data selection and weighting are unrecoverable. This study neither confirms nor refutes it: it only **attempts to independently replicate the hypothesis**.

**Central question.** Under what conditions do classical temporal models provide statistically and practically significant improvements over the benchmark, and can these improvements be reliably exploited through ensembles, hybrids or group-level model selection?

**Primary hypothesis (single).**
> H1: local AutoETS, in its default configuration, has a lower aggregate WMAE than the stratified-rate benchmark on the locked final period.

Everything else (AutoARIMA, ensembles, selectors, subgroups, variants) is **secondary and exploratory**, except for the pre-registered finalists (section 11).

---

## 2. Design principles

1. **Three chronological partitions**: development, validation and locked final. Each decision uses only the partition assigned to it.
2. **Identical protocol** for all models: same universe, target, horizon, windows, metric, weights, sanitization and fallback.
3. **Documented information set** for each model (section 5.1).
4. **Stopping is a valid outcome.** Gates prevent scope creep.
5. **No data-driven selection outside pre-fixed rules.**
6. **Honesty about uncertainty**: few windows imply weak inference, and the plan says so.

---

## 3. Data and diagnostics (E0)

Before fixing thresholds, document the following **using only data prior to the locked final period**:

- frequency, forecast horizon and exact target definition (rate, count or volume);
- distribution of series lengths;
- share of zeros and of intermittent series (ADI and CV², or an equivalent criterion);
- missing values and their handling;
- concentration of WMAE weight (how many series account for 50% and 80% of the weight);
- existence of a natural hierarchy or clusters (category, region, stratum);
- new series (cold start) and series that disappear.

**WMAE weights.** They must be known **at the forecast origin** (e.g. historical volume, planned exposure). If the weight comes from the realized value in the forecast period, there is leakage and the metric must be redefined before any run.

The diagnostics decide: whether the intermittency model is included, the minimum history per model, the resampling unit, and the parameters in section 15.

---

## 4. Temporal split

```text
 history ──► | DEVELOPMENT (D1..Dn)     | VALIDATION (V1..Vm) | LOCKED FINAL |
               weights, rules, selector    gates and comparison  single evaluation
```

- **Always chronological order.** No random validation.
- **Rolling-origin windows** with the same horizon `H`. The step between origins must be **≥ H**, so that forecast periods do not overlap (overlapping errors are correlated and inflate confidence).
- **Origins covering distinct seasonal phases**, so the result does not depend on one point of the cycle.
- **Development**: learn ensemble weights, selection rules and auxiliary thresholds, and choose variants.
- **Validation**: evaluate gates and compare candidates. **Never tune anything based on it.** If anything is adjusted after seeing validation, that window becomes development and the study loses independence; in that case, record the change and accept that the locked final is the only honest test.
- **Locked final**: used exactly once, at the end, for the pre-registered finalists.
- Optional refit of ensemble/selector parameters on development + validation before the final, **only** if the procedure is pre-specified.

---

## 5. Candidate models

### 5.1 Information set

| Model | Fit level | Information used |
|---|---|---|
| Stratified-rate (benchmark) | Stratum (pooling across series) | `[DOCUMENT: strata, exposure, covariates]` |
| Naive | Series | Last value |
| Seasonal naive | Series | Value from the same point of the previous cycle |
| AutoETS | Series | The series' own history |
| AutoARIMA | Series | The series' own history |
| Croston/TSB (conditional) | Series | The series' own history, for intermittent series |

The benchmark borrows strength across series and the local models do not. This asymmetry is recorded and discussed in the report, and motivates the hierarchical variants below.

### 5.2 Main round (E1)

1. Stratified-rate
2. Naive
3. Seasonal naive (where eligible)
4. AutoETS
5. AutoARIMA
6. Croston/TSB, **only** if the diagnostics show a relevant share of intermittent series
7. **Simple 50/50 average of benchmark and AutoETS**, with no parameters to tune (simple combinations are often hard to beat and consume no degrees of freedom)

### 5.3 Hierarchical variants (enter validation as secondary candidates)

- **V-H1, top-down by stratum:** fit the temporal model on the **aggregated stratum series** (less noise) and distribute to individual series by their estimated share (historical or from the benchmark).
- **V-H2, benchmark level + temporal shape:** keep the stratified rate as the level and use the stratum's temporal model only for trend and seasonality (multiplicative factor). The final specification depends on how the benchmark is built (open question 1).
- **Optimal reconciliation (e.g. MinT):** only in E6, if V-H1 or V-H2 show signal.

### 5.4 Objective variant (secondary)

ETS and ARIMA produce mean forecasts, while WMAE is minimized by the median. Evaluate as a variant the **median forecast** (0.5 quantile of the model's intervals) to measure how much of the result comes from the mismatch between objective and metric.

### 5.5 Outside the main round

- **Manual ARIMA:** only in E6 and only if AutoARIMA is competitive.
- **Transformations** (log, Box-Cox): separate variants, in E6, never applied by default.

---

## 6. Eligibility, sanitization and fallback

### 6.1 Eligibility (assessed at each window's origin)

| Component | Rule |
|---|---|
| Seasonal (seasonal naive, seasonality in ETS/ARIMA) | ≥ `[FILL IN]` complete seasonal cycles (reference: 2) |
| Non-seasonal ETS/ARIMA | ≥ `[FILL IN]` observations |
| Below the minimum | Receive the benchmark forecast |

### 6.2 Sanitization (part of the protocol, identical for all models)

Defined **before** looking at results:

- clip forecasts at zero if the target cannot be negative;
- sanity cap: a forecast > `k` × the series' historical maximum is treated as invalid (`k` in `[FILL IN]`);
- non-finite forecasts (NaN, infinity) are invalid;
- model configuration: library default; any restriction (e.g. damped trend) is a secondary variant.

### 6.3 Failures and fallback

- **Failure** = fitting error or invalid forecast under the rules in 6.2. **Ineligible** = does not meet the minimum in 6.1.
- **Primary scenario:** failure or ineligibility → benchmark forecast. Keeps the same series universe for all models.
- **Sensitivity scenario:** WMAE restricted to the series where the model fitted successfully, compared with the benchmark **on those same series**.
- Report, per model and per window, the count and percentage of failures and ineligible series.

### 6.4 Universe and cold start

- Universe of each window = series active at the origin.
- Series without the minimum history, or that appear after the origin, are covered by the benchmark and reported separately.
- Comparisons **across windows** also use a **common subset** of series present in all windows, in addition to the full universe.

---

## 7. Target and metrics

### 7.1 Primary metric

```text
WMAE = Σ_i w_i · |y_i − ŷ_i|  /  Σ_i w_i        (ratio of sums, "pooled")
```

with `w_i` known at the origin (section 3). Also report the weighted per-series mean, to show whether the two readings diverge.

### 7.2 Complementary metrics

- **Relative improvement:** `(WMAE_base − WMAE_model) / WMAE_base`.
- **MASE** (scaled by the in-sample naive error) and **RelMAE** (geometric mean of the per-series ratio between model and benchmark errors): scale-free metrics, so that large series do not dominate the reading.
- **Per-series win rate** against the benchmark, in two versions: **unweighted** and **weighted by `w_i`**. Ties (`|error difference| ≤ ε`, with `ε` in `[FILL IN]`) count as 0.5 and are reported separately.
- **Distribution of per-series improvements** (quantiles, tails).
- **Gain concentration:** share of the total improvement coming from the top 5% of series.
- **Error by horizon** `h = 1..H`. ETS tends to do better at short horizons and the benchmark at long ones.
- **Consistency across windows:** in how many windows the model wins.
- **Cost:** fit time, inference time, memory, scalability with the number of series.
- **Failures and ineligible series** (section 6.3).

Prediction intervals are outside the core (E6).

---

## 8. Statistical inference

Defined before execution.

- **Resampling unit:** the series (or the cluster, if there is a natural grouping).
- **Known problem:** series share common shocks over time (holidays, campaigns, regimes). Resampling only series treats them as independent and **makes the interval too narrow**.
- **Primary CI:** cluster bootstrap over series. With `m ≥ M_min` windows (`[FILL IN]`), also resample **blocks of windows** (two-way bootstrap). With fewer windows, the CI is reported as **conditional on the observed windows**, and consistency across windows (section 11, criterion 3) carries the temporal evidence.
- **Variability across windows:** always reported explicitly (improvement per window), regardless of the bootstrap.
- **Diebold-Mariano:** complementary only, on per-window aggregates, since it ignores dependence across series.
- **Multiple comparisons:** finalists (section 11) are subject to Holm correction. Subgroup analyses (E3) use a **closed list** of characteristics defined in E0, are labeled exploratory and, if formal tests are run, apply FDR.

---

## 9. Stages and gates

| Stage | Content | Data used | Gate to proceed |
|---|---|---|---|
| **E0** | Diagnostics and protocol freeze | History before the final | Protocol committed and tagged (section 13) |
| **E1** | Main round (5.2) over all windows | Development and validation | See gate below |
| **E2** | Error, win rate, horizon, failures, cost, robustness | Validation | Consistent signal in ≥ 2/3 of validation windows |
| **E3** | Series characterization (closed list) | Development to discover, validation to confirm | Patterns that repeat across distinct windows |
| **E4** | Ensemble with global weights | Weights on development, test on validation | Ensemble ≥ best individual **and** ≥ simple average |
| **E5** | Group-level selector | Rule on development, test on validation | Only if E3 showed clear patterns; beats the ensemble |
| **E6** | Optional extensions | As demanded | — |
| **Final** | Locked evaluation of finalists | Final | Adoption rule (section 11) |

**Gate E1 → E2 (quantitative, no segment analysis).** At least one temporal candidate (individual, hierarchical variant or 50/50 simple average) has an aggregate relative WMAE improvement `> g%` (`g` in `[FILL IN]`) in at least 2/3 of the validation windows.

If no candidate passes, the study ends with outcome B (section 14). There is no "wins in some segment" gate, since some segment always wins by chance.

---

## 10. Ensemble and selection

### 10.1 Ensemble (E4)

- Weights **non-negative and summing to 1**, learned on development to minimize WMAE.
- With shrinkage towards equal weights.
- Always compare with the **simple average**.
- Evaluate on validation.

### 10.2 Group-level selector (E5)

- Selection **by group of series** defined by characteristics, **not by individual series** (noisy with few windows).
- Simple, interpretable rule (threshold table or shallow tree), trained on development with chronological validation.
- Fallback is always the benchmark.
- Per-series selection: exploratory analysis only, never an adoption candidate.

### 10.3 Segment rule (overlay)

Any rule of the form "use model X on segment S" is **defined on development, tested on validation and re-evaluated on the final as a pre-specified rule**. Choosing segments by looking at validation or the final is data-driven selection (winner's curse) and is prohibited.

---

## 11. Adoption rule

Before the final, **at most `F` finalists** (`[FILL IN]`, reference: 3) are pre-registered in the frozen document. Each finalist is evaluated **once** on the final period, with Holm correction across them.

A finalist may be adopted if, on the final period:

1. **Lower bound of the CI** of the relative WMAE improvement ≥ **X%** (merges statistical and practical significance into a single criterion).
2. Win rate ≥ **Y%**, both weighted and unweighted.
3. Advantage reproduced in ≥ **K of N** validation windows, with the same sign on the final.
4. Failures + ineligible ≤ **Z%** with the fallback active.
5. Gain not concentrated: the top 5% of series account for ≤ **C%** of the improvement.
6. No degradation by horizon: no relevant horizon worse than the benchmark by more than **δ%**.
7. Computational cost ≤ budget **T**.
8. Segment rules (if any) pre-fixed and validated on the final.

**Recommended adoption mode:** the benchmark remains official. The candidate first enters as an **overlay** on the pre-fixed segments, in shadow mode (section 12), and only afterwards, if performance holds, may it fully replace the benchmark.

---

## 12. Operational architecture

```text
                      Series active at origin
                               │
               ┌───────────────┼────────────────┐
               ▼               ▼                ▼
          Eligibility     Characteristics    Cold start
          (6.1)           (history)          (benchmark)
               │               │
      ┌────────┼────────┐      │
      ▼        ▼        ▼      ▼
   AutoETS  AutoARIMA  Benchmark   ──►  Ensemble / Group-level selector
      │        │        │                        │
      └────────┴────────┴──► Sanitization (6.2) ◄┘
                               │
                      Failure? ──► fallback: benchmark
                               │
                         Final forecast
                               │
                    Monitoring and logging
```

- **Refit cadence:** refit models every forecast cycle; re-estimate weights and selector every `R` cycles (`[FILL IN]`).
- **Monitoring:** rolling WMAE of the candidate vs the benchmark, failure rate, drift in series characteristics, threshold alerts.
- **Champion/challenger:** the candidate runs in **shadow mode** for ≥ `S` cycles (`[FILL IN]`) before any official effect.
- **Rollback:** revert to the benchmark if the candidate is worse than it by more than `ρ%` for `m` consecutive cycles.
- **Permanent fallback:** the benchmark is always available and computed.
- **Versioning:** model, weights, selection rule and data recorded per cycle.

---

## 13. Reproducibility and lock

- Environment with **pinned versions** (e.g. statsforecast), recorded seeds.
- Output saved per **series × window × horizon** in columnar format.
- **A single script** that regenerates all report tables.
- **Hash of the data** for each partition.
- **Protocol freeze:** git commit and *tag* (e.g. `protocol-v3-frozen`) with every `[FILL IN]` resolved **before** any run on validation or final data.
- **Technical lock on the final:** final-period data stored separately, accessed only by a final evaluation script that runs once, with access logging.
- Deviations from the protocol, if any, are recorded in a deviations file with date and justification.

---

## 14. Possible outcomes

| Outcome | Meaning | Consequence |
|---|---|---|
| **A** | A temporal model clearly wins | Adoption candidate (via overlay and shadow mode) |
| **B** | The benchmark remains better | Temporal models become exploratory baselines; Pablo's hypothesis is **not replicated** |
| **C** | Wins by segment | Overlay or group-level selection |
| **D** | Ensemble beats everything | Ensemble with global weights as candidate |
| **E** | Hierarchical hybrid (V-H1/V-H2) wins | Candidate with the benchmark as its base |

---

## 15. Parameters to fill in at E0

| Parameter | Meaning | Value |
|---|---|---|
| `H` | Forecast horizon | `[FILL IN]` |
| Step | Distance between origins (≥ `H`) | `[FILL IN]` |
| `N_dev`, `N_val` | Number of development and validation windows | `[FILL IN]` |
| `M_min` | Minimum windows for two-way bootstrap | `[FILL IN]` |
| Min. observations | Non-seasonal eligibility | `[FILL IN]` |
| Min. seasonal cycles | Seasonal eligibility | `[FILL IN]` (ref.: 2) |
| `k` | Sanity cap (× historical max) | `[FILL IN]` |
| `ε` | Tie tolerance in win rate | `[FILL IN]` |
| `g` | Minimum improvement to pass gate E1 | `[FILL IN]` |
| `F` | Maximum number of finalists | `[FILL IN]` |
| `X` | Minimum improvement (CI lower bound) | `[FILL IN]` |
| `Y` | Minimum win rate | `[FILL IN]` |
| `K`, `N` | Windows in which the advantage reproduces | `[FILL IN]` |
| `Z` | Maximum failures + ineligible | `[FILL IN]` |
| `C` | Maximum gain concentration (top 5%) | `[FILL IN]` |
| `δ` | Maximum degradation by horizon | `[FILL IN]` |
| `T` | Computational budget | `[FILL IN]` |
| `R`, `S`, `ρ`, `m` | Refit cadence, shadow cycles, rollback trigger | `[FILL IN]` |
| Replicates and CI level | E.g. 2,000 replicates, 95% | `[FILL IN]` |

---

## 16. Out of scope (declared)

- Global machine-learning models (e.g. boosting) and deep learning.
- Exogenous covariates in the temporal models.
- Formal probabilistic forecasting (intervals only in E6).

The study's conclusion applies to **classical local models and hybrids with the benchmark**, and must **not** be read as "temporal models don't help" in general.

---

## 17. Open questions (block the freeze)

1. **Benchmark:** which strata, what exposure, which covariates, how is pooling done? Defines 5.1, V-H1 and V-H2.
2. **WMAE weights:** where do they come from, and are they available at the origin?
3. **Target:** rate, count or volume? Is the forecast of a rate or of a volume?
4. **Frequency, horizon and typical series length**, and share of intermittent series.
5. **Natural hierarchy** among series (for the cluster bootstrap and V-H1).
6. **New series:** is the universe fixed or does it change? How to handle them in the final?
7. **Computational budget** (`T`) and how often forecasts are produced.

---

## 18. Version history

| Point | v1 | v2 | v3 |
|---|---|---|---|
| Scope | Six phases without gates | Stages with gates | Quantitative gates, no segment analysis |
| Manual ARIMA | In Phase 1 and deferred (contradiction) | Conditional E6 | Kept in E6 |
| Simple benchmarks | Absent | Naive and seasonal naive | + simple 50/50 average |
| Partitions | Single backtests | Single backtests | Development / validation / final |
| Inference | Generic Diebold-Mariano and bootstrap | Bootstrap over series | Two-way bootstrap + variability across windows |
| Nature of the benchmark | Ignored | Ignored | Documented information set + hierarchical variants |
| Objective vs metric | Ignored | Ignored | Median variant, MASE/RelMAE |
| Adoption criterion | Loose thresholds | X% and CI separate | CI lower bound ≥ X% |
| Selection | Per series | Per group | Per group + pre-fixed segment rule |
| Hypothesis | Open | Open | Single primary H1 |
| Failures | Undefined | Fallback | Sanitization in protocol + sensitivity |
| Operations | Absent | Absent | Refit, shadow mode, rollback |
| Final lock | Commitment | Commitment | Technical lock + git tag |

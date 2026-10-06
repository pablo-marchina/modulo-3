# Draft: Hypothesis Verdicts for §5 (H1, H2, H3)

Draft block for §5. It does not edit §4.2.3 or §5. When §5 is finalized, paste the "Draft block" section below into it and refresh only the numbers marked **[model-dependent]**: they come from the Artifact 7 model comparison and may change with the final model. All other numbers come from the frozen hypothesis tests in `notebooks/5_hypotheses.ipynb` [36] and do not depend on the model.

**What "accepted" means here.** Each hypothesis is stated as an association. A verdict of **Accepted** means the test rejects the null hypothesis of independence (or of equal rates) at any conventional significance level. The largest p-value below is the H1 permutation test's 0.0001, the smallest p-value the 9,999 shuffles can report; the largest chi-square p-value is 3.82 × 10⁻²⁴. It does not mean the causal story in §4.2.3 is proven. Each verdict says how far the evidence goes and stops there.

---

## Draft block

### Hypothesis verdicts

| Hypothesis | Verdict | Effect size | What the verdict does not cover |
|---|---|---|---|
| H1: age bracket is associated with treatment-stage category | **Accepted** | Cramér's V = 0.232 (non-screening), 0.0915 (all events) | Causality; patient-level behavior |
| H2: North Region's claim rate differs from a comparison sample's | **Accepted, narrowly** | Cramér's V = 0.0086 (negligible) | Hidden or suppressed demand in the North |
| H3: operator modality is associated with treatment-stage capture | **Accepted as an association** | Cramér's V = 0.195 | Vertical integration as the cause; modality as a model feature |

#### Hypothesis 1: Age Bracket and Treatment-Stage Category

**Verdict: Accepted.** Age bucket and treatment-stage category are associated, both within the non-screening events and across all events.

- Non-screening events: chi2 = 140.97, 12 degrees of freedom, p = 3.82 × 10⁻²⁴, N = 876 events, Cramér's V = 0.232. A permutation test with 9,999 shuffles agrees (p = 0.0001). 10% of expected cells fall below 5, none below 1.78 [36].
- All events, with `screening_imaging` as its own group: chi2 = 870.24, 16 degrees of freedom, p = 6.37 × 10⁻¹⁷⁵, N = 25,961 events, Cramér's V = 0.0915 [36].
- The screening share falls with every age bucket: 99.01% (`<40`), 98.03% (`40-49`), 96.47% (`50-59`), 93.22% (`60-69`), 87.38% (`70+`) [36].
- **[model-dependent]** In the feature-ablation study, removing `age_bucket` raises the exposure-weighted mean absolute error (MAE) by +67.20% on average (range +34.77% to +89.61%). All five candidate families get worse without it. It ranks third of four attributes, after `category` (+220.29%) and `SEXO` (+106.23%) [38].

**Scope.** The tests show an association between age and the category of claim, and the ablation shows the models depend on age to predict the claim rate. Neither shows that age causes the difference. Both are measured on claims, not unique patients.

#### Hypothesis 2: North Region Claim Rate Versus a Comparison Sample

**Verdict: Accepted, narrowly.** North Region's claim rate is lower than the comparison sample's, and the difference is not sampling noise. The difference is small.

- North Region: 1.095% (25,967 of 2,371,257 consultations). Comparison sample (BA, GO, MG, RS): 1.384% (207,096 of 14,965,711). The gap is 1.26× [36].
- chi2 = 1,286.44, N = 17,336,968, p = 9.98 × 10⁻²⁸². Cramér's V = 0.0086, which is negligible [36].
- For context only, the Instituto Nacional de Câncer (INCA) age-adjusted incidence gap for the same comparison is 1.65× (27.73 against a mean of 45.83 cases per 100,000 women) [32,36].
- **[model-dependent]** The model is trained on the North Region only, so the North-versus-comparison contrast is not a model input. The only geographic feature is the beneficiary state within the North. Removing it raises MAE by +8.35% on average (range -10.19% to +22.55%), makes four of the five families worse, and ranks last of four attributes [38].

**Scope.** H2 supports one claim: the North's claim rate really is lower. It does not show hidden or suppressed demand. The 1.26× claims gap and the 1.65× incidence gap measure different things (claims per consultation versus cases per 100,000 women), and no test here separates demand from provider network density, coding practice or plan mix.

#### Hypothesis 3: Operator Modality and Treatment-Stage Capture

**Verdict: Accepted as an association.** The non-screening share of events differs by modality group. The ordering matches the premise: `Not integrated` 0.58% (9 of 1,558), `Mixed / indeterminate` 1.56% (291 of 18,619), `Plausibly integrated` (Medicina de Grupo) 9.95% (576 of 5,790) [36].

- chi2 = 992.41, 2 degrees of freedom, p = 3.17 × 10⁻²¹⁶, N = 25,967 events, Cramér's V = 0.195 [36].
- Exposure-normalized comparison against the July 2025 beneficiary census: Medicina de Grupo holds 42.60% of active beneficiary links with a known modality but 22.30% of events, a representation gap of -20.31 percentage points. That is 673.95 events per 100,000 links, against 1,743.27 for the other modalities (ratio 0.39×) [38].
- By service, the gap runs in opposite directions. Medicina de Grupo's screening rate is lower than the other modalities' (606.90 against 1,717.78 per 100,000 links, 0.35×). Its rates are higher for `hormonal_targeted_therapy` (53.89 against 19.70, 2.74×) and `biopsy_diagnostic` (7.57 against 0.86, 8.76×) [38].

**Scope.** This evidence is consistent with the premise that non-integrated operators see less of the treatment journey, but it does not prove it. Modality is a modality-level proxy for vertical integration, not a per-operator ownership flag. The source of that mapping [33] studies operators in São Paulo, not the North. The design is correlational, and operator size, footprint, plan mix and coding practice are not controlled. Medicina de Grupo's high non-screening share has two sources: a higher treatment-stage rate and a lower screening rate per beneficiary link, so it should not be read as treatment capture alone. The `Not integrated` share rests on 9 events. Modality is an operator attribute, so this result supports the business premise and is not a model feature.

---

## Source check

Each number above, the file it comes from, and the matching value there. All values were checked against `develop` at `38c1127`.

| Number in the draft | Source file | Value in the source |
|---|---|---|
| H1 chi2, dof, p, N, V, permutation p, expected-cell shares | `notebooks/5_hypotheses.ipynb`, cell 4 output | chi2 = 140.97, dof = 12, p = 3.82e-24, N = 876, V = 0.232, 10% below 5, none below 1.78, permutation p = 0.0001 |
| H1 full-dataset chi2, dof, p, N, V | `notebooks/5_hypotheses.ipynb`, cell 9 output | chi2 = 870.24, dof = 16, p = 6.37e-175, N = 25961, V = 0.0915 |
| H1 screening share by bucket | `notebooks/5_hypotheses.ipynb`, cell 9 output | 99.01, 98.03, 96.47, 93.22, 87.38 |
| Ablation: age +67.20%, sex +106.23%, service +220.29%, state +8.35%, ranges, families worse | `assets/model_comparison/results/feature_ablation_by_group.md` | `mean_pct_change_mae` 67.20 / 106.23 / 220.29 / 8.35; min 34.77, -10.19; max 89.61, 22.55; `families_worse` 5/5, 5/5, 5/5, 4/5 |
| H2 rates, counts, 1.26× gap, chi2, N, p, V | `notebooks/5_hypotheses.ipynb`, cell 12 output | 1.095% (25,967 / 2,371,257), 1.384% (207,096 / 14,965,711), 1.26x, chi2 = 1286.44, N = 17,336,968, p = 9.98e-282, V = 0.0086 |
| H2 INCA incidence 27.73, 45.83, 1.65× | `notebooks/5_hypotheses.ipynb`, cell 13 output | 27.73, 45.83, 1.65x |
| H3 contingency table, chi2, dof, p, N, V | `notebooks/5_hypotheses.ipynb`, cell 18 output | 9 / 1,549 / 1,558 / 0.58; 291 / 18,328 / 18,619 / 1.56; 576 / 5,214 / 5,790 / 9.95; chi2 = 992.41, dof = 2, p = 3.17e-216, N = 25,967, V = 0.195 |
| Medicina de Grupo 42.60% of links, 22.30% of events, -20.31 pp, 673.95 vs 1,743.27, 0.39× | `assets/model_comparison/results/medicina_grupo_proxy_findings_202507.md` and `medicina_grupo_proxy_overall_202507.md` | 42.60%, 22.30%, -20.31 pp, 673.95, 1743.27, 0.39× |
| Medicina de Grupo service rates and ratios | `assets/model_comparison/results/medicina_grupo_proxy_service_contrast_202507.md` | screening 606.9043 / 1717.7787 (0.3533); hormonal 53.8927 / 19.6989 (2.7358); biopsy 7.5659 / 0.8640 (8.7570) |

The issue's "43% of links, 22% of events" are the rounded 42.60% and 22.30%. The draft uses the unrounded values. The Medicina de Grupo service-level non-screening counts (5 + 65 + 463 + 41 + 0 + 2 = 576) match H3's `Plausibly integrated` non-screening total.

Reference numbers follow `documentation.md` §6: [32] INCA 2023 estimate, [33] Albuquerque et al., [36] `notebooks/5_hypotheses.ipynb`, [38] `notebooks/7_model_comparison.ipynb`. No new sources are introduced.

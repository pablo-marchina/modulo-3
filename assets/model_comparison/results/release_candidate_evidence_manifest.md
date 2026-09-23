# Final Colab release-candidate evidence manifest

Assembly base: `origin/develop` at `5b51b91`.

This manifest records which evidence was available in the 2026-09-23 GitLab export used for the release-candidate assembly. It is intentionally conservative: an item is marked **missing** or **partial** rather than reconstructed from a different notebook state.

| Component | Source in export | Status | Release-candidate handling |
|---|---|---|---|
| Methodology narrative | `docs(#141)/colab-methodology-narrative` @ `887941c` | Available | Integrated into `notebooks/7_model_comparison.ipynb`. |
| Common evaluation / benchmark | `develop` / #145 | Available | Preserved; metric hierarchy and grouped validation remain unchanged. |
| Poisson Regression evidence | `develop` / #152 | Available | Preserved as source evidence; no model is retrained by the assembly task. |
| Gradient-family comparison | `develop` / #135 | Available | Existing frozen markdown/figures preserved. |
| Decision Tree tuning package | `feat(#154)/tune-decision-tree-candidate` @ `98c87cc` | Available in open MR | Frozen result tables/figure copied into the release-candidate evidence package. |
| Random Forest tuning package | `feat(#150)/tune-random-forest-candidate` @ `2490a09` | Available in open MR | Frozen result tables/figure copied into the release-candidate evidence package. |
| Medicina de Grupo proxy analysis | `feat/analyze-medicina-grupo-verticalization-proxy(#151)` @ `292c461` | Analysis code available; executed exports absent | Analysis integrated with the original interpretation guardrail; result generation remains data-dependent. |
| Tuesday-frozen unified development comparison | No dedicated frozen artifact/branch found in export | **Missing** | Not reconstructed from inconsistent notebook states. Release gate remains open. |
| Consolidated sealed-holdout evaluation for the selected/final candidate set | Only benchmark/Poisson holdout outputs are embedded in available notebooks | **Partial** | Existing evidence is preserved, but no final cross-candidate holdout table is invented. |
| Random Forest explainability (#155) | No branch/commit/result artifact found in export | **Missing** | Explainability integration point remains explicit and the release gate reports the missing artifact. |
| Feature-ablation evidence (#157) | Issue exists, but no implementation/result artifact found in export | **Missing** | Not synthesized or recomputed. |
| Partner-feedback interpretation (#156) | Branch exists but contains no task-specific commit beyond its base | **Missing/partial** | Medicina de Grupo proxy analysis is integrated; absent partner-review outputs are not invented. |

## Release rule

The notebook is a **release candidate**, not a sealed final artifact, until every required frozen evidence package exists. The assembly must never fill a missing evidence slot by retraining a candidate, rerunning hyperparameter search, deriving new holdout scores, or copying numerically incompatible results from another notebook state.

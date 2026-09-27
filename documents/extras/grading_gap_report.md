# Grading and evidence completeness report

Artifact 7 (Model Comparison), Sprint 4. Grades the evidence visible in the
repository today against every criterion, using the same verification the
instructor applies: a run of the QA harness over the committed notebook,
Section 4.4 and the tracked files.

Audited state: `develop` at commit `801bb47`, the commit this branch was cut from (Wednesday, September 23). Harness result at that commit: **13 passed, 13 failed, 2 skipped**. The full output is in the appendix.

Every verdict below refers to that commit. Later merges into `develop`, such as the Random Forest explainability of #155, change several findings; the newer state is audited in `art7_final_rubric_qa_report.md` (#161).

This report finds gaps. It fixes none of them: each item names the artifact and
the person who owns its closure.

## Verdict by criterion

| Criterion | Points | Verdict | Why |
| --- | --- | --- | --- |
| Metric selection and justification | 3 | Partial | The primary metric agrees between the notebook and Section 4.4, but Poisson deviance and R2 are computed in the notebook and never named in the section. |
| Three models, metrics, explainability | 3 | Not met | Five candidates are fitted, but HGB-Poisson and Gradient Boosting are not named in Section 4.4, and neither impurity nor permutation importance exists anywhere in the notebook. |
| Hyperparameter optimization | 2 | Partial | The search method is now named in both the notebook and the section, but no parameter grid or best configuration is visible, so a grader cannot see what was searched. |
| Clarity and text-code integration | 2 | Partial | Model cells are framed by markdown except cell 34, which has no explanatory cell before it. |
| Writing, AI use and Vancouver citations | up to -3.0 | At risk | Seven checks fail: citation order, issue numbers in the prose, an uncited named method, repeated bolded openers, em dashes, untraced numbers and surviving V1 vocabulary. |

## Blocking gaps, ordered by points at risk

### 1. No explainability evidence exists (3 pts)

The rubric requires that at least one supervised model allow explainability.
The harness finds neither `feature_importances_` nor `permutation_importance`
in the notebook. This is the single largest exposure in the submission: without
it the criterion cannot be awarded at all.

Owner: Victoria, card #155 (Random Forest explainability). The card was blocked when this audit ran at `801bb47`; it has since closed and its explainability output is on `develop`, audited in `art7_final_rubric_qa_report.md` (#161).

### 2. Two fitted models are absent from Section 4.4 (3 pts)

HGB-Poisson and Gradient Boosting are fitted in the notebook but never named in
the section. Under the instructor's rule an item counts only when it is
documented AND implemented, so these two do not currently count toward the
three-model requirement.

Owner: Anna, card #143 (final Section 4.4).

### 3. No parameter grid or best configuration is visible (2 pts)

The search method is named, which closes the previous risk, but nothing shows
what was searched or what was selected. A grader looking for evidence of
optimization finds the word and not the work.

Owner: Guilherme, final results package.

### 4. V1 vocabulary now survives inside Section 4.4 (deduction and credibility)

`demand_rate`, `SG_UF` and `LinearRegression` appear in both the notebook and
Section 4.4. These belong to the Sprint 3 stratum model, which the V2 decisions
replaced. Leaving them in contradicts the frozen design in the same document
that describes it.

Owner: Anna for the section, Pablo for the notebook.

### 5. Three numbers in Section 4.4 trace to no printed output

`0.0225`, `1.2367` and `20.3` appear in the section with no matching value in
any notebook output. The instructor traced every figure of Section 4.3 to a
printed cell in the last correction and found 14 of 14; these three would be
the first to fail that check.

Owner: Maria Clara. `git blame` at `801bb47` places both Section 4.4 passages (lines 973 and 979) in her #153 commits, "write section 4.4 metrics and evaluation" and "fix inconsistencies and errors of the 4.4 metrics and validation section".

### 6. Writing and citation deduction, still open

- Citation markers `[36]`, `[37]`, `[38]`, `[39]` first appear out of sequence.
- Issue numbers in the analytical prose at lines 907, 942 (three of them), 957,
  and now 1001 and 1032, the last two newly introduced as `(#150)`.
- Cochran's rule is still named without a numbered reference.
- Seven paragraphs open with a bolded mini-heading, the exact pattern the
  instructor described as reading mechanically.
- Em dashes at lines 58, 68 and 69.

The first three of these were already recorded as a pending 0.3 deduction in
the Artifact 6 correction, to be applied to the Sprint 4 grade if not fixed.
The new `(#150)` markers make the same defect worse rather than better.

Owner: Maria Clara, final editorial and Vancouver pass.

### 7. A public Google Docs identifier is still tracked

`documents/documentation.md:318` carries a `docs.google.com` link. The course
rule is that any non-public identifier lives in a git-ignored `.env`, never in
a tracked file. This was the most serious open point of the Artifact 6 review
and remains open.

Owner: Guilherme. `git blame` at `801bb47` places line 318 in his commit "docs(#13): add stakeholder map and power/interest matrix". No Sprint 4 card covers it, so the fix is assigned to the author of the line.

## Not gaps

The harness also flags `src/qa/qa_config.py:104` for `drive.google.com` and
`docs.google.com`. Those strings are the harness's own forbidden-token list, so
this is the harness detecting itself. It should be excluded in a later change
to the QA card; no action is needed from anyone else.

`/content/drive/` in the notebook is the documented Colab mount configured by
the scaffold and is deliberately not treated as a machine-specific path.

## What passes today

Execution and portability are clean: no error cells, 25 executed cells with
sequential counts, portable paths and no placeholders. The five candidates are
fitted, fold dispersion is reported, the primary metric agrees across the
notebook and the section, the five citation markers present all resolve, and no
stock AI phrasing was found. Repository hygiene is clean apart from the item
above.

## Reproducing this report

The audited commit predates the harness, so the harness is taken from commit `89e41e3`, the version this audit ran, and run against a temporary checkout of `801bb47`. The harness changed after the !120 review, so the current version gives different counts; this pinned command reproduces the appendix exactly:

```bash
git fetch origin
git worktree add /tmp/audit160 801bb47
git -C /tmp/audit160 checkout 89e41e3 -- src/qa/
(cd /tmp/audit160 && python3 src/qa/artifact7_qa.py)
git worktree remove --force /tmp/audit160
```

The harness prints one line per check with PASS, FAIL or SKIP, and exits
non-zero when anything fails. Every claim in this report comes from that output
and can be re-derived by running it.

## Appendix: harness output at `801bb47`

```text
Artifact 7 QA harness
notebook:   notebooks/7_model_comparison.ipynb (found)
document:   documents/documentation.md (found)
note:       section 4.4 is still the template placeholder

Criterion 1 - metric selection and justification (3 pts)
--------------------------------------------------------
  FAIL metrics_declared              metrics used in the notebook but absent from section 4.4
       Poisson deviance
       R2
  PASS primary_metric_agrees         'exposure-weighted MAE' named in both

Criterion 2a - three models, metrics and explainability (3 pts)
---------------------------------------------------------------
  PASS three_models_fitted           Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, Gradient Boosting
  FAIL models_documented             fitted in the notebook but not named in section 4.4
       HGB-Poisson
       Gradient Boosting
  FAIL explainability_present        impurity and permutation importance are both required
  PASS fold_dispersion_reported      fold variability is reported

Criterion 2b - hyperparameter optimization (2 pts)
--------------------------------------------------
  PASS search_method_named           notebook: ParameterGrid, section: grid search
  FAIL search_space_visible          no parameter grid or best configuration found

Criterion 2c - clarity and text-code integration (2 pts)
--------------------------------------------------------
  FAIL markdown_around_model_cells   the grader reads intent before the code and interpretation after it
       cell 34: no markdown before

Deduction - writing quality, AI use and Vancouver citations (up to 3.0 pts)
---------------------------------------------------------------------------
  PASS citations_resolve             5 markers all resolve
  FAIL citation_order                references first appear out of sequence
       [36]
       [37]
       [38]
       [39]
  FAIL no_issue_numbers              issue tracking belongs in commit messages, not in the document
       line 907: (#114)
       line 942: (#107)
       line 942: (#92)
       line 942: (#112)
       line 957: (#114)
       line 1001: (#150)
       line 1032: (#150)
  FAIL named_methods_cited           methods named in the prose that are never given a numbered reference
       Cochran: Only 10% of expected cell counts fall below the conventional reliability thresho
  FAIL no_repeated_bold_openers      7 paragraphs open with a bolded mini-heading, which reads mechanically
  FAIL no_em_dashes                  em dashes are prohibited in this project
       line 58
       line 68
       line 69
  PASS no_ai_phrases                 no stock AI phrasing found

Execution and portability (the instructor re-runs the notebooks)
----------------------------------------------------------------
  PASS no_error_outputs              no error cells
  PASS outputs_present               25 executed cells
  PASS execution_counts_sequential   counts run 1..N in order
  PASS no_absolute_paths             paths are portable
  PASS no_placeholders               no placeholders
  SKIP clean_run                     pass --execute to re-run the notebook

Traceability (every number in the section comes from a printed output)
----------------------------------------------------------------------
  FAIL numbers_traced_to_outputs     values in section 4.4 with no matching printed output
       0.0225
       1.2367
       20.3

Frozen V2 decisions (no Sprint 3 claim survives)
------------------------------------------------
  FAIL no_stale_v1_claims            V1 vocabulary still present
       notebook: demand_rate
       notebook: SG_UF
       notebook: LinearRegression
       section 4.4: demand_rate
       section 4.4: SG_UF
       section 4.4: LinearRegression

Repository hygiene (the instructor inspects git)
------------------------------------------------
  FAIL no_private_urls               identifiers must live in a git-ignored .env, never in a tracked file
       documents/documentation.md:318 docs.google.com
  PASS no_tracked_data_archives      no tracked data archives
  PASS no_ai_session_files           no AI session files

Result schema (one declared shape for every table)
--------------------------------------------------
  SKIP result_tables_schema          /private/tmp/audit160/results does not exist yet

13 passed, 13 failed, 2 skipped

Blocking items:
  - metrics_declared: metrics used in the notebook but absent from section 4.4
  - models_documented: fitted in the notebook but not named in section 4.4
  - explainability_present: impurity and permutation importance are both required
  - search_space_visible: no parameter grid or best configuration found
  - markdown_around_model_cells: the grader reads intent before the code and interpretation after it
  - citation_order: references first appear out of sequence
  - no_issue_numbers: issue tracking belongs in commit messages, not in the document
  - named_methods_cited: methods named in the prose that are never given a numbered reference
  - no_repeated_bold_openers: 7 paragraphs open with a bolded mini-heading, which reads mechanically
  - no_em_dashes: em dashes are prohibited in this project
  - numbers_traced_to_outputs: values in section 4.4 with no matching printed output
  - no_stale_v1_claims: V1 vocabulary still present
  - no_private_urls: identifiers must live in a git-ignored .env, never in a tracked file
```

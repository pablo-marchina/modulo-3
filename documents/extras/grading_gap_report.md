# Grading and evidence completeness report

Artifact 7 (Model Comparison), Sprint 4. Grades the evidence visible in the
repository today against every criterion, using the same verification the
instructor applies: a run of the QA harness over the committed notebook,
Section 4.4 and the tracked files.

Run on `develop` at the time of writing: **13 passed, 13 failed, 2 skipped**.

```bash
python3 src/qa/artifact7_qa.py
```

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

Owner: Oscar, card #155 (Random Forest explainability), currently BLOCKED.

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

Owner: whoever wrote the passage; confirm with Anna and Maria Clara.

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

Owner: unassigned. No card in this sprint covers it.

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

```bash
python3 src/qa/artifact7_qa.py
```

The harness prints one line per check with PASS, FAIL or SKIP, and exits
non-zero when anything fails. Every claim in this report comes from that output
and can be re-derived by running it.

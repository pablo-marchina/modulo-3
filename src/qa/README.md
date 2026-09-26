# Artifact 7 QA harness

One command that checks the Artifact 7 deliverables against every graded
criterion and every deduction risk, using the same verification the instructor
applies when correcting an artifact: a clean re-execution of the notebook,
inspection of the notebook JSON, tracing of documented numbers back to printed
outputs, a citation pass over the prose and a look at what git tracks.

The harness reports. It never edits a notebook, the documentation or the
repository.

## Run it

```bash
pixi run python src/qa/artifact7_qa.py
```

With the notebook re-executed first, the way the grader does it:

```bash
pixi run python src/qa/artifact7_qa.py --execute
```

`--execute` writes a fresh copy of the notebook to `.qa_run/` (git-ignored)
and every notebook check then reads that copy, not the committed file.
`clean_run` fails when any cell raises during the fresh run.

In Colab, after cloning the repository:

```bash
!python src/qa/artifact7_qa.py --repo /content/g03
```

Useful flags: `--notebook`, `--doc`, `--results` to point at other paths, and
`--selftest` to check the harness itself against a deliberately broken sample.

## Reading the report

Every check returns one of three statuses:

- `PASS`: the evidence is there.
- `FAIL`: a grader would take points or the item is a known deduction risk.
- `SKIP`: the input does not exist yet, which is expected early in the sprint.

The process exits with code 1 when anything fails, so the harness can gate a
merge request or a pipeline.

## What it checks

| Rubric item | Checks |
| --- | --- |
| Metric selection and justification (3 pts) | every metric used in the notebook is named in Section 4.4; the primary metric is declared identically in both |
| Three models, metrics, explainability (3 pts) | at least three candidates used in code beyond their import line (whole-word match, so Gradient Boosting is not counted inside HistGradientBoosting) and documented; impurity and permutation importance present; fold dispersion reported |
| Hyperparameter optimization (2 pts) | the search algorithm is named in the notebook and in the text; the parameter grid and the best configuration are visible |
| Clarity and text-code integration (2 pts) | each model cell is framed by markdown before and after |
| Writing and citation deduction (up to 3.0 pts) | citation markers, including `[2,3]` and `[2-4]`, resolve to the entries under the References heading; first appearances are sequential; every reference entry is cited; no issue markers (`(#123)`, `#123`, `issue 123`) anywhere in the document, bullets and bold openers included; named methods carry a reference; no repetitive bolded openers; no em dashes; no stock AI phrasing |
| Execution and portability | no stored error outputs; outputs present; execution counts sequential; no machine-specific paths; no placeholders; with `--execute`, no cell raises in a fresh run |
| Traceability | every decimal in Section 4.4, prose and tables, rounds from a printed notebook output (0.85 is traced by 0.8479; 0.8 is not traced by 0.8999); section numbers such as 4.4.1 are ignored |
| Frozen V2 decisions | no surviving Sprint 3 vocabulary |
| Repository hygiene | no Drive or Docs URLs in tracked files (a bare mention of the domain is not an identifier); no tracked data or archives outside `assets/model_comparison/results/`; no AI session files |
| Release provenance | the V2 dataset matches its accepted lock (SHA-256, skipped where the git-ignored data is absent); every random estimator, RNG and seaborn bootstrap plot in the notebook, the sealed evaluation script and the evaluation module has a fixed seed; `pixi.lock` is tracked; the primary metric is declared identically in the module, the development comparison, the pre-holdout rule and the sealed result; every development row is `development_only`; the committed release manifest still matches every artifact hash and traced number |
| Result schema | canonical JSON evidence contracts under `assets/model_comparison/results/` expose the frozen fields expected by the release |
| Explainability package | impurity, grouped permutation and cross-family ablation artifacts exist and agree with the frozen four-feature review |
| Sealed holdout | the pre-holdout rule is development-only; sealed configs match frozen configs; the final decision and lock agree |
| Visual evidence | submission-cited figures are hash-locked to the frozen result artifacts that generated them |
| Submission hygiene | README, Section 4.4, evidence framework, data-download setup and model-comparison notebook contain no placeholders, issue residue, first-person prose or em dashes |

## Changing what it checks

Everything editable lives in `src/qa/qa_config.py`: the candidate models, the
metric vocabulary, the stale-claim list, the methods that require a citation,
the AI-phrase list, exact stale-claim regexes and canonical result contracts. The checks themselves read that file
and need no edit when the plan changes.

## Known limits

Without `--execute`, "used beyond an import" is a static check: it proves the
estimator is constructed or referenced in the code, not that training
succeeded. The fresh run is what proves the notebook actually trains.

The harness verifies mechanics. It cannot judge whether a source actually
supports the claim it is attached to, or whether a paragraph reads well, so the
editorial pass and the source review stay human work.

## Freezing the release

After the final notebook run is committed, on the commit that will be submitted:

```bash
pixi run freeze-art7-release
```

It checks the dataset against the lock and the notebook for a clean top-to-bottom run, traces
every headline number to the printed line that carries it, fingerprints every tracked file under
`assets/model_comparison/` (git-ignored companions such as the `.csv` copies are left out, so the
manifest only names what a clean checkout has), and writes
`assets/model_comparison/results/art7_release_manifest_202507.{json,md}`.
`pixi run check-art7-release` compares the committed manifest with the current state without
writing anything; the `release_manifest_current` check above does the same inside the harness.

The manifest is generated at this release gate, on the submitted commit, not on the feature
branch, which is where the DoD's "package generated" is satisfied.

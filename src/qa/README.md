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
| Three models, metrics, explainability (3 pts) | at least three candidates fitted and documented; impurity and permutation importance present; fold dispersion reported |
| Hyperparameter optimization (2 pts) | the search algorithm is named in the notebook and in the text; the parameter grid and the best configuration are visible |
| Clarity and text-code integration (2 pts) | each model cell is framed by markdown before and after |
| Writing and citation deduction (up to 3.0 pts) | citation markers resolve to the reference list; first appearances are sequential; no `(#nnn)` issue markers in the prose; named methods carry a reference; no repetitive bolded openers; no em dashes; no stock AI phrasing |
| Execution and portability | no stored error outputs; outputs present; execution counts sequential; no machine-specific paths; no placeholders |
| Traceability | every number in Section 4.4 appears in a printed notebook output |
| Frozen V2 decisions | no surviving Sprint 3 vocabulary |
| Repository hygiene | no Drive or Docs identifiers in tracked files; no tracked data archives; no AI session files |
| Result schema | committed result tables carry the declared columns |

## Changing what it checks

Everything editable lives in `src/qa/qa_config.py`: the candidate models, the
metric vocabulary, the stale-claim list, the methods that require a citation,
the AI-phrase list and the result schema. The checks themselves read that file
and need no edit when the plan changes.

## Known limits

The harness verifies mechanics. It cannot judge whether a source actually
supports the claim it is attached to, or whether a paragraph reads well, so the
editorial pass and the source review stay human work.

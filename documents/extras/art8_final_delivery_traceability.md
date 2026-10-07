# Artifact 8 final delivery traceability

This note tracks the final delivery branch that preserves the current Artifact 8 work, adds only evidence that improves the final submission, and keeps a single production model.

## Branch and cards

Branch: `feat(#252)/art8-final-model-publication`

| Date | Card | Commit purpose | Delivery criterion |
|---|---|---|---|
| 2026-09-29 | #248 | Consolidate final-model and publication decision criteria | Final model choice, publication strategy |
| 2026-09-30 | #249 | Integrate useful local classical benchmark evidence | Model evidence, TAPI classical boundary |
| 2026-10-01 | #250 | Align final model artifacts with benchmark evidence | Superseded by the Artifact 8 release freeze on `develop`; frozen decision/notebook files stay unchanged |
| 2026-10-05 | #251 | Finalize Colab and documentation Sections 2, 4.5 and 5 | Superseded by the executed/frozen notebook and documentation now on `develop` |
| 2026-10-06 | #252 | Validate publication readiness and MR compatibility | Tests, merge readiness, MR traceability after merging `develop` |

## Decision boundary

The final delivery keeps one production model. A benchmark challenger can replace the Artifact 8 model only if it has all of the following:

- course-official eligibility under the classical-only TAPI boundary;
- reproducible evidence on the relevant final-delivery scope;
- a complete operational scoring path that can serve the dashboard and prediction base;
- a stronger result than the current model under the accepted decision protocol.

The local 18,005-series benchmark evidence improves the discussion of model discovery. Its source manifest and analysis were produced offline and are not committed in this branch, so the summary is not a frozen release artifact. It does not by itself replace the current Artifact 8 production model unless it also satisfies the operational and decision-record requirements above.

## Files selected for the final branch

The branch may include:

- lightweight benchmark summaries;
- auxiliary notes around the final model decision;
- notebook and documentation narrative improvements outside the frozen Artifact 8 release files;
- publication and merge-readiness notes;
- tests or QA updates when they directly support the final delivery.

The branch must not include:

- model binaries such as `.pkl`;
- zipped benchmark directories;
- local backup folders;
- generated dumps that are not required for review;
- broad rewrites of dashboard or Artifact 8 assets that do not change the final model or its evidence.

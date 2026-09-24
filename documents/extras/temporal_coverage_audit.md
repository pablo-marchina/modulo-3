# Temporal coverage and seasonality audit

Artifact 7, Sprint 4. Answers the partner's question about temporal and
seasonality eligibility by establishing, from the project's own code and data,
which periods are covered and what may therefore be claimed.

## Finding

The project covers **one period: July 2025**. No other month exists anywhere in
the pipeline.

Evidence, by line, in the committed notebooks:

| Where | Line | What it shows |
| --- | --- | --- |
| `notebooks/1_data_download.ipynb` | 29 | every ANS source is pulled for `202507` |
| `notebooks/1_data_download.ipynb` | 91 | `REFERENCE_MONTH = "202507"` |
| `notebooks/1_data_download.ipynb` | 92 | `REFERENCE_MONTH_ICB = "2025_07"` |
| `notebooks/2_data_pipeline.ipynb` | 140 | all pipeline outputs are keyed to `REFERENCE_MONTH` |
| `notebooks/2_data_pipeline.ipynb` | 168 | `REFERENCE_MONTH = "202507"` |
| `notebooks/2_data_pipeline.ipynb` | 3178-3179 | rows whose `ID_CMPT_MOVEL` differs from the reference month are rejected |
| `notebooks/5_hypotheses.ipynb` | 1052 | the hypothesis counts are described as July 2025 claim events |
| `notebooks/5_hypotheses.ipynb` | 1349 | the age-grain decision is explicitly called snapshot-specific |

Every analysis-ready file carries the period in its own name
(`breast_cancer_north_202507.csv`, `beneficiary_exposure_north_202507.csv`),
and the pipeline fails loudly rather than silently mixing a second month.

## What this means for the partner's question

Seasonality is a within-year cycle. Establishing one requires coverage of the
months that make up that cycle, normally at least twelve. With a single month
the project has no basis for any statement about seasonal behaviour, in either
direction: it cannot claim a seasonal pattern exists, and it cannot claim one
is absent.

No weaker statement about time is available either, and this is a second,
separate limitation. `DT_REALIZACAO` reads like an event date, but every value
in `breast_cancer_north_202507.csv` is exactly `2025-07`: seven characters,
month only, with no day component anywhere in the file. The pipeline's own
data-profiling step already reports `DT_REALIZACAO` with `n_unique = 1` on the
raw ANS source, so this is the granularity of the field itself rather than a
processing loss. Nothing inside the month can be distributed, described or
compared.

The two limits are independent. Extending the extraction to more months would
answer the seasonality question and would not change this one, because the
field would still carry no day.

## Consequence for the model

The Artifact 6 review already recorded the same limitation from the modeling
side: a model fitted on one month can only reproduce that month and cannot be
validated on a period it has not seen. The V2 design answers this by moving to
a municipality grain with a grouped split, which tests generalization across
places rather than across time. Generalization across time remains untested,
and the documentation should say so rather than leave it implied.

## Wording constraints

These apply to Section 4.4, the Colab and any partner-facing material.

**Not available, do not write:**

- seasonality, seasonal pattern, seasonal variation, seasonal effect
- monthly trend, temporal trend, evolution over time, growth over the period
- "stable across months", "no seasonal effect was found", or any phrasing that
  presents the absence of evidence as evidence of absence
- the distribution of events across days, weeks or any unit finer than the
  reference month
- forecast, projection or prediction for a future month

**Available, safe to write:**

- "the analysis covers a single reference month, July 2025"
- "the event field records the reference month and carries no day component, so
  variation inside the month cannot be examined"
- "the model is validated across municipalities, not across time"
- "assessing seasonality would require extending the extraction to at least
  twelve months, which is outside the scope of this sprint"

## How to re-run this audit

```bash
python3 src/audit/temporal_coverage.py
```

The script counts distinct periods in the analysis-ready tables, reads the
granularity the event field actually resolves to from its stored values rather
than from its name, and prints the verdict. When the interim tables have not been generated in the
current checkout, it falls back to the period the pipeline is pinned to and
says so. The verdict updates by itself if the extraction is ever extended: more
than one period changes it to across-period variation, and twelve or more
periods changes it to seasonality available.

## Scope

This audit establishes coverage and the resulting wording constraints. It does
not add a time dimension to the model, change the modeling grain or extend the
extraction, each of which is a separate decision the group has not taken.

## Correction history

The first version of this audit listed "the distribution of events across the
days of the reference month" as an available statement. That was wrong: it was
inferred from the name of `DT_REALIZACAO` rather than checked against its
values. Oscar caught it in review by running the check on the real file, where
every value is month-only. The claim has been removed, the field's actual
granularity is now documented as a second limitation, and the script reads the
granularity from the data instead of assuming it.

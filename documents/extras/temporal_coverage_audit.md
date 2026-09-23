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

One weaker statement is available. The claims table carries `DT_REALIZACAO`,
the event date inside the reference month, so the distribution of events across
the days of July 2025 can be described. That is intra-period variation, not
seasonality, and it must be named as such. It says nothing about how the month
compares with any other month.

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
- forecast, projection or prediction for a future month

**Available, safe to write:**

- "the analysis covers a single reference month, July 2025"
- "the distribution of events across the days of the reference month"
- "the model is validated across municipalities, not across time"
- "assessing seasonality would require extending the extraction to at least
  twelve months, which is outside the scope of this sprint"

## How to re-run this audit

```bash
python3 src/audit/temporal_coverage.py
```

The script counts distinct periods and event days in the analysis-ready tables
and prints the verdict. When the interim tables have not been generated in the
current checkout, it falls back to the period the pipeline is pinned to and
says so. The verdict updates by itself if the extraction is ever extended: more
than one period changes it to across-period variation, and twelve or more
periods changes it to seasonality available.

## Scope

This audit establishes coverage and the resulting wording constraints. It does
not add a time dimension to the model, change the modeling grain or extend the
extraction, each of which is a separate decision the group has not taken.

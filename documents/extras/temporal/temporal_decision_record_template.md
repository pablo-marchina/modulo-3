# Temporal model adoption -- decision record (template)

Fill this in **after** the single clean-final evaluation and the `adopt.py` run. Do not edit before.

- Date:
- Adopted candidate: `<V8 | V6 | V7 | none>`
- Mode: `replacement` (new model version) with the stratified benchmark as permanent fallback
- Clean final: months `____` (built from `____`), sha256 `____`, access log `____`

## Gate (observed validation windows, before the final)
| candidate | windows improved | pooled improvement | gate (>2% in >=2/3) |
|---|---:|---:|---|
| V6 | | | |
| V7 | | | |
| V8 | | | |

## Adoption criteria (clean final)
| criterion | threshold | V6 | V7 | V8 |
|---|---|---|---|---|
| pooled relative improvement | CI lower >= 1% | | | |
| win rate weighted / unweighted | >= 0.50 / 0.50 | | | |
| gain concentration | <= 0.73 | | | |
| windows improved | >= 2 of 3 | | | |
| same sign on the final | yes | | | |

## Decision
- Adopted / rejected:
- Rationale:
- Fallback confirmed (stratified benchmark always computed): yes
- Rollback action:
- Tag: `model-adopted-<id>-2026`
- Signed by:

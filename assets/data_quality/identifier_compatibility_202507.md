# Identifier compatibility gate -- 202507 (issue #207)

Thresholds: `config/gates_v2.json` (v2).

- Graded scope: hospitalar network only; the non-hospitalar export is extracted but not graded.
- Classification: Aggregate counts only; no provider names or identifiers. Derived from the PARTNER_CONFIDENTIAL export, so it keeps that class and is never deployable. Committing these counts is the counts-only exception in §4.1.8, item 9.
- Verdict: **WARN** -- 2131 of 5779 census plans matched the network (36.9% of plans, 77.3% of exposure); 429 census vs 273 network operators
- Census plans: 5,779 (429 operators)
- Network plans: 6,707 (273 operators)
- Matched plans: 2,131
- Row match rate: 0.3687
- Exposure-weighted match rate: 0.7731
- Max plans per census operator: 387

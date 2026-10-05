# Network semantics gate -- 202507 (issue #207)

Thresholds: `config/gates_v2.json` (v2).

- Graded scope: hospitalar network only; the non-hospitalar export is extracted but not graded.
- Classification: Aggregate counts only; no provider names or identifiers. Derived from the PARTNER_CONFIDENTIAL export. Committing these counts is requested by the #207 scope; the §4.1.8 privacy update (#214) has not classified this content yet.
- Verdict: **BLOCK** -- 6707 plans, provider counts 1-256; 3323 of 139853 plan cells declare a provider share (2.4%); 0 cells claim more than the whole (0.0%); 0 repeating provider key(s) carry conflicting shares
- Plans: 6,707
- Plan cells (operator x plan x municipality): 139,853
- Providers per plan: min 1, mean 47.50, max 256
- Share-sum per cell: min 0.0000, median 0.0000, max 1.0000
- Cells declaring a provider share: 3,323 (0.0238); zero-share: 136,530
- Cells summing to the whole: 163
- Over-allocated cells (conflicts): 0 (0.0000)
- Repeating provider keys with conflicting shares: 0 (0.0000)

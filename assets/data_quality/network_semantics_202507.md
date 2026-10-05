# Network semantics gate -- 202507 (issue #207)

Thresholds: `config/gates_v1.json` (v1). Counts only; no provider names.

- Verdict: **PASS** -- 6707 plans, provider counts 1-256; 0 of 139853 plan cells claim more than the whole universe (0.0%); 0 repeating provider key(s) carry conflicting shares; 163 cells sum to the whole
- Plans: 6,707
- Plan cells (operator x plan x municipality): 139,853
- Providers per plan: min 1, mean 47.50, max 256
- Share-sum per cell: min 0.0000, median 0.0000, max 1.0000
- Cells summing to the whole: 163 (zero-share: 136,530)
- Over-allocated cells (conflicts): 0 (0.0000)
- Repeating provider keys with conflicting shares: 0 (0.0000)

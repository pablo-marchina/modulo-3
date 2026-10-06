# Honest out-of-sample test of V6 -- status: BLOCKED by data

Goal: test the pre-registered V6 (seasonally-adjusted level-ETS, `addendum-03-frozen`) on data
**never used** to design it. It is currently **not possible**; this records the evidence and options.
No honest test has been run, and the seen-validation result (+49.3%) is **not** an honest test.

## Attempt 1 -- earlier years (2018-2022): schema-incompatible
Built the multi-year panel for 2018-2022:
- Downloaded 1820 ANS archives (~2.3 GB).
- `pixi run panel-multi-v2 --years 2018,2019,2020,2021,2022` -> **0 built, 60 blocked**, all with
  `KeyError: "['REGIME_ATENDIMENTO'] not in index"`.
- Cause: the frozen 2023+ recipe needs `REGIME_ATENDIMENTO` from the ambulatorial **CONS** archive.
  2018-2022 CONS has **18 columns without it**; 2023/2024/2025 CONS has **20 columns with it**:
  ```
  AC_201812_AMB_CONS: n=18 REGIME=False
  AC_202212_AMB_CONS: n=18 REGIME=False
  AC_202312_AMB_CONS: n=20 REGIME=True
  AC_202512_AMB_CONS: n=20 REGIME=True
  ```
  All of 2018-2022 lack it, so **no earlier year is compatible** with the frozen recipe.

## Attempt 2 -- clean final (2026): not published
2026 census (01-03) exists but the **2026 TISS is not yet published** (404), and the modeling recipe
needs TISS. Final remains **PENDING**.

## Consequence
There is **no clean held-out slice** available today:
- 2023-01 .. 2025-08 was used to design/tune the candidates;
- 2024-11/12 and 2025-09/11 were **observed** (weakly contaminated);
- 2018-2022 is schema-incompatible; 2026 is not published.

Therefore the V6 result on the seen validation (+49.3% pooled, +27.7% unweighted, both windows
positive, CI [+33.8%, +59.2%]) remains **exploratory**, not an honest test.

## Options
1. **Wait for 2026** and run the pre-registered V6 on the clean final (the honest test; nothing to do
   now).
2. **Authorise a legacy-schema compatibility effort** so 2019-2022 can be built and used as a
   genuinely held-out test (with 2018 as history). This means a documented deviation from the frozen
   recipe (handle the missing `REGIME_ATENDIMENTO`/`ID_CMPT_MOVEL`), with a risk that the older TUSS
   mapping differs. It does not touch the committed 2023-2025 tables.
3. **Accept the limitation**: report V6 as exploratory and defer adoption to the 2026 final.

Recommendation: **1** (honest, no recipe risk), with **2** only if the team wants an earlier signal
and accepts the compatibility risk.

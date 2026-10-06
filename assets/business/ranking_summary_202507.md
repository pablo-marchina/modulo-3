# Per-service opportunity ranking -- 202507 (issue #236)

Produced by `src/business/ranking.py` (`pixi run rank-potential`) from the frozen model's
prediction base, the #206 plan x city post-stratification and the #207 partner network.
Nothing is refit here and neither the frozen model nor the prediction base is modified.

## Read the ranking with this in mind

An entity flagged `fallback_table_mean` is scored from the table mean rather than
from its own stratum, so its rank is weaker evidence than the rank of an entity
scored from its own stratum. `quality_flags` says so on every row it applies to, and
these services carry much of their ranked potential on such entities:

- **breast_imaging: 54% of the ranked potential rests on the table-mean fallback** -- Manaus (rank 1), Belém (rank 2), with insufficient dispersion support.
- **biopsy_diagnostic: 26% of the ranked potential rests on the table-mean fallback** -- Belém (rank 1), Manaus (rank 131), with insufficient dispersion support.
- **radiotherapy: 79% of the ranked potential rests on the table-mean fallback** -- Manaus (rank 1), Belém (rank 2), with insufficient dispersion support.
- **hormonal_targeted_therapy: 44% of the ranked potential rests on the table-mean fallback** -- Belém (rank 1), Manaus (rank 285), with insufficient dispersion support.

## How to read the tables

- Ranking key: `expected_events`, inside each service. **No composite cross-service score
  is produced**: the five services are not commensurable and exposure is shared across
  them, so they are never pooled into one number.
- Observed values are reported only at the municipality grain, the grain the claims were
  measured at. The plan and provider rankings leave them empty and say why on every row.
- `is_top_80pct_pareto` is the 80/20 concentration prefix, not a dominance frontier.
- `observed_outside_dispersion_range` compares a municipality's July claim count with the
  model's dispersion range for the *rates* of its strata. That range is not a predictive
  interval for counts, so the flag marks a difference from the model's range and not a
  model error; read it as a prompt to look at the row, not as a miss.
- Provider ranking: local to one municipality, declared shares only, network gate **BLOCK**; PARTNER_CONFIDENTIAL, written only to the Git-ignored tree.

## municipality ranking

| Service | Entities | Expected events | Top-80% entities | Top-80% share of entities |
| --- | --- | --- | --- | --- |
| breast_imaging | 450 | 25,093.64 | 10 | 2.2% |
| biopsy_diagnostic | 450 | 34.71 | 10 | 2.2% |
| radiotherapy | 450 | 132.46 | 3 | 0.7% |
| hormonal_targeted_therapy | 450 | 141.25 | 13 | 2.9% |
| other_procedural | 450 | 34.17 | 6 | 1.3% |

### breast_imaging -- top 10

| Rank | Entity | Observed claims | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 130260 (Manaus) | 5,193 | 7,502.07 | 29.90 | yes | out_of_support\|fallback_table_mean\|dispersion_insufficient_support |
| 2 | 150140 (Belém) | 6,888 | 6,028.09 | 53.92 | yes | out_of_support\|fallback_table_mean\|dispersion_insufficient_support |
| 3 | 150080 (Ananindeua) | 1,508 | 1,271.67 | 58.99 | yes | observed_outside_dispersion_range |
| 4 | 160030 (Macapá) | 1,097 | 1,239.55 | 63.93 | yes | - |
| 5 | 150553 (Parauapebas) | 1,165 | 1,091.69 | 68.28 | yes | observed_outside_dispersion_range |
| 6 | 172100 (Palmas) | 751 | 823.10 | 71.56 | yes | - |
| 7 | 110020 (Porto Velho) | 1,425 | 798.46 | 74.74 | yes | observed_outside_dispersion_range |
| 8 | 150680 (Santarém) | 437 | 584.91 | 77.07 | yes | observed_outside_dispersion_range |
| 9 | 120040 (Rio Branco) | 579 | 490.82 | 79.03 | yes | - |
| 10 | 140010 (Boa Vista) | 650 | 488.18 | 80.97 | yes | - |

### biopsy_diagnostic -- top 10

| Rank | Entity | Observed claims | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 150140 (Belém) | 41 | 9.05 | 26.06 | yes | out_of_support\|fallback_table_mean\|dispersion_insufficient_support\|observed_outside_dispersion_range |
| 2 | 150553 (Parauapebas) | 0 | 7.00 | 46.23 | yes | observed_outside_dispersion_range |
| 3 | 150680 (Santarém) | 0 | 2.88 | 54.52 | yes | observed_outside_dispersion_range |
| 4 | 150080 (Ananindeua) | 9 | 1.89 | 59.98 | yes | observed_outside_dispersion_range |
| 5 | 150215 (Canaã dos Carajás) | 0 | 1.64 | 64.70 | yes | observed_outside_dispersion_range |
| 6 | 150360 (Itaituba) | 0 | 1.50 | 69.02 | yes | observed_outside_dispersion_range |
| 7 | 150130 (Barcarena) | 2 | 1.38 | 72.98 | yes | - |
| 8 | 150240 (Castanhal) | 0 | 1.23 | 76.51 | yes | observed_outside_dispersion_range |
| 9 | 150010 (Abaetetuba) | 0 | 0.71 | 78.56 | yes | observed_outside_dispersion_range |
| 10 | 150550 (Paragominas) | 0 | 0.68 | 80.53 | yes | observed_outside_dispersion_range |

### radiotherapy -- top 10

| Rank | Entity | Observed claims | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 130260 (Manaus) | 27 | 84.08 | 63.47 | yes | out_of_support\|fallback_table_mean\|dispersion_insufficient_support |
| 2 | 150140 (Belém) | 28 | 20.63 | 79.05 | yes | out_of_support\|fallback_table_mean\|dispersion_insufficient_support |
| 3 | 172100 (Palmas) | 4 | 4.32 | 82.31 | yes | - |
| 4 | 150080 (Ananindeua) | 4 | 3.46 | 84.92 | no | - |
| 5 | 150553 (Parauapebas) | 3 | 3.11 | 87.27 | no | - |
| 6 | 170210 (Araguaína) | 0 | 2.40 | 89.09 | no | - |
| 7 | 150680 (Santarém) | 2 | 1.83 | 90.47 | no | - |
| 8 | 150130 (Barcarena) | 0 | 1.00 | 91.23 | no | - |
| 9 | 150360 (Itaituba) | 0 | 0.86 | 91.87 | no | - |
| 10 | 150420 (Marabá) | 0 | 0.82 | 92.49 | no | - |

### hormonal_targeted_therapy -- top 10

| Rank | Entity | Observed claims | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 150140 (Belém) | 112 | 62.06 | 43.94 | yes | out_of_support\|fallback_table_mean\|dispersion_insufficient_support |
| 2 | 150080 (Ananindeua) | 13 | 10.80 | 51.59 | yes | - |
| 3 | 150553 (Parauapebas) | 0 | 7.34 | 56.78 | yes | observed_outside_dispersion_range |
| 4 | 150680 (Santarém) | 5 | 7.25 | 61.91 | yes | - |
| 5 | 172100 (Palmas) | 1 | 7.02 | 66.88 | yes | - |
| 6 | 150360 (Itaituba) | 1 | 3.79 | 69.57 | yes | observed_outside_dispersion_range |
| 7 | 150240 (Castanhal) | 5 | 2.76 | 71.52 | yes | observed_outside_dispersion_range |
| 8 | 110030 (Vilhena) | 0 | 2.72 | 73.45 | yes | - |
| 9 | 110004 (Cacoal) | 0 | 2.28 | 75.06 | yes | - |
| 10 | 150130 (Barcarena) | 3 | 1.99 | 76.48 | yes | observed_outside_dispersion_range |

### other_procedural -- top 10

| Rank | Entity | Observed claims | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 110020 (Porto Velho) | 0 | 17.47 | 51.14 | yes | - |
| 2 | 150140 (Belém) | 3 | 3.68 | 61.91 | yes | out_of_support\|fallback_table_mean\|dispersion_insufficient_support |
| 3 | 110012 (Ji-Paraná) | 0 | 2.70 | 69.80 | yes | - |
| 4 | 172100 (Palmas) | 0 | 2.26 | 76.41 | yes | - |
| 5 | 150080 (Ananindeua) | 2 | 0.86 | 78.93 | yes | - |
| 6 | 170210 (Araguaína) | 1 | 0.65 | 80.84 | yes | - |
| 7 | 150553 (Parauapebas) | 0 | 0.52 | 82.35 | no | - |
| 8 | 110030 (Vilhena) | 0 | 0.51 | 83.85 | no | - |
| 9 | 170950 (Gurupi) | 0 | 0.46 | 85.19 | no | - |
| 10 | 110004 (Cacoal) | 1 | 0.42 | 86.43 | no | - |

## plan ranking

| Service | Entities | Expected events | Top-80% entities | Top-80% share of entities |
| --- | --- | --- | --- | --- |
| breast_imaging | 5,779 | 24,147.98 | 259 | 4.5% |
| biopsy_diagnostic | 5,779 | 66.97 | 146 | 2.5% |
| radiotherapy | 5,779 | 81.31 | 195 | 3.4% |
| hormonal_targeted_therapy | 5,779 | 219.33 | 217 | 3.8% |
| other_procedural | 5,779 | 21.12 | 268 | 4.6% |

### breast_imaging -- top 10

| Rank | Entity | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- |
| 1 | 368253/700370996 | 995.87 | 4.12 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 2 | 367095/414538991 | 697.81 | 7.01 | yes | observed_not_measurable_at_this_grain |
| 3 | 303976/473479153 | 639.15 | 9.66 | yes | observed_not_measurable_at_this_grain |
| 4 | 368253/497523235 | 595.36 | 12.13 | yes | observed_not_measurable_at_this_grain |
| 5 | 368253/700378991 | 489.35 | 14.15 | yes | observed_not_measurable_at_this_grain |
| 6 | 303976/449384042 | 423.68 | 15.91 | yes | observed_not_measurable_at_this_grain |
| 7 | 368253/484211191 | 362.54 | 17.41 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 8 | 303976/479158174 | 300.74 | 18.65 | yes | observed_not_measurable_at_this_grain |
| 9 | 368253/484226190 | 299.08 | 19.89 | yes | observed_not_measurable_at_this_grain |
| 10 | 323080/458004084 | 297.57 | 21.12 | yes | out_of_support\|observed_not_measurable_at_this_grain |

### biopsy_diagnostic -- top 10

| Rank | Entity | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- |
| 1 | 303976/473479153 | 2.99 | 4.47 | yes | observed_not_measurable_at_this_grain |
| 2 | 303976/449384042 | 1.94 | 7.36 | yes | observed_not_measurable_at_this_grain |
| 3 | 368253/700370996 | 1.78 | 10.01 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 4 | 345695/484104192 | 1.57 | 12.35 | yes | observed_not_measurable_at_this_grain |
| 5 | 345695/481505180 | 1.44 | 14.49 | yes | observed_not_measurable_at_this_grain |
| 6 | 303976/479158174 | 1.41 | 16.60 | yes | observed_not_measurable_at_this_grain |
| 7 | 368253/484226190 | 1.29 | 18.52 | yes | observed_not_measurable_at_this_grain |
| 8 | 303976/473476159 | 1.16 | 20.25 | yes | observed_not_measurable_at_this_grain |
| 9 | 303976/449610048 | 1.11 | 21.91 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 10 | 303976/449404041 | 1.09 | 23.54 | yes | out_of_support\|observed_not_measurable_at_this_grain |

### radiotherapy -- top 10

| Rank | Entity | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- |
| 1 | 368253/700370996 | 3.88 | 4.78 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 2 | 368253/497523235 | 3.67 | 9.28 | yes | observed_not_measurable_at_this_grain |
| 3 | 367095/414538991 | 2.98 | 12.95 | yes | observed_not_measurable_at_this_grain |
| 4 | 368253/700378991 | 2.56 | 16.10 | yes | observed_not_measurable_at_this_grain |
| 5 | 303976/473479153 | 2.04 | 18.61 | yes | observed_not_measurable_at_this_grain |
| 6 | 368253/484211191 | 1.52 | 20.49 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 7 | 406554/401048995 | 1.18 | 21.94 | yes | observed_not_measurable_at_this_grain |
| 8 | 323080/458004084 | 1.18 | 23.38 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 9 | 368253/484226190 | 1.15 | 24.80 | yes | observed_not_measurable_at_this_grain |
| 10 | 303976/449384042 | 1.15 | 26.22 | yes | observed_not_measurable_at_this_grain |

### hormonal_targeted_therapy -- top 10

| Rank | Entity | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- |
| 1 | 303976/473479153 | 10.09 | 4.60 | yes | observed_not_measurable_at_this_grain |
| 2 | 303976/449384042 | 6.83 | 7.72 | yes | observed_not_measurable_at_this_grain |
| 3 | 303976/449403042 | 4.67 | 9.85 | yes | observed_not_measurable_at_this_grain |
| 4 | 303976/479158174 | 4.25 | 11.78 | yes | observed_not_measurable_at_this_grain |
| 5 | 303976/449404041 | 3.77 | 13.50 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 6 | 303976/473476159 | 3.65 | 15.17 | yes | observed_not_measurable_at_this_grain |
| 7 | 368253/700370996 | 3.54 | 16.78 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 8 | 323080/458004084 | 3.54 | 18.39 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 9 | 303976/449610048 | 3.14 | 19.83 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 10 | 368253/484226190 | 2.96 | 21.18 | yes | observed_not_measurable_at_this_grain |

### other_procedural -- top 10

| Rank | Entity | Expected events | Cumulative % | Top 80% | Quality flags |
| --- | --- | --- | --- | --- | --- |
| 1 | 368253/700370996 | 0.53 | 2.53 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 2 | 337374/460617095 | 0.41 | 4.49 | yes | observed_not_measurable_at_this_grain |
| 3 | 303976/473479153 | 0.37 | 6.26 | yes | observed_not_measurable_at_this_grain |
| 4 | 005711/443100036 | 0.32 | 7.78 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 5 | 347507/457519089 | 0.30 | 9.18 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 6 | 367095/414538991 | 0.29 | 10.57 | yes | observed_not_measurable_at_this_grain |
| 7 | 303976/449384042 | 0.27 | 11.83 | yes | observed_not_measurable_at_this_grain |
| 8 | 346659/001 | 0.24 | 12.95 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 9 | 309907/489699218 | 0.23 | 14.06 | yes | out_of_support\|observed_not_measurable_at_this_grain |
| 10 | 368253/700378991 | 0.21 | 15.06 | yes | observed_not_measurable_at_this_grain |

## provider ranking

| Service | Local scopes | Entity rows | Expected events | Top-80% entity rows |
| --- | --- | --- | --- | --- |
| breast_imaging | 46 | 239 | 2,727.44 | 84 |
| biopsy_diagnostic | 46 | 239 | 3.05 | 47 |
| radiotherapy | 46 | 239 | 11.24 | 61 |
| hormonal_targeted_therapy | 46 | 239 | 13.68 | 81 |
| other_procedural | 46 | 239 | 2.10 | 78 |

Per-provider rows are not listed: the provider layer is PARTNER_CONFIDENTIAL.


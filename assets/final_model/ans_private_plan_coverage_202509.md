# Private medical-plan coverage in the North region (ANS, September 2025)

Context for Section 4.5 and the dashboard: the share of each North state's population that holds a private medical plan, and therefore the share of people the claims-based estimates can see. Used as context and as a consistency check, not as a model feature.

## Coverage rate (%)

Medical plans with or without dental coverage. Coverage rate = beneficiaries / resident population x 100.

| Area | State | Capital | Interior |
|---|---:|---:|---:|
| Rondônia (RO) | 9.7 | 17.7 | 6.4 |
| Acre (AC) | 5.3 | 10.7 | 1.1 |
| Amazonas (AM) | 16.5 | 30.3 | 0.7 |
| Roraima (RR) | 4.6 | 6.7 | 0.5 |
| Pará (PA) | 10.4 | 29.0 | 6.9 |
| Amapá (AP) | 8.2 | 11.1 | 3.7 |
| Tocantins (TO) | 8.4 | 19.4 | 5.6 |
| **North region** | **11.0** | **23.5** | **5.3** |
| **Brazil** | **25.0** | **41.5** | **20.1** |

Reference period: September 2025 (beneficiaries from SIB/ANS/MS 09/2025; population from DATASUS/IBGE 2024), published in the December 2025 edition of the Caderno.

## What this means for the estimates

- **The model sees a minority of the population.** Private medical-plan coverage in the North is 11.0%, less than half the national 25.0%. Claims-based utilization describes the roughly one in nine North residents who hold a plan, not the population as a whole.
- **Outside the capitals the base is thin.** Interior coverage is below 7% in every North state and below 1% in the interior of Amazonas (0.7%) and Roraima (0.5%). Municipality estimates outside the capitals rest on small beneficiary counts and carry wide uncertainty.
- **Consistency check.** Across the North region, most private-plan beneficiaries live in capital municipalities, so most of the model's exposure (active beneficiaries) should sit there too. This does not hold in every state: in Pará and Tocantins the capital is a small share of the population, so the interior holds more beneficiaries despite its lower rate. Derived from the rates above (the capital's share of the population is the state rate minus the interior rate, divided by the capital rate minus the interior rate), the capital holds about 67% of the region's beneficiaries but about 44% of Pará's and 47% of Tocantins's; the figures are approximate because the rates are rounded to one decimal. Compare the exposure split with beneficiary counts, not with these rates.
- **Barriers are not modeled.** Purchasing power and other access barriers raised by the partner have no municipality-level source in the project's data. This table does not measure them; it shows how much of the population sits outside private plans, whatever the reason, and therefore outside what the estimates can see.

## Notes

- The source table also reports a "Metropolitan region of the capital" column; in this edition it repeats the state value in every row, so it is left out.
- Exclusively dental plans are also reported in the source and are left out, since the project models medical claims.
- The workbook itself is not committed (`data/` is git-ignored). Reproduce with `python3 scripts/download_ans_caderno.py` and read sheet `tab 4` of `data/raw/ans/caderno/caderno_dez25.xls`.

## Reference

Agência Nacional de Saúde Suplementar (BR). Caderno de Informação da Saúde Suplementar: dezembro/2025 [Internet]. Rio de Janeiro: ANS; 2025 [cited 2026 Oct 5]. Available from: https://dadosabertos.ans.gov.br/FTP/PDA/caderno_de_informacao/2025/caderno_dez25.xls

# Medicina de Grupo - verticalization-proxy findings

Reference month: **2025-07**.

## Descriptive result

- Medicina de Grupo represents **42.60%** of active beneficiary links with known modality and **22.30%** of distinct breast-cancer healthcare events with known modality (representation gap **-20.31 pp**).
- Overall utilization: **673.95** events/100k active links for Medicina de Grupo vs **1743.27** for other known modalities (difference **-1069.32**; descriptive ratio **0.39×**).
- **Largest stable geography rate gap:** `RR` - Medicina de Grupo 425.53 vs other modalities 2116.85 events/100k links (difference -1691.32; ratio 0.20×).
- **Largest stable service rate gap:** `screening_imaging` - Medicina de Grupo 606.90 vs other modalities 1717.78 events/100k links (difference -1110.87; ratio 0.35×).

## Coverage and denominator checks

- Known-modality exposure included in proxy contrast: **2,016,539 active beneficiary links**.
- Exposure excluded from the Medicina-vs-others contrast because modality is missing: **0 links**.
- Distinct known-modality events included: **25,967**; missing-modality events kept outside the contrast: **0**.
- State-level tables exclude **0 links** and **0 events** with missing beneficiary-residence state.
- Service-level tables exclude **0 events** with missing service category; their exposure denominator remains the same modality-specific active-link base.
- Cells below **100 links** or **5 events** are flagged as descriptively unstable; the flag is not a significance test.

## Interpretation guardrail

These differences are **descriptive verticalization-proxy evidence only**. `Medicina de Grupo` is an ANS operator modality, not a verified operator-provider ownership relationship. The analysis therefore does **not** establish provider ownership, vertical integration, or a causal effect of verticalization. A stronger interpretation requires a separate, explicit, auditable ownership source linked to operators/providers.

"""Canonical domains shared by the schema, the fixture, the loader and the API.

These are the single source of truth for enumerated values. Where the sprint plan names
a value (evidence types, prediction origins, gate statuses) the plan is authoritative and
this module mirrors it.
"""

from __future__ import annotations

EVIDENCE_TYPES = (
    "OBSERVED",
    "OBSERVED_DERIVED",
    "MODEL_PREDICTED",
    "POST_STRATIFIED",
    "SCENARIO_ALLOCATED",
)

PREDICTION_ORIGINS = (
    "OOF_DEVELOPMENT",
    "SEALED_HOLDOUT",
    "OUT_OF_TIME",
    "OPERATIONAL",
)

# The out-of-time test months (#188/#198). A month inside this window is scored out of time
# unless the caller overrides it; anything else is operational.
OUT_OF_TIME_MONTHS = ("202508", "202509", "202510", "202511", "202512")


def default_prediction_origin(period_code: str) -> str:
    """The origin a month gets when the caller does not name one."""
    return "OUT_OF_TIME" if period_code in OUT_OF_TIME_MONTHS else "OPERATIONAL"

GATE_STATUSES = ("PASS", "WARN", "BLOCK")

AGE_BUCKET_ORDER = ("<40", "40-49", "50-59", "60-69", "70+", "Unknown")

NORTH_STATES = ("AC", "AM", "AP", "PA", "RO", "RR", "TO")

SERVICES = (
    "biopsy_diagnostic",
    "breast_imaging",
    "hormonal_targeted_therapy",
    "other_procedural",
    "radiotherapy",
)

SEXES = ("Feminino", "Masculino")

PROXY_NOTE = (
    "Cross-service aggregates are reported as service-event equivalents, never as patients."
)


def ordered(values, order: tuple[str, ...]) -> list[str]:
    present = set(values)
    return [value for value in order if value in present] + sorted(present - set(order))

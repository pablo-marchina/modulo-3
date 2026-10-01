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

# How many census members a (municipality, sex, age bucket) stratum must carry before its
# plan shares are treated as supported. The census is an exact 1/5 uniform subsample of the
# V2 population, so a stratum's shares are proportionally exact at any support; the
# threshold exists because a stratum resting on one or two members cannot be shown without
# telling the reader so. Measured on 202507, 30 members covers 53.9% of the exposure.
MIN_CENSUS_SUPPORT = 30

SUPPORT_LEVELS = ("ADEQUATE", "THIN")

# The plan-grain expansion of one period is 616,950 rows for 202507, so /plans is paged.
DEFAULT_PLANS_LIMIT = 200
MAX_PLANS_LIMIT = 5000
MAX_PLANS_FILTER_VALUES = 200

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

# The beneficiary census reports 13 raw FAIXA_ETARIA values while the V2 table reports the six
# AGE_BUCKET_ORDER buckets. Post-stratification joins the two, so the mapping lives here and is
# applied by the loader. Every V2 stratum resolves to a bucket, and every census row resolves
# to a bucket, so the join never loses a row to an unmapped label.
CENSUS_AGE_BUCKETS = {
    "Menos de 1 ano": "<40",
    "1 a 4 anos": "<40",
    "5 a 9 anos": "<40",
    "10 a 14 anos": "<40",
    "15 a 19 anos": "<40",
    "20 a 29 anos": "<40",
    "30 a 39 anos": "<40",
    "40 a 49 anos": "40-49",
    "50 a 59 anos": "50-59",
    "60 a 69 anos": "60-69",
    "70 a 79 anos": "70+",
    "80 anos ou mais": "70+",
    "Nao identificado": "Unknown",
}

PROXY_NOTE = (
    "Cross-service aggregates are reported as service-event equivalents, never as patients."
)

PLAN_NOTE = (
    "Plan behaviour is not modeled: every plan carries the municipality rate for the same "
    "profile, split in proportion to the plan's census members in that stratum. Exposure and "
    "expected events are post-stratified, so both are estimates."
)


def support_level(support_n: int) -> str:
    """Whether a stratum's census support is strong enough to show without a caveat."""
    return "ADEQUATE" if support_n >= MIN_CENSUS_SUPPORT else "THIN"


def ordered(values, order: tuple[str, ...]) -> list[str]:
    present = set(values)
    return [value for value in order if value in present] + sorted(present - set(order))

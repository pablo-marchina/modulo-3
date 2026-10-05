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

# The out-of-time test window lives in src/final_model/config.py (TEST_MONTHS), the pre-registered
# source of truth, and is read by app/ingest.py so the two cannot drift.

GATE_STATUSES = ("PASS", "WARN", "BLOCK")

# How many census members a (municipality, sex, age bucket) stratum must carry before its plan
# shares are treated as supported. On 202507 the census exposure equals the V2 exposure in every
# stratum (the V2-to-census ratio is 1.0), so a stratum's shares are exact; what varies is the
# member count behind them. The threshold exists because a stratum resting on one or two members
# cannot be shown without telling the reader so: those thin strata hold 1.1% of the served
# exposure, which is why the gate grades their *exposure share* rather than their count.
MIN_CENSUS_SUPPORT = 30

SUPPORT_LEVELS = ("ADEQUATE", "THIN")

# Census-support gate config. The gate is graded per request on the share of the served exposure
# that rests on thin strata, so a warning means the reader is actually exposed to thin support
# rather than that some stratum somewhere is thin. Bump PLANS_GATE_CONFIG_VERSION whenever a
# value here changes, so the served behaviour is traceable to one config version.
PLANS_GATE_CONFIG_VERSION = "202507-1"
PLANS_THIN_EXPOSURE_SHARE_MAX = 0.05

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

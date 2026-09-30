"""Editable configuration for the Artifact 8 QA harness.

Kept separate from `qa_config.py` on purpose: Artifact 7 is frozen, so its
configuration must not move when Artifact 8 grows a new check. Update this
file when the reference month, the sealed-holdout size or the external
reference editions change, and the checks keep working without an edit.
"""

REFERENCE_MONTH = "202507"

# --- Municipality identifiers -------------------------------------------------
# ANS publishes the IBGE municipality code without its check digit, so the
# canonical width is 6 (`120040`, Rio Branco), not the 7 of the full IBGE code.
# Every source in this project agrees on that width; normalization pads to it
# rather than assuming it, so a zero-padded export stays comparable.
CANONICAL_MUNICIPALITY_ID_WIDTH = 6

# Values that mean "no identifier" in the CSV exports this project reads.
NULL_ID_TOKENS = ("", "na", "n/a", "nan", "none", "null", "<na>")

# The sealed holdout is fixed by the pipeline's deterministic split manifest.
# These are the counts the manifest and the ART-7 release manifest both carry.
EXPECTED_SEALED_MUNICIPALITIES = 93
EXPECTED_DEVELOPMENT_MUNICIPALITIES = 357

# --- Project data (git-ignored; checks SKIP where it is absent) ---------------
DATA_DIR = "data/interim"
MODELING_TABLE = f"modeling_dataset_v2_{REFERENCE_MONTH}.csv"
SPLIT_MANIFEST = f"municipality_split_manifest_v2_{REFERENCE_MONTH}.csv"
CENSUS_TABLE = f"beneficiary_exposure_north_{REFERENCE_MONTH}.csv"

GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"
SPLIT_COLUMN = "split"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
CENSUS_STATE_COLUMN = "SG_UF"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
COUNT_COLUMN = "claim_count"

SEALED_LABEL = "sealed_holdout"
DEVELOPMENT_LABEL = "development"

# --- Target formula -----------------------------------------------------------
# The V2 target is a rate per 1000 links: claim_count / exposure * 1000, with
# `rate_per_link` the same quotient unscaled. Zero-exposure rows are defined to
# be zero rather than undefined, which is what the pipeline writes.
TARGET_COLUMN = "rate_per_1000"
RATE_PER_LINK_COLUMN = "rate_per_link"
TARGET_SCALE = 1000.0
# Relative tolerance: these columns are recomputed from the same float inputs,
# so the only expected difference is the last bit of the mantissa.
TARGET_RELATIVE_TOLERANCE = 1e-9

# --- Frozen ART-7 artifact this harness reads but never writes ----------------
FROZEN_CONFIG = "assets/model_comparison/results/rf_frozen_config.json"
FROZEN_COUNT_FIELD = "sealed_holdout_municipalities_verified"
RELEASE_MANIFEST = "assets/model_comparison/results/art7_release_manifest_202507.json"
# Where the root cause of the recorded count is written down.
FINDING_DOC = "documents/artifact8_qa_harness.md"

# --- ANS Caderno de Informação da Saúde Suplementar ---------------------------
# External authoritative reference for beneficiaries per federative unit. The
# publication lags a quarter, so the September edition reports June and the
# December edition reports September. July 2025 sits between the two, which is
# what makes them a usable bracket for the project's July census.
NORTH_STATES = ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]
CADERNO_DIR = "data/raw/ans/caderno"
CADERNO_EDITIONS = {
    "caderno_set25.xls": "2025-06",
    "caderno_dez25.xls": "2025-09",
}
# Table 4 of the Caderno is the beneficiaries-per-federative-unit table. The
# marker is matched against accent-folded, case-folded row text.
CADERNO_TABLE_LABEL = "Tabela 4"  # the same thing, spelled for a human reader
CADERNO_TABLE_MARKER = r"tabela\s*4\b"
# A later "Tabela N" heading ends table 4.
CADERNO_TABLE_END_MARKER = r"tabela\s*(?!4\b)\d+\b"
# "more than a few percent away from both reference points": a state is flagged
# only when July misses June *and* September by more than this.
CADERNO_TOLERANCE_PCT = 5.0

# Full state names as the Caderno spells them, folded on lookup so "Rondônia"
# and "RONDONIA" both resolve.
CADERNO_STATE_NAMES = {
    "acre": "AC",
    "amazonas": "AM",
    "amapa": "AP",
    "para": "PA",
    "rondonia": "RO",
    "roraima": "RR",
    "tocantins": "TO",
}

# --- Defaults, all relative to the repository root ----------------------------
DEFAULT_NOTEBOOK = "notebooks/7_model_comparison.ipynb"
DEFAULT_RESULTS = "assets/model_comparison/results"

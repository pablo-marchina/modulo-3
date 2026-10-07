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
FINDING_DOC = "documents/extras/artifact8_qa_harness.md"

# --- Final-report figure lock (#182) ------------------------------------------
# The manifest the figure build writes; the checksum must stay byte-for-byte the
# Artifact 7 contract, so a figure lock and the frozen visual lock agree.
REPORT_FIGURES_MANIFEST = (
    "assets/final_model/report_figures/report_figures_manifest_2025.json"
)
REPORT_FIGURES_HASH_CONTRACT = (
    "sha256; text sources normalized to LF line endings, figures as raw bytes"
)
# The submission-facing document the figures must eventually be cited in. The
# citation sub-check is soft until the final report carries them (out of scope
# for the figure issue), so it skips rather than fails.
FINAL_DOC = "documents/documentation.md"

# --- ANS Caderno de Informação da Saúde Suplementar ---------------------------
# External authoritative reference, published quarterly with a one-quarter lag,
# so the September edition reports June and the December edition reports
# September. July 2025 sits between those two reference points.
#
# What table 4 actually contains: the *coverage rate* per federative unit, not a
# beneficiary count. No table in the Caderno publishes medical-plan
# beneficiaries per state directly. Two of its tables together do, with no
# external population figure needed:
#
#   table 4  medical rate m and dental-only rate d, per state, as percentages
#            of the same population
#   table 14 total beneficiaries per state, medical and dental-only combined
#
#   medical beneficiaries = total x m / (m + d)
#
# Both tables come from the same edition and the same competency, so the
# population they share cancels out.
NORTH_STATES = ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]
CADERNO_DIR = "data/raw/ans/caderno"
CADERNO_SOURCE_URL = "https://dadosabertos.ans.gov.br/FTP/PDA/caderno_de_informacao/2025"
CADERNO_EDITIONS = {
    "caderno_set25.xls": "2025-06",
    "caderno_dez25.xls": "2025-09",
}

# Each table is its own sheet in the workbook, named "tab N".
CADERNO_RATE_SHEET = "tab 4"
CADERNO_RATE_LABEL_COLUMN = 0
CADERNO_RATE_MEDICAL_COLUMN = 1   # "Assistência médica com ou sem odontologia"
CADERNO_RATE_DENTAL_COLUMN = 5    # "Exclusivamente odontológico"
CADERNO_TOTAL_SHEET = "tab 14"
CADERNO_TOTAL_LABEL_COLUMN = 0
CADERNO_TOTAL_COLUMN = 2          # "Beneficiários (jun/2025)" or "(set/2025)"
# Headings the sheets must carry, folded before matching, so a future edition
# that renumbers or restructures its tables is caught instead of misread.
CADERNO_RATE_SHEET_MARKER = "tabela 4"
CADERNO_RATE_MEDICAL_MARKER = "assistencia medica"
CADERNO_RATE_DENTAL_MARKER = "exclusivamente odontologico"
CADERNO_TOTAL_SHEET_MARKER = "tabela 14"
CADERNO_TOTAL_COLUMN_MARKER = "beneficiarios"

# The rates are published rounded to one decimal, so the derived split is a band
# rather than a point. The check compares against the band, not its midpoint.
CADERNO_RATE_DECIMALS = 1
# "more than a few percent away from both reference points": a state is flagged
# only when July misses the June band *and* the September band by more than this.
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

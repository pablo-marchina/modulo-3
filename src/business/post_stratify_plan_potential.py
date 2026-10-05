#!/usr/bin/env python3
"""Plan x city post-stratification (#206): potential by plan and municipality, July 2025.

Take the ANS beneficiary census at its true grain (municipality x operator x plan x age bucket x
sex), cross it with the five modeled services, and score every cell with the July development
stratified rate table from `src/final_model/scoring.py`. The result is the plan-by-city view of
potential the partner asked for.

The one assumption that makes this possible is written on every row and stated in the summary:
`plan_behavior_modeled=false` and `post_stratification_assumption=shared_rate_within_profile`. The
rate table is a state x service x age bucket x sex benchmark, so a municipality inherits its
state's rate and the operator/plan keys do not change it. Splitting a municipality's exposure
across plans is therefore a post-stratification of the municipality potential, not a model of plan
behavior; no plan-level model is fitted or refit here.

Conservation is a hard gate: inside a profile (`CD_MUNICIPIO`, `category`, `age_bucket`, `SEXO`)
every plan must carry the same rate, and the plan-level expected events must sum to
`rate/1000 * exposure`. If either fails the run aborts and nothing is written. Before scoring, a
row with complete keys whose stratum is absent from the rate table also aborts: `scoring.predict`
would silently apply its table-mean fallback, which conserves by construction and would mask a
broken rate join. Exposure whose municipality, state, operator, plan, age or sex key is missing is
tagged by reason and imputed with a sentinel so the cell stays conservable; it is never silently
dropped. The committed provider name `NM_RAZAO_SOCIAL` is never read into an analysis frame and
never reaches the summary.

Outputs
    outputs/business/post_stratified_plan_city_202507.csv   plan-level rows (git-ignored, *.csv)
    outputs/business/missing_key_exposure_202507.csv        missing-key exposure by reason (*.csv)
    assets/business/plan_city_summary_202507.md             committed summary (IDs only, no names)

Usage
    pixi run post-stratify-plan
    pixi run post-stratify-plan --uf AC
    python src/business/post_stratify_plan_potential.py --selfcheck
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# `scoring.py` lives in src/final_model/ and imports src/evaluation/ on its own sys.path; add its
# directory so `import scoring` resolves exactly as the notebook and the final-model tests do.
_FINAL_MODEL_DIR = str(Path(__file__).resolve().parents[1] / "final_model")
if _FINAL_MODEL_DIR not in sys.path:
    sys.path.insert(0, _FINAL_MODEL_DIR)
import scoring  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

REFERENCE_MONTH = "202507"
# ICB competence label in the census file itself, e.g. "2025-07" from "202507".
ICB_REFERENCE_MONTH = f"{REFERENCE_MONTH[:4]}-{REFERENCE_MONTH[4:]}"

NORTH_STATES = ("AC", "AM", "AP", "PA", "RO", "RR", "TO")
SERVICES = (
    "breast_imaging",
    "biopsy_diagnostic",
    "radiotherapy",
    "hormonal_targeted_therapy",
    "other_procedural",
)
AGE_BUCKETS = ("<40", "40-49", "50-59", "60-69", "70+", "Unknown")
AGE_UNKNOWN = "Unknown"
SEX_LEVELS = ("Feminino", "Masculino")

# Input paths (relative to --repo).
DATASET_PATH = Path(f"data/interim/modeling_dataset_v2_{REFERENCE_MONTH}.csv")
DEFAULT_ZIPS_DIR = Path(f"data/raw/ans/panel_2025/raw/beneficiarios/{REFERENCE_MONTH}/")
# Minimum support a development month must carry before its rows are used to fit the benchmark.
DEVELOPMENT_SPLIT = "development"

# Output paths (relative to --repo). The CSVs are git-ignored (`*.csv`), so the committed artifact
# is the markdown summary.
ROWS_OUT = Path(f"outputs/business/post_stratified_plan_city_{REFERENCE_MONTH}.csv")
MISSING_OUT = Path(f"outputs/business/missing_key_exposure_{REFERENCE_MONTH}.csv")
SUMMARY_OUT = Path(f"assets/business/plan_city_summary_{REFERENCE_MONTH}.md")

# The explicit assumption stamped on every row and in the summary header.
PLAN_BEHAVIOR_MODELED = False
POST_STRATIFICATION_ASSUMPTION = "shared_rate_within_profile"
EVIDENCE_TYPE = "POST_STRATIFIED"
DEFAULT_PREDICTION_ORIGIN = "OPERATIONAL"

# Conservation is enforced with this tolerance; the run aborts, nothing is clipped or repaired.
CONSERVATION_ATOL = 1e-6
CONSERVATION_RTOL = 1e-9

# Census column names and their harmonized twins.
CENSUS_STATE_COLUMN = "SG_UF"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
GROUP_COLUMN = "CD_MUNICIPIO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
COMPETENCE_COLUMN = "ID_CMPT_MOVEL"
PROVIDER_NAME_COLUMN = "NM_RAZAO_SOCIAL"

# The reason codes for a missing/out-of-domain key cell. `missing_age` also covers the harmonized
# `Unknown` bucket, which is a preserved "age unavailable" signal, not a real age band. Geography is
# included so a null municipality/state is counted here rather than silently scoring at the
# table-mean fallback; `assert_supported_strata` still guards the rate lookup for complete keys.
MISSING_REASONS = (
    "missing_municipality",
    "missing_state",
    "missing_operator",
    "missing_plan",
    "missing_age",
    "missing_sex",
)
# Only these reasons impute a benchmark stratum key (`SG_UF_BENEFICIARIO`, `age_bucket`, `SEXO`).
# Missing operator/plan/municipality leaves the stratum fully specified, so `assert_supported_strata`
# still checks it and must not exempt it.
STRATUM_MISSING_REASONS = ("missing_state", "missing_age", "missing_sex")
# Sentinels written in place of a missing key so every cell keeps a conservable profile.
MUNICIPALITY_SENTINEL = "UNKNOWN_MUNICIPALITY"
STATE_SENTINEL = "UNKNOWN_STATE"
OPERATOR_SENTINEL = "UNKNOWN_OPERATOR"
PLAN_SENTINEL = "UNKNOWN_PLAN"
SEX_SENTINEL = "Unknown"

# The plan identity is the key the issue fixes, and these id-only strings never carry a provider
# name (that column is not read into this frame at all).
PLAN_KEY = ("CD_OPERADORA", "CD_PLANO")

PROFILE_KEYS = ("CD_MUNICIPIO", "category", "age_bucket", "SEXO")
# Output row schema, in order.
OUTPUT_COLUMNS = [
    "reference_month",
    GROUP_COLUMN,
    "SG_UF",
    "CD_OPERADORA",
    "CD_PLANO",
    "category",
    "age_bucket",
    "SEXO",
    EXPOSURE_COLUMN,
    *scoring.CONTRACT_COLUMNS,
    "plan_behavior_modeled",
    "post_stratification_assumption",
    "missing_key_reasons",
]

TOP_N_PLANS = 10
# Cap on how many offending strata/municipalities an error message lists before eliding the rest.
UNSEEN_STRATA_REPORT_LIMIT = 10

# Harmonization to reuse from `notebooks/2_data_pipeline.ipynb` (census cell, execution_count 23:
# `AGE_BAND_HARMONIZATION`, and the canonical V2 cell, execution_count 24: `AGE_BUCKET_MAP` and
# the `SEXO` map). Restated here rather than imported so the module has no notebook dependency; a
# drift check against the notebook is the caller's responsibility when either map changes.
AGE_BAND_HARMONIZATION = {
    "Menos de 1 ano": "Menos de 1 ano",
    "1 a 4 anos": "1 a 4 anos",
    "5 a 9 anos": "5 a 9 anos",
    "10 a 14 anos": "10 a 14 anos",
    "15 a 17 anos": "15 a 19 anos",
    "18 a 19 anos": "15 a 19 anos",
    "20 a 24 anos": "20 a 29 anos",
    "25 a 29 anos": "20 a 29 anos",
    "30 a 34 anos": "30 a 39 anos",
    "35 a 39 anos": "30 a 39 anos",
    "40 a 44 anos": "40 a 49 anos",
    "45 a 49 anos": "40 a 49 anos",
    "50 a 54 anos": "50 a 59 anos",
    "55 a 59 anos": "50 a 59 anos",
    "60 a 64 anos": "60 a 69 anos",
    "65 a 69 anos": "60 a 69 anos",
    "70 a 74 anos": "70 a 79 anos",
    "75 a 79 anos": "70 a 79 anos",
    "80 anos ou mais": "80 anos ou mais",
    "Informada Incorr": "Nao identificado",
}
AGE_BUCKET_MAP = {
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
    # Unreachable in this module: `_harmonize_age` maps raw labels through `AGE_BAND_HARMONIZATION`
    # first, and the raw ICB label "Informada Incorr" becomes "Nao identificado", so this full-length
    # key is never produced. Retained only for parity with the canonical notebook map.
    "Informada Incorretamente": "Unknown",
    "Nao identificado": "Unknown",
}
# TP_SEXO is F/M in the ICB. Anything else (including a missing cell) falls out of this map and is
# tagged `missing_sex`, then imputed with the sex sentinel.
SEX_MAP = {"F": "Feminino", "M": "Masculino"}

# Census columns read by `load_census`. `NM_RAZAO_SOCIAL` is deliberately absent: the provider name
# is never read into this frame.
CENSUS_USECOLS = [
    COMPETENCE_COLUMN,
    CENSUS_STATE_COLUMN,
    "CD_MUNICIPIO",
    "CD_OPERADORA",
    "CD_PLANO",
    "TP_SEXO",
    "DE_FAIXA_ETARIA",
    "COBERTURA_ASSIST_PLAN",
    EXPOSURE_COLUMN,
]
CENSUS_CELL_KEYS = [
    "CD_MUNICIPIO",
    CENSUS_STATE_COLUMN,
    "CD_OPERADORA",
    "CD_PLANO",
    "age_bucket",
    "SEXO",
]
DENTAL_ONLY_COVERAGE = "Odontológico"


def _normalize_identifier(series: pd.Series) -> pd.Series:
    """Strings without inventing cross-source mappings, matching the pipeline's normalizer.

    Copied from `notebooks/2_data_pipeline.ipynb` (`normalize_identifier`): strip, drop a trailing
    `.0`, and turn empty/`nan` placeholders into `NA`.
    """
    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
        .replace({"": pd.NA, "<NA>": pd.NA, "nan": pd.NA})
    )


def _normalize_state(series: pd.Series) -> pd.Series:
    """`SG_UF` to a clean uppercase code; a stray space or case must not cause a silent fallback."""
    return _normalize_identifier(series).str.upper()


def _harmonize_age(raw: pd.Series) -> pd.Series:
    """Raw `DE_FAIXA_ETARIA` -> 10-year band -> modeling `age_bucket`.

    A null source band stays `Unknown`, a legitimate missing key. A non-null band absent from
    `AGE_BAND_HARMONIZATION` is a source-contract change, not missing data, so it aborts naming the
    unmapped band(s), mirroring `notebooks/2_data_pipeline.ipynb` cell 50.
    """
    band = raw.map(AGE_BAND_HARMONIZATION)
    unmapped = raw.notna() & band.isna()
    if unmapped.any():
        offenders = sorted(str(value) for value in raw[unmapped].unique())
        raise ValueError(
            f"Unmapped age bands found; update AGE_BAND_HARMONIZATION: {offenders}"
        )
    bucket = band.map(AGE_BUCKET_MAP)
    return bucket.fillna(AGE_UNKNOWN)


def _single_member(archive: zipfile.ZipFile, path: Path) -> str:
    """The one CSV member of an ANS ICB zip; refuse anything else."""
    members = archive.namelist()
    if len(members) != 1:
        raise ValueError(
            f"{path.name} holds {len(members)} members, expected exactly one"
        )
    return members[0]


def assert_municipality_single_state(census: pd.DataFrame) -> None:
    """Abort if one municipality code maps to more than one state in the census.

    The state-keyed benchmark rate is ambiguous if a municipality straddles states, so the
    pipeline's single-state assumption is asserted here rather than assumed. Null geography is
    excluded: those cells are counted by reason and never scored against a state rate.
    """
    known = census.dropna(subset=[GROUP_COLUMN, CENSUS_STATE_COLUMN])
    if known.empty:
        return
    states_per_municipality = known.groupby(GROUP_COLUMN, observed=True)[
        CENSUS_STATE_COLUMN
    ].nunique()
    offenders = states_per_municipality[states_per_municipality > 1]
    if len(offenders):
        detail = ", ".join(
            f"{municipality}: {int(count)} states"
            for municipality, count in offenders.head(
                UNSEEN_STRATA_REPORT_LIMIT
            ).items()
        )
        raise ValueError(
            f"{len(offenders)} municipality(ies) map to more than one state ({detail}); "
            "the state-keyed rate would be ambiguous"
        )


def load_census(
    states=NORTH_STATES,
    reference_month=REFERENCE_MONTH,
    zips_dir=DEFAULT_ZIPS_DIR,
) -> pd.DataFrame:
    """Beneficiary census at municipality x operator x plan x age bucket x sex, exposure summed.

    Reads each state's zip member with a `usecols` list that excludes `NM_RAZAO_SOCIAL`, asserts the
    ICB competence is the expected month, drops dental-only rows, harmonizes age/sex, normalizes the
    identifiers and `SG_UF` to clean strings, and aggregates `QT_BENEFICIARIO_ATIVO` with
    `dropna=False` so source missingness is preserved for `classify_missing_keys`. `zips_dir` is
    injectable so tests can feed fixture archives and never read `data/`.
    """
    icb_month = f"{reference_month[:4]}-{reference_month[4:]}"
    zips_dir = Path(zips_dir)
    chunks = []
    for uf in states:
        path = (
            zips_dir
            / f"pda-024-icb-{uf}-{reference_month[:4]}_{reference_month[4:]}.zip"
        )
        if not path.exists():
            raise FileNotFoundError(f"census zip for {uf} not found: {path}")
        with zipfile.ZipFile(path) as archive:
            member = _single_member(archive, path)
            with archive.open(member) as handle:
                frame = pd.read_csv(
                    handle,
                    sep=";",
                    encoding="utf-8-sig",
                    usecols=CENSUS_USECOLS,
                    dtype={
                        COMPETENCE_COLUMN: "string",
                        CENSUS_STATE_COLUMN: "string",
                        "CD_MUNICIPIO": "string",
                        "CD_OPERADORA": "string",
                        "CD_PLANO": "string",
                        "TP_SEXO": "string",
                        "DE_FAIXA_ETARIA": "string",
                        "COBERTURA_ASSIST_PLAN": "string",
                    },
                )
        bad_month = (
            frame.loc[frame[COMPETENCE_COLUMN] != icb_month, COMPETENCE_COLUMN]
            .dropna()
            .unique()
        )
        if len(bad_month):
            raise ValueError(
                f"{path.name} carries competência(s) other than {icb_month}: {bad_month.tolist()}"
            )
        frame = frame.loc[frame["COBERTURA_ASSIST_PLAN"] != DENTAL_ONLY_COVERAGE].copy()
        frame["age_bucket"] = _harmonize_age(frame["DE_FAIXA_ETARIA"])
        frame["SEXO"] = frame["TP_SEXO"].map(SEX_MAP)
        for identifier in ("CD_MUNICIPIO", "CD_OPERADORA", "CD_PLANO"):
            frame[identifier] = _normalize_identifier(frame[identifier])
        frame[CENSUS_STATE_COLUMN] = _normalize_state(frame[CENSUS_STATE_COLUMN])
        frame[EXPOSURE_COLUMN] = pd.to_numeric(frame[EXPOSURE_COLUMN], errors="raise")
        cell = frame.groupby(
            CENSUS_CELL_KEYS,
            as_index=False,
            dropna=False,
            observed=True,
        )[EXPOSURE_COLUMN].sum()
        chunks.append(cell)

    if not chunks:
        raise ValueError("load_census was given no states")
    census = pd.concat(chunks, ignore_index=True)
    # One state file can repeat a cell across chunks; collapse once more at the same grain.
    census = census.groupby(
        CENSUS_CELL_KEYS, as_index=False, dropna=False, observed=True
    )[EXPOSURE_COLUMN].sum()
    assert_municipality_single_state(census)
    return census


def classify_missing_keys(census: pd.DataFrame) -> pd.DataFrame:
    """Add one boolean column per missing reason to the census cells.

    A key is missing when it is null or out of domain: municipality/state/operator/plan null, age
    null or the harmonized `Unknown`, sex null or not one of `SEX_LEVELS`. Reasons are not mutually
    exclusive: a cell can fail two keys and is then counted under both.
    """
    classified = census.copy()
    classified["missing_municipality"] = classified[GROUP_COLUMN].isna()
    classified["missing_state"] = classified[CENSUS_STATE_COLUMN].isna()
    classified["missing_operator"] = classified["CD_OPERADORA"].isna()
    classified["missing_plan"] = classified["CD_PLANO"].isna()
    classified["missing_age"] = classified["age_bucket"].isna() | (
        classified["age_bucket"] == AGE_UNKNOWN
    )
    classified["missing_sex"] = classified["SEXO"].isna() | ~classified["SEXO"].isin(
        SEX_LEVELS
    )
    return classified


def impute_missing_keys(classified: pd.DataFrame) -> pd.DataFrame:
    """Fill missing keys with sentinels and attach the `|`-joined `missing_key_reasons`.

    Every cell keeps a complete, scorable profile after this step, so a missing key is counted
    rather than dropped. The reason string is empty exactly when the cell is complete.
    """
    tagged = classified.copy()
    tagged[GROUP_COLUMN] = tagged[GROUP_COLUMN].fillna(MUNICIPALITY_SENTINEL)
    tagged[CENSUS_STATE_COLUMN] = tagged[CENSUS_STATE_COLUMN].fillna(STATE_SENTINEL)
    tagged["CD_OPERADORA"] = tagged["CD_OPERADORA"].fillna(OPERATOR_SENTINEL)
    tagged["CD_PLANO"] = tagged["CD_PLANO"].fillna(PLAN_SENTINEL)
    tagged["age_bucket"] = tagged["age_bucket"].fillna(AGE_UNKNOWN)
    tagged["SEXO"] = tagged["SEXO"].where(tagged["SEXO"].isin(SEX_LEVELS), SEX_SENTINEL)
    flags = tagged[list(MISSING_REASONS)].to_numpy(dtype=bool)
    tagged["missing_key_reasons"] = [
        "|".join(code for code, present in zip(MISSING_REASONS, row) if present)
        for row in flags
    ]
    return tagged


def missing_key_table(census: pd.DataFrame) -> pd.DataFrame:
    """Exposure carried by each missing reason, plus the distinct-missing/complete reconciliation.

    `n_cells`/`plan_exposure` for a reason count every cell that fails that key (a cell failing two
    keys appears in both reasons). `distinct_missing` counts cells with at least one reason and
    `complete` the rest, so `complete + distinct_missing` equals the census size exactly.
    """
    exposure = census[EXPOSURE_COLUMN]
    any_missing = census[list(MISSING_REASONS)].to_numpy(dtype=bool).any(axis=1)

    rows = []
    for reason in MISSING_REASONS:
        mask = census[reason].to_numpy(dtype=bool)
        rows.append(
            {
                "reason": reason,
                "n_cells": int(mask.sum()),
                "plan_exposure": float(exposure[mask].sum()),
            }
        )
    rows.append(
        {
            "reason": "distinct_missing",
            "n_cells": int(any_missing.sum()),
            "plan_exposure": float(exposure[any_missing].sum()),
        }
    )
    rows.append(
        {
            "reason": "complete",
            "n_cells": int((~any_missing).sum()),
            "plan_exposure": float(exposure[~any_missing].sum()),
        }
    )
    return pd.DataFrame(rows, columns=["reason", "n_cells", "plan_exposure"])


def fit_municipality_rate_table(repo_root: Path = REPO_ROOT) -> scoring.RateTable:
    """Fit the July development rate table, once, from `scoring.py`. No other refit here."""
    path = Path(repo_root) / DATASET_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"July modeling dataset not found: {path} (run `pixi run rebuild-modeling-v2`)"
        )
    frame = pd.read_csv(path, dtype={"CD_MUNICIPIO_BENEFICIARIO": str})
    dev = frame.loc[frame["split"] == DEVELOPMENT_SPLIT].copy()
    return scoring.fit_rate_table(dev, REFERENCE_MONTH)


def build_profile_frame(census_tagged: pd.DataFrame, services=SERVICES) -> pd.DataFrame:
    """Cross-join the census cells with the service list, at the scoring contract's column names."""
    services_frame = pd.DataFrame({"category": list(services)})
    profile = census_tagged.merge(services_frame, how="cross")
    profile = profile.rename(columns={CENSUS_STATE_COLUMN: STATE_COLUMN})
    keep = [
        GROUP_COLUMN,
        STATE_COLUMN,
        "CD_OPERADORA",
        "CD_PLANO",
        "category",
        "age_bucket",
        "SEXO",
        EXPOSURE_COLUMN,
        "missing_key_reasons",
    ]
    return profile[keep].reset_index(drop=True)


def assert_supported_strata(
    profile_frame: pd.DataFrame, table: scoring.RateTable
) -> None:
    """Fail closed if a row with a fully specified stratum is absent from the fitted rate table.

    `scoring.predict` silently assigns its table-mean fallback to any unseen stratum
    (`evaluation_benchmark.py`), which would make a broken rate join conserve by construction.
    Only a row whose stratum key was itself imputed (`missing_state`/`missing_age`/`missing_sex`)
    is allowed to fall back. A stratum that is complete because it was never missing (including a
    row whose only missing key is a non-stratum one such as operator or plan) must resolve to a
    real stratum, otherwise the join is broken and the run aborts before scoring or writing.
    """
    keys = pd.MultiIndex.from_frame(profile_frame[scoring.STRATUM_KEYS])
    unseen = ~keys.isin(table.rates.index)
    reasons = profile_frame["missing_key_reasons"]
    stratum_imputed = reasons.str.contains(
        "|".join(STRATUM_MISSING_REASONS), regex=True, na=False
    ).to_numpy()
    unseen_unexempted = unseen & ~stratum_imputed
    if not unseen_unexempted.any():
        return
    distinct = profile_frame.loc[
        unseen_unexempted, scoring.STRATUM_KEYS
    ].drop_duplicates()
    listed = [
        tuple(row)
        for row in distinct.head(UNSEEN_STRATA_REPORT_LIMIT).itertuples(index=False)
    ]
    raise ValueError(
        f"rate join is broken: {len(distinct)} complete-key stratum/strata are absent from the "
        f"fitted rate table (first {len(listed)}: {listed}); refusing to score them with the "
        "table-mean fallback"
    )


def score_plan_rows(
    profile_frame: pd.DataFrame, table: scoring.RateTable
) -> pd.DataFrame:
    """Score the profile frame with `scoring.predict` and attach the plan/assumption columns."""
    assert_supported_strata(profile_frame, table)
    contract = scoring.predict(
        profile_frame, table, DEFAULT_PREDICTION_ORIGIN, evidence_type=EVIDENCE_TYPE
    )
    identifiers = (
        profile_frame[
            [
                GROUP_COLUMN,
                STATE_COLUMN,
                "CD_OPERADORA",
                "CD_PLANO",
                "category",
                "age_bucket",
                "SEXO",
                EXPOSURE_COLUMN,
                "missing_key_reasons",
            ]
        ]
        .rename(columns={STATE_COLUMN: "SG_UF"})
        .reset_index(drop=True)
    )
    scored = pd.concat([identifiers, contract.reset_index(drop=True)], axis=1)
    scored["reference_month"] = REFERENCE_MONTH
    scored["plan_behavior_modeled"] = PLAN_BEHAVIOR_MODELED
    scored["post_stratification_assumption"] = POST_STRATIFICATION_ASSUMPTION
    return scored[OUTPUT_COLUMNS]


def _format_profile(group_key) -> str:
    key = group_key if isinstance(group_key, tuple) else (group_key,)
    return ", ".join(f"{name}={value}" for name, value in zip(PROFILE_KEYS, key))


def enforce_conservation(scored: pd.DataFrame) -> pd.DataFrame:
    """Abort unless plans sum to the profile rate times exposure; return one row per profile.

    Guard 1 (the broken-join tripwire): every plan inside a profile must carry the same
    `predicted_rate_per_1000`. Guard 2: the plan-level `predicted_expected_events` must sum to
    `rate/1000 * exposure` within `atol=1e-6, rtol=1e-9`. Nothing is clipped or repaired: a
    violation raises a `ValueError` naming the offending profile with its allocated and target
    events, and the caller writes nothing.
    """
    grouped = scored.groupby(
        list(PROFILE_KEYS), dropna=False, observed=True, sort=False
    )
    rate_nunique = grouped["predicted_rate_per_1000"].nunique(dropna=False)
    rate_first = grouped["predicted_rate_per_1000"].first()
    exposure = grouped[EXPOSURE_COLUMN].sum()
    allocated = grouped["predicted_expected_events"].sum()
    target = rate_first / scoring.RATE_SCALE * exposure
    deviation = (allocated - target).abs()

    offending = rate_nunique[rate_nunique != 1]
    if len(offending):
        group_key = deviation.loc[offending.index].idxmax()
        distinct_rates = sorted(
            grouped["predicted_rate_per_1000"].get_group(group_key).unique().tolist()
        )
        raise ValueError(
            "conservation violated: plans in one profile carry more than one rate at "
            f"{_format_profile(group_key)}: {int(rate_nunique.loc[group_key])} distinct rates "
            f"{distinct_rates}; allocated {float(allocated.loc[group_key])} vs target "
            f"{float(target.loc[group_key])} expected events"
        )

    within = np.isclose(
        allocated.to_numpy(dtype=float),
        target.to_numpy(dtype=float),
        atol=CONSERVATION_ATOL,
        rtol=CONSERVATION_RTOL,
    )
    if not within.all():
        bad = pd.Series(deviation.to_numpy(), index=deviation.index)[~within]
        group_key = bad.idxmax()
        raise ValueError(
            "conservation violated: plan-level expected events do not sum to rate x exposure at "
            f"{_format_profile(group_key)}: allocated {float(allocated.loc[group_key])} vs target "
            f"{float(target.loc[group_key])} expected events"
        )

    profile = pd.DataFrame(
        {
            "n_plans": grouped.size(),
            "exposure": exposure,
            "rate_per_1000": rate_first,
            "allocated_events": allocated,
            "target_events": target,
            "abs_deviation": deviation,
            "within_tolerance": within,
        }
    ).reset_index()
    return profile[
        [
            *PROFILE_KEYS,
            "n_plans",
            "exposure",
            "rate_per_1000",
            "allocated_events",
            "target_events",
            "abs_deviation",
            "within_tolerance",
        ]
    ]


def collect_provider_names(
    states=NORTH_STATES,
    reference_month=REFERENCE_MONTH,
    zips_dir=DEFAULT_ZIPS_DIR,
) -> list[str]:
    """Provider names read for the leakage guard only, from the name column alone.

    This is the one place `NM_RAZAO_SOCIAL` is touched. Only that single column is read, and the
    result is a list of distinct names passed to `assert_no_provider_names`; it never joins an
    analysis frame and never reaches an output artifact.
    """
    names: set[str] = set()
    zips_dir = Path(zips_dir)
    for uf in states:
        path = (
            zips_dir
            / f"pda-024-icb-{uf}-{reference_month[:4]}_{reference_month[4:]}.zip"
        )
        with zipfile.ZipFile(path) as archive:
            member = _single_member(archive, path)
            with archive.open(member) as handle:
                column = pd.read_csv(
                    handle,
                    sep=";",
                    encoding="utf-8-sig",
                    usecols=[PROVIDER_NAME_COLUMN],
                )[PROVIDER_NAME_COLUMN]
        names.update(str(value) for value in column.dropna().unique())
    return sorted(names)


def assert_no_provider_names(text: str, provider_names) -> None:
    """Raise if any provider name appears in `text`. The summary is written only after this passes."""
    for name in provider_names:
        if pd.isna(name):
            continue
        candidate = str(name)
        if not candidate:
            continue
        if candidate in text:
            raise ValueError(
                f"provider name leaked into the summary text: {candidate!r}"
            )


def write_rows(scored: pd.DataFrame, path: Path) -> Path:
    """Write the plan-level rows CSV in the fixed output schema; git-ignored by `*.csv`."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    scored[OUTPUT_COLUMNS].to_csv(path, index=False)
    return path


def write_missing(missing_table: pd.DataFrame, path: Path) -> Path:
    """Write the missing-key exposure table CSV; git-ignored by `*.csv`."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    missing_table.to_csv(path, index=False)
    return path


def write_summary(text: str, path: Path, provider_names) -> Path:
    """Write the committed summary, but only after the provider-name guard passes."""
    assert_no_provider_names(text, provider_names)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _markdown_table(headers, rows, right_align=None):
    if right_align is None:
        right_align = [False] * len(headers)
    lines = [
        "| " + " | ".join(str(header) for header in headers) + " |",
        "|" + "|".join("---:" if flag else "---" for flag in right_align) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def count_plan_keys_by_category(scored: pd.DataFrame, services=SERVICES) -> pd.Series:
    """Distinct `(CD_OPERADORA, CD_PLANO)` pairs per service, the card key used by `plan_count`.

    Counting `CD_PLANO` alone understates the key: the same plan code can appear under different
    operators and would collapse to one, so section 3 must count the pair like section 2 does.
    """
    return (
        scored.drop_duplicates(subset=["category", *PLAN_KEY])
        .groupby("category", observed=True)
        .size()
        .reindex(list(services), fill_value=0)
        .astype(int)
    )


def aggregate_summary(
    scored: pd.DataFrame,
    conservation: pd.DataFrame,
    missing_table: pd.DataFrame,
    census: pd.DataFrame,
    states,
    services=SERVICES,
) -> dict:
    """Every aggregate the summary renders, computed from the run that also wrote the rows."""
    coverage = (
        scored.groupby("category", observed=True)
        .agg(
            n_rows=("category", "size"),
            exposure=(EXPOSURE_COLUMN, "sum"),
            allocated_events=("predicted_expected_events", "sum"),
            n_municipalities=(GROUP_COLUMN, "nunique"),
        )
        .reindex(list(services))
    )
    # `n_plans` is the distinct card key `(CD_OPERADORA, CD_PLANO)`, matching `plan_count` below.
    coverage["n_plans"] = count_plan_keys_by_category(scored, services)
    plan_totals = (
        scored.groupby(["CD_OPERADORA", "CD_PLANO"], observed=True)
        .agg(
            exposure=(EXPOSURE_COLUMN, "sum"),
            allocated_events=("predicted_expected_events", "sum"),
            n_municipalities=(GROUP_COLUMN, "nunique"),
            n_services=("category", "nunique"),
        )
        .reset_index()
        .sort_values("allocated_events", ascending=False)
    )
    missing = missing_table.set_index("reason")
    complete_cells = int(missing.loc["complete", "n_cells"])
    distinct_missing = int(missing.loc["distinct_missing", "n_cells"])
    scope_total = int(len(census))
    return {
        "states": list(states),
        "row_count": int(len(scored)),
        "profile_count": int(len(conservation)),
        "municipality_count": int(scored[GROUP_COLUMN].nunique()),
        "plan_count": int(scored.groupby(list(PLAN_KEY), observed=True).ngroups),
        "total_exposure": float(scored[EXPOSURE_COLUMN].sum()),
        "total_allocated_events": float(scored["predicted_expected_events"].sum()),
        "max_abs_deviation": float(conservation["abs_deviation"].max()),
        "tolerance": {"atol": CONSERVATION_ATOL, "rtol": CONSERVATION_RTOL},
        "coverage": coverage.reset_index().to_dict(orient="records"),
        "missing": missing_table.to_dict(orient="records"),
        "missing_reconciliation": {
            "scope_total": scope_total,
            "complete": complete_cells,
            "distinct_missing": distinct_missing,
            "reconciles": bool(complete_cells + distinct_missing == scope_total),
        },
        "top_plans": plan_totals.head(TOP_N_PLANS).to_dict(orient="records"),
    }


def render_summary(summary: dict) -> str:
    """Render the committed markdown: header, scope, conservation, coverage, missing, top plans."""
    states = ", ".join(summary["states"])
    recon = summary["missing_reconciliation"]
    tolerance = summary["tolerance"]
    max_dev = summary["max_abs_deviation"]
    conservation_pass = bool(
        summary["profile_count"] > 0
        and np.isfinite(max_dev)
        and max_dev
        <= tolerance["atol"]
        + tolerance["rtol"] * abs(summary["total_allocated_events"])
    )

    coverage_rows = [
        [
            record["category"],
            int(record["n_rows"]),
            int(record["n_municipalities"]),
            int(record["n_plans"]),
            f"{float(record['exposure']):,.0f}",
            f"{float(record['allocated_events']):,.1f}",
        ]
        for record in summary["coverage"]
    ]
    missing_rows = [
        [
            record["reason"],
            int(record["n_cells"]),
            f"{float(record['plan_exposure']):,.0f}",
        ]
        for record in summary["missing"]
    ]
    plan_rows = [
        [
            record["CD_OPERADORA"],
            record["CD_PLANO"],
            f"{float(record['exposure']):,.0f}",
            f"{float(record['allocated_events']):,.1f}",
            int(record["n_municipalities"]),
            int(record["n_services"]),
        ]
        for record in summary["top_plans"]
    ]
    verification_rows = [
        [
            "Conservation holds per profile (plans sum to rate x exposure)",
            f"{'PASS' if conservation_pass else 'FAIL'}: {summary['profile_count']:,} profiles, "
            f"max abs deviation {max_dev:.3e} against atol={tolerance['atol']:.0e}, "
            f"rtol={tolerance['rtol']:.0e}.",
        ],
        [
            "Missing-key exposure is counted, not dropped",
            f"{recon['distinct_missing']:,} cells carry at least one missing key; complete + "
            f"distinct = {recon['complete']:,} + {recon['distinct_missing']:,} = "
            f"{recon['scope_total']:,} sums to the census scope "
            f"({'reconciles' if recon['reconciles'] else 'DOES NOT RECONCILE'}).",
        ],
        [
            "No provider names in this summary",
            "The provider-name column is excluded from the census read; the rendered text is "
            "checked by `assert_no_provider_names` before the file is written.",
        ],
        [
            "The output flags the assumption",
            f"`plan_behavior_modeled`={str(PLAN_BEHAVIOR_MODELED).lower()}, "
            f"`post_stratification_assumption`={POST_STRATIFICATION_ASSUMPTION} on every row. In "
            "the CSV the flag is a real boolean column; this markdown renders it lowercase.",
        ],
        [
            "Conservation is enforced before any write",
            "`main` calls `enforce_conservation` and only then writes the rows, the missing table "
            "and this summary; a violation raises and no artifact is written.",
        ],
    ]

    lines = [
        f"# Plan x city post-stratification -- July 2025 (issue #206)",
        "",
        "> Generated by `src/business/post_stratify_plan_potential.py` "
        "(`pixi run post-stratify-plan`). Potential by plan and municipality for the July 2025 "
        "North Region beneficiary census.",
        "",
        f"> Reference month: {ICB_REFERENCE_MONTH}. States: {states}.",
        "",
        "> Rate source: the July development stratified rate table fitted by "
        '`src/final_model/scoring.py` (`fit_rate_table(dev, "202507")`). Benchmark grain: state x '
        "service x age bucket x sex (`SG_UF_BENEFICIARIO`, `category`, `age_bucket`, `SEXO`); a "
        "municipality inherits its state's rate.",
        "",
        f"> Assumption, stated on every row: `plan_behavior_modeled=false` and "
        f"`post_stratification_assumption=shared_rate_within_profile`. The plan keys "
        "(`CD_OPERADORA`, `CD_PLANO`) do not change the rate; the rate is shared inside a profile "
        "and the plan split is a post-stratification of municipality potential, not a model of plan "
        "behavior.",
        "",
        "## 1. What this is, and what it is not",
        "",
        "**Is:** an operational potential table at the plan x municipality x service x age x sex "
        "grain. Each census cell's active-beneficiary exposure is multiplied by the municipality's "
        "state/service/age/sex benchmark rate to give expected events, and every plan cell in a "
        "profile carries that same rate.",
        "",
        "**Is not:** a plan-behavior model. No estimator is fitted or refit; `scoring.py`'s frozen "
        f"July table is the only rate source. `plan_behavior_modeled=false` is therefore literal: "
        "the operator and plan keys are inherited dimensions, not modeled drivers of demand.",
        "",
        "## 2. Conservation",
        "",
        "Every profile is the tuple `(CD_MUNICIPIO, category, age_bucket, SEXO)`. Inside a profile "
        "all plans must share one rate, and the plan expected events must sum to "
        "`rate/1000 * exposure`. The run aborts on any violation and writes nothing.",
        "",
        f"- Profiles checked: {summary['profile_count']:,}",
        f"- Row count: {summary['row_count']:,} across {summary['municipality_count']:,} "
        f"municipalities and {summary['plan_count']:,} plan keys "
        "`(CD_OPERADORA, CD_PLANO)`",
        f"- Max absolute deviation: {max_dev:.3e} expected events",
        f"- Tolerance: atol={tolerance['atol']:.0e}, rtol={tolerance['rtol']:.0e}",
        f"- Result: {'PASS' if conservation_pass else 'FAIL'}",
        "",
        "## 3. Coverage per service",
        "",
        "Exposure is the census `QT_BENEFICIARIO_ATIVO` summed at this grain; expected events are "
        "the plan-level `predicted_expected_events` summed.",
        "",
        _markdown_table(
            [
                "service",
                "rows",
                "municipalities",
                "plan keys (CD_OPERADORA, CD_PLANO)",
                "exposure",
                "allocated events",
            ],
            coverage_rows,
            [False, True, True, True, True, True],
        ),
        "",
        "## 4. Missing-key exposure",
        "",
        "A key is missing when it is null or out of domain (age `Unknown` counts as missing). "
        "Missing cells are tagged by reason and imputed with a sentinel so they stay conservable; "
        "they are counted here, never dropped. A cell failing two keys is counted under both "
        "reason rows, while `distinct_missing`/`complete` partition the census once.",
        "",
        _markdown_table(
            ["reason", "cells", "plan exposure"],
            missing_rows,
            [False, True, True],
        ),
        "",
        f"Reconciliation: `complete` {recon['complete']:,} + `distinct_missing` "
        f"{recon['distinct_missing']:,} = {recon['scope_total']:,} census cells "
        f"({'reconciles' if recon['reconciles'] else 'DOES NOT RECONCILE'}).",
        "",
        "## 5. Top plans by allocated events",
        "",
        "Plan-level totals across all services and municipalities. IDs only: no provider name is "
        "carried into this artifact.",
        "",
        _markdown_table(
            [
                "CD_OPERADORA",
                "CD_PLANO",
                "exposure",
                "allocated events",
                "municipalities",
                "services",
            ],
            plan_rows,
            [False, False, True, True, True, True],
        ),
        "",
        "## 6. Verification",
        "",
        _markdown_table(["Check", "Evidence"], verification_rows),
        "",
        "Regenerate with `pixi run post-stratify-plan`; run the data-free conservation tests with "
        "`pixi run test-post-stratify`.",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Plan x city post-stratification (#206)."
    )
    parser.add_argument(
        "--selfcheck", action="store_true", help="run synthetic self-checks only"
    )
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--uf",
        action="append",
        dest="ufs",
        default=None,
        help="state to include; repeatable, defaults to all seven North states",
    )
    parser.add_argument(
        "--census-zips-dir",
        type=Path,
        default=None,
        help="directory holding the ICB zips; defaults to the repo data path",
    )
    parser.add_argument("--rows-out", type=Path, default=None)
    parser.add_argument("--missing-out", type=Path, default=None)
    parser.add_argument("--summary-out", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.selfcheck:
        _selfcheck()
        return 0

    repo = args.repo.resolve()
    states = tuple(args.ufs) if args.ufs else NORTH_STATES
    unknown = [uf for uf in states if uf not in NORTH_STATES]
    if unknown:
        raise SystemExit(
            f"unknown/non-North state(s): {unknown}; expected from {NORTH_STATES}"
        )
    zips_dir = args.census_zips_dir or (repo / DEFAULT_ZIPS_DIR)
    rows_out = (repo / ROWS_OUT) if args.rows_out is None else args.rows_out
    missing_out = (repo / MISSING_OUT) if args.missing_out is None else args.missing_out
    summary_out = (repo / SUMMARY_OUT) if args.summary_out is None else args.summary_out

    print(f"Fitting the {REFERENCE_MONTH} development rate table ...", flush=True)
    table = fit_municipality_rate_table(repo)

    print(f"Loading census for: {', '.join(states)} ...", flush=True)
    census = load_census(states, REFERENCE_MONTH, zips_dir)
    tagged = impute_missing_keys(classify_missing_keys(census))
    missing_table = missing_key_table(tagged)

    print(
        f"Census cells: {len(tagged):,}. Cross-joining with {len(SERVICES)} services ...",
        flush=True,
    )
    profile = build_profile_frame(tagged, SERVICES)
    scored = score_plan_rows(profile, table)
    print(
        f"Scored {len(scored):,} plan-level rows. Enforcing conservation ...",
        flush=True,
    )

    # Conservation is validated BEFORE any write.
    conservation = enforce_conservation(scored)
    print(
        f"Conservation PASS: {len(conservation):,} profiles, max abs deviation "
        f"{float(conservation['abs_deviation'].max()):.3e}.",
        flush=True,
    )

    provider_names = collect_provider_names(states, REFERENCE_MONTH, zips_dir)
    summary = aggregate_summary(
        scored, conservation, missing_table, tagged, states, SERVICES
    )
    markdown = render_summary(summary)

    # The provider-name guard runs before any write: a leak aborts with nothing on disk.
    assert_no_provider_names(markdown, provider_names)

    write_rows(scored, rows_out)
    write_missing(missing_table, missing_out)
    write_summary(markdown, summary_out, provider_names)

    recon = summary["missing_reconciliation"]
    print()
    print(f"  rows          -> {rows_out}")
    print(f"  missing       -> {missing_out}")
    print(f"  summary       -> {summary_out}")
    print(
        f"  profiles {summary['profile_count']:,} | rows {summary['row_count']:,} | "
        f"max abs deviation {summary['max_abs_deviation']:.3e}"
    )
    print(
        f"  missing cells {recon['distinct_missing']:,} distinct "
        f"({recon['complete']:,} complete; reconciles={recon['reconciles']})"
    )
    fallback = scored["fallback_level"].eq(scoring.FALLBACK_TABLE_MEAN)
    fallback_complete = int((fallback & scored["missing_key_reasons"].eq("")).sum())
    fallback_imputed = int((fallback & scored["missing_key_reasons"].ne("")).sum())
    print(
        f"  unseen strata {fallback_complete:,} complete (must be 0; fail-closed), "
        f"{fallback_imputed:,} imputed (fallback allowed)"
    )
    return 0


def _synthetic_rate_table(states, services, age_buckets, sexo_levels, seed=7):
    """A synthetic development rate table, shaped exactly like `scoring.fit_rate_table` output."""
    rng = np.random.default_rng(seed)
    strata = pd.MultiIndex.from_product(
        [states, services, age_buckets, sexo_levels],
        names=scoring.STRATUM_KEYS,
    ).to_frame(index=False)
    strata["QT_BENEFICIARIO_ATIVO"] = rng.integers(50, 500, len(strata)).astype(float)
    strata["rate_per_1000"] = 2.0 + rng.gamma(2.0, 1.0, len(strata))
    strata["split"] = DEVELOPMENT_SPLIT
    return scoring.fit_rate_table(strata, "selfcheck")


def _synthetic_census(seed=11):
    """A small census at the aggregate grain, with one cell per missing-key reason and one clean."""
    rng = np.random.default_rng(seed)
    rows = [
        # complete cells
        ("110001", "AC", "000701", "111", "40-49", "Feminino", 100.0),
        ("110001", "AC", "000701", "222", "40-49", "Feminino", 50.0),
        ("110001", "AC", "000702", "333", "50-59", "Masculino", 80.0),
        ("120002", "RO", "000703", "444", "70+", "Feminino", 40.0),
        # missing operator
        ("120002", "RO", None, "555", "50-59", "Feminino", 25.0),
        # missing plan
        ("130003", "AM", "000704", None, "60-69", "Masculino", 15.0),
        # missing age (unknown bucket)
        ("130003", "AM", "000705", "666", AGE_UNKNOWN, "Feminino", 30.0),
        # missing sex (out of domain)
        ("140004", "PA", "000706", "777", "40-49", "X", 20.0),
        # two reasons at once (operator + plan)
        ("140004", "PA", None, None, "<40", "Masculino", 10.0),
    ]
    census = pd.DataFrame(
        rows,
        columns=[
            "CD_MUNICIPIO",
            "SG_UF",
            "CD_OPERADORA",
            "CD_PLANO",
            "age_bucket",
            "SEXO",
            EXPOSURE_COLUMN,
        ],
    )
    # Random exposure would make the reconciliation checks awkward; the fixed values above are the
    # fixture. The rng keeps the helper honest about being synthetic.
    _ = rng
    return census


def _selfcheck() -> None:
    """Synthetic-only checks: never reads `data/`, safe to run in CI."""
    states = ("AC", "RO", "AM", "PA")
    table = _synthetic_rate_table(states, SERVICES, AGE_BUCKETS, SEX_LEVELS)
    census = _synthetic_census()

    classified = classify_missing_keys(census)
    assert set(classified.columns) >= set(MISSING_REASONS)
    assert int(classified["missing_operator"].sum()) == 2
    assert int(classified["missing_plan"].sum()) == 2
    assert int(classified["missing_age"].sum()) == 1
    assert int(classified["missing_sex"].sum()) == 1

    tagged = impute_missing_keys(classified)
    # Every cell is conservable after imputation: no null in any key.
    assert (
        not tagged[["CD_OPERADORA", "CD_PLANO", "age_bucket", "SEXO"]]
        .isna()
        .any()
        .any()
    )
    reasons = dict(
        zip(
            tagged["CD_MUNICIPIO"] + "|" + tagged["age_bucket"],
            tagged["missing_key_reasons"],
        )
    )
    assert "missing_operator|missing_plan" in set(tagged["missing_key_reasons"])

    missing = missing_key_table(tagged)
    indexed = missing.set_index("reason")
    assert int(indexed.loc["complete", "n_cells"]) + int(
        indexed.loc["distinct_missing", "n_cells"]
    ) == len(census)
    # A cell failing two keys counts in both reason rows but once in distinct_missing.
    assert int(indexed.loc["distinct_missing", "n_cells"]) == 5
    assert int(indexed.loc["missing_operator", "n_cells"]) == 2
    assert np.isclose(
        float(indexed.loc["complete", "plan_exposure"])
        + float(indexed.loc["distinct_missing", "plan_exposure"]),
        float(census[EXPOSURE_COLUMN].sum()),
    )

    profile = build_profile_frame(tagged, SERVICES)
    assert len(profile) == len(tagged) * len(SERVICES)
    scored = score_plan_rows(profile, table)
    assert list(scored.columns) == OUTPUT_COLUMNS
    assert scored["plan_behavior_modeled"].eq(False).all()
    assert (
        scored["post_stratification_assumption"]
        .eq(POST_STRATIFICATION_ASSUMPTION)
        .all()
    )
    assert scored["evidence_type"].eq(EVIDENCE_TYPE).all()
    assert scored["prediction_origin"].eq(DEFAULT_PREDICTION_ORIGIN).all()

    conservation = enforce_conservation(scored)
    assert conservation["within_tolerance"].all()
    assert float(conservation["abs_deviation"].max()) <= CONSERVATION_ATOL
    # One row per distinct profile, not per cell: plan cells in the same
    # (municipality, service, age, sex) tuple share one profile.
    expected_profiles = scored.groupby(
        list(PROFILE_KEYS), dropna=False, observed=True
    ).ngroups
    assert len(conservation) == expected_profiles

    # Guard 1: perturb one plan's rate so its profile has two distinct rates.
    broken = scored.copy()
    target_profile = (
        (broken["CD_MUNICIPIO"] == "110001")
        & (broken["category"] == SERVICES[0])
        & (broken["age_bucket"] == "40-49")
        & (broken["SEXO"] == "Feminino")
    )
    first = broken.index[target_profile][0]
    broken.loc[first, "predicted_rate_per_1000"] = (
        broken.loc[first, "predicted_rate_per_1000"] + 1000.0
    )
    try:
        enforce_conservation(broken)
    except ValueError as exc:
        assert "110001" in str(exc), str(exc)
    else:
        raise AssertionError(
            "enforce_conservation accepted a profile with two distinct rates"
        )

    # Guard 2: keep one rate but corrupt the events so the sum no longer matches.
    broken2 = scored.copy()
    broken2.loc[broken2.index[0], "predicted_expected_events"] = (
        broken2.loc[broken2.index[0], "predicted_expected_events"] + 1.0
    )
    try:
        enforce_conservation(broken2)
    except ValueError:
        pass
    else:
        raise AssertionError("enforce_conservation accepted a broken event sum")

    summary = aggregate_summary(scored, conservation, missing, tagged, states, SERVICES)
    markdown = render_summary(summary)
    assert summary["missing_reconciliation"]["reconciles"] is True
    assert "shared_rate_within_profile" in markdown

    # Provider-name guard: a known name is refused, and an unknown one passes.
    provider = "UNIMED SEGUROS SAUDE S/A"
    assert_no_provider_names(markdown, [provider])
    try:
        assert_no_provider_names(markdown + f"\n{provider}\n", [provider])
    except ValueError:
        pass
    else:
        raise AssertionError("assert_no_provider_names accepted a leaked provider name")

    # Full round trip through a fixture zip whose CSV carries NM_RAZAO_SOCIAL: load_census must
    # exclude the column, and the rendered summary must omit the name.
    with tempfile.TemporaryDirectory() as tmp:
        zips_dir = Path(tmp)
        provider_name = "OPERADORA FICTICIA LTDA"
        csv_lines = [
            "ID_CMPT_MOVEL;CD_OPERADORA;NM_RAZAO_SOCIAL;SG_UF;CD_MUNICIPIO;TP_SEXO;"
            "DE_FAIXA_ETARIA;CD_PLANO;COBERTURA_ASSIST_PLAN;QT_BENEFICIARIO_ATIVO",
            f"2025-07;000701;{provider_name};AC;110001;F;40 a 44 anos;111;"
            "Médico-hospitalar;100",
            "2025-07;000702;OUTRA OPERADORA LTDA;AC;110001;M;50 a 54 anos;222;"
            "Médico-hospitalar;60",
            "2025-07;000703;TERCEIRA OPERADORA LTDA;AC;110001;F;10 a 14 anos;333;"
            "Odontológico;999",
        ]
        csv_bytes = ("\n".join(csv_lines) + "\n").encode("utf-8-sig")
        # The requested state is AC, so the fixture zip must be named for AC and carry SG_UF=AC.
        with zipfile.ZipFile(zips_dir / "pda-024-icb-AC-2025_07.zip", "w") as archive:
            archive.writestr("pda-024-icb-AC-2025_07.csv", csv_bytes)

        loaded = load_census(("AC",), REFERENCE_MONTH, zips_dir)
        assert "NM_RAZAO_SOCIAL" not in loaded.columns
        # Dental-only row dropped; two medical rows aggregated to two cells.
        assert len(loaded) == 2
        assert np.isclose(float(loaded[EXPOSURE_COLUMN].sum()), 160.0)
        assert provider_name not in loaded.to_csv(index=False)

        fixture_table = _synthetic_rate_table(
            ("AC",), SERVICES, AGE_BUCKETS, SEX_LEVELS
        )
        fixture_tagged = impute_missing_keys(classify_missing_keys(loaded))
        fixture_scored = score_plan_rows(
            build_profile_frame(fixture_tagged, SERVICES), fixture_table
        )
        fixture_conservation = enforce_conservation(fixture_scored)
        fixture_summary = aggregate_summary(
            fixture_scored,
            fixture_conservation,
            missing_key_table(fixture_tagged),
            fixture_tagged,
            ("AC",),
            SERVICES,
        )
        fixture_markdown = render_summary(fixture_summary)
        # The markdown must not carry the fixture name, so the guard passes (raises nothing).
        assert provider_name not in fixture_markdown
        assert_no_provider_names(fixture_markdown, [provider_name])

    print("post-stratify self-check OK")


if __name__ == "__main__":
    raise SystemExit(main())

"""Month loader for the Artifact 8 out-of-time test.

`load_test_months` reads the five test months (202508 to 202512) from the 2025 panel and checks each
one before anything is scored. A month that fails any check is blocked and dropped with its reasons,
never repaired and never zero-filled (`preregistration_art8.json`, `test_scope.month_gate`). The caller
applies the rest of the rule: with fewer than 3 months passing, no challenger can replace the table.

What the loader does and does not touch:
- it reads only the months in `config.TEST_MONTHS`; any other month, July included, is refused;
- the expected columns, state, service, age bucket and sex values are fixed below, and the expected
  municipality set and state of each municipality come from the July split manifest, so no other
  month's file is read to learn what "complete" means;
- the `split` label of every row is taken from that manifest and overwrites whatever the month file
  carries, so the sealed municipalities are the same 93 in every month and are never recomputed;
- it fits and scores nothing.

    python -m unittest discover -s tests -p test_out_of_time.py
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from . import config
except ImportError:  # run outside the package
    import config  # type: ignore[no-redef]

PANEL_DIR = Path("data/interim/panel_2025")
PANEL_FILE = "modeling_dataset_v2_{month}.csv"

EXPECTED_COLUMNS = (
    config.GROUP_COLUMN, config.STATE_COLUMN, "category", "age_bucket", "SEXO",
    config.EXPOSURE_COLUMN, "claim_count", "rate_per_link", config.TARGET_COLUMN, config.SPLIT_COLUMN,
)
STATES = ("AC", "AM", "AP", "PA", "RO", "RR", "TO")
AGE_BUCKETS = ("<40", "40-49", "50-59", "60-69", "70+", "Unknown")
SEXES = ("Feminino", "Masculino")
STRATUM_KEYS = [config.GROUP_COLUMN, "category", "age_bucket", "SEXO"]
DEVELOPMENT, SEALED = "development", "sealed_holdout"
EXPECTED_SEALED_MUNICIPALITIES = 93  # preregistration_art8.json: test_scope.secondary_populations
RATE_TOLERANCE = 1e-6  # rate_per_1000 must equal claim_count / exposure * 1000 (the #185 grain invariant)


@dataclass
class LoadedMonths:
    """Months that passed (month code -> frame, with `split` from the manifest) and the blocked ones."""

    months: dict[str, pd.DataFrame] = field(default_factory=dict)
    blocked: list[dict] = field(default_factory=list)  # [{"month": "202509", "reasons": ["..."]}]

    @property
    def available(self) -> list[str]:
        return sorted(self.months)


def load_split_manifest(path: Path) -> pd.DataFrame:
    """The July municipality split: one row per municipality, with its state and development/sealed label."""
    manifest = pd.read_csv(path, dtype={config.GROUP_COLUMN: str})
    needed = {config.GROUP_COLUMN, config.STATE_COLUMN, config.SPLIT_COLUMN}
    if not needed <= set(manifest.columns):
        raise ValueError(f"{path} lacks the columns {sorted(needed - set(manifest.columns))}")
    if manifest[config.GROUP_COLUMN].duplicated().any():
        raise ValueError(f"{path} lists a municipality more than once")
    labels = set(manifest[config.SPLIT_COLUMN])
    if labels != {DEVELOPMENT, SEALED}:
        raise ValueError(f"{path} has split labels {sorted(labels)}, expected development and sealed_holdout")
    sealed = int((manifest[config.SPLIT_COLUMN] == SEALED).sum())
    if sealed != EXPECTED_SEALED_MUNICIPALITIES:
        raise ValueError(f"{path} seals {sealed} municipalities, the pre-registration fixes {EXPECTED_SEALED_MUNICIPALITIES}")
    return manifest


def check_month(df: pd.DataFrame, manifest: pd.DataFrame) -> list[str]:
    """Reasons the month must be blocked; an empty list means it passes."""
    if len(df) == 0:
        return ["the file has no data rows"]
    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    extra = [c for c in df.columns if c not in EXPECTED_COLUMNS]
    if missing or extra:
        reasons = []
        if missing:
            reasons.append(f"missing columns {missing}")
        if extra:
            reasons.append(f"unexpected columns {extra}")
        return reasons  # nothing below is meaningful without the schema

    reasons = []
    for column, allowed in (("category", config.SERVICES), (config.STATE_COLUMN, STATES),
                            ("age_bucket", AGE_BUCKETS), ("SEXO", SEXES)):
        unknown = sorted(set(df[column].dropna().astype(str)) - set(allowed))
        if unknown or df[column].isna().any():
            reasons.append(f"{column} has values outside the expected set: {unknown or 'missing values'}")

    exposure = pd.to_numeric(df[config.EXPOSURE_COLUMN], errors="coerce")
    if not np.isfinite(exposure).all() or (exposure <= 0).any():
        reasons.append(f"{config.EXPOSURE_COLUMN} is not positive and finite in every row "
                       f"({int((~np.isfinite(exposure) | (exposure <= 0)).sum())} rows)")
    claims = pd.to_numeric(df["claim_count"], errors="coerce")
    if not np.isfinite(claims).all() or (claims < 0).any() or (claims != np.floor(claims)).any():
        reasons.append("claim_count is not a finite, non-negative whole number in every row")
    rate = pd.to_numeric(df[config.TARGET_COLUMN], errors="coerce")
    if not np.isfinite(rate).all() or (rate < 0).any():
        reasons.append(f"{config.TARGET_COLUMN} is not finite and non-negative in every row")
    elif not reasons and ((claims / exposure * 1000 - rate).abs() > RATE_TOLERANCE).any():
        reasons.append(f"{config.TARGET_COLUMN} does not equal claim_count / {config.EXPOSURE_COLUMN} * 1000")

    keys = df[STRATUM_KEYS].astype(str)
    if keys.duplicated().any():
        reasons.append(f"{int(keys.duplicated().sum())} duplicate municipality, service, age bucket and sex cells")

    expected = set(manifest[config.GROUP_COLUMN])
    found = set(df[config.GROUP_COLUMN].astype(str))
    if found != expected:
        reasons.append(f"municipality set differs from the manifest ({len(expected - found)} absent, "
                       f"{len(found - expected)} unexpected)")
    else:
        state_of = manifest.set_index(config.GROUP_COLUMN)[config.STATE_COLUMN]
        wrong_state = (df[config.GROUP_COLUMN].astype(str).map(state_of) != df[config.STATE_COLUMN].astype(str)).sum()
        if wrong_state:
            reasons.append(f"{int(wrong_state)} rows carry a state that differs from the manifest")
    return reasons


def load_test_months(repo: Path = config.REPO_ROOT, months=config.TEST_MONTHS, panel_dir: Path = PANEL_DIR,
                     manifest_path: Path = config.SPLIT_MANIFEST_PATH) -> LoadedMonths:
    """Read and check the test months; return those that pass and the blocked ones with their reasons."""
    not_test = [m for m in months if m not in config.TEST_MONTHS]
    if not_test:
        raise ValueError(f"only the test months {config.TEST_MONTHS} may be read, got {not_test}")
    manifest = load_split_manifest(repo / manifest_path)
    label_of = manifest.set_index(config.GROUP_COLUMN)[config.SPLIT_COLUMN]

    result = LoadedMonths()
    for month in months:
        path = repo / panel_dir / PANEL_FILE.format(month=month)
        if not path.is_file():
            result.blocked.append({"month": month, "reasons": [f"{path.name} not found"]})
            continue
        try:
            df = pd.read_csv(path, dtype={config.GROUP_COLUMN: str})
        except pd.errors.EmptyDataError:
            result.blocked.append({"month": month, "reasons": ["the file is empty"]})
            continue
        except (pd.errors.ParserError, UnicodeDecodeError) as exc:
            result.blocked.append({"month": month, "reasons": [f"the file cannot be read: {exc}"]})
            continue
        reasons = check_month(df, manifest)
        if reasons:
            result.blocked.append({"month": month, "reasons": reasons})
            continue
        df = df.copy()
        df[config.SPLIT_COLUMN] = df[config.GROUP_COLUMN].map(label_of)  # from the manifest, never recomputed
        result.months[month] = df
    return result

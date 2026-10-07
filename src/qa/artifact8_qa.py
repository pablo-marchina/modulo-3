#!/usr/bin/env python3
"""Artifact 8 (Final Model) QA harness for group G03.

A standing guard against the class of defect that produced
`"sealed_holdout_municipalities_verified": 186` in the frozen ART-7 config when
the sealed holdout holds 93 municipalities: identifiers compared across sources
without being normalized first. Every identifier this harness touches passes
through `normalize_municipality_id`, so the harness cannot repeat the bug it
exists to catch.

It also cross-validates the project's own July census against an external
authoritative source, ANS's *Caderno de Informação da Saúde Suplementar*, so a
drift in the census is caught against something outside the repository rather
than against another copy of the same numbers.

Like the Artifact 7 harness, this one only reports: it fixes nothing, it writes
no file, and it never edits the frozen ART-7 package it reads.

Usage
    pixi run python src/qa/artifact8_qa.py
    pixi run python src/qa/artifact8_qa.py --selftest
    pixi run python src/qa/artifact8_qa.py --caderno-dir path/to/cadernos
    pixi run python src/qa/artifact8_qa.py --execute      # re-runs notebooks/8_final_model.ipynb first
    pixi run python src/qa/artifact8_qa.py --execute --notebook-only   # only the notebook 8 checks

Every check returns PASS, FAIL or SKIP. SKIP means the input is not on this
machine, which is the normal state for the git-ignored data and for CI. The
process exits 1 if any check fails.

`--selftest` is stdlib-only by design, so CI can run it on a bare Python image
with no project data and no scientific stack.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notebook8_checks as nb8  # noqa: E402
import qa8_config as cfg  # noqa: E402
import xls_reader  # noqa: E402
from artifact7_qa import FAIL, PASS, SKIP, Report, content_sha256  # noqa: E402


# --------------------------------------------------------------------------
# identifier normalization: the one function every check compares through
# --------------------------------------------------------------------------

def normalize_municipality_id(value, width: int = cfg.CANONICAL_MUNICIPALITY_ID_WIDTH):
    """Return a municipality code as a canonical zero-padded digit string.

    The sealed-holdout count bug this harness exists to catch came from
    comparing `110004` (int, from a `read_csv` with inferred dtypes) with
    `"110004"` (str, from a `read_csv` with `dtype=str`). Those are unequal in
    Python, so a union of the two sealed sets doubled instead of collapsing.
    Normalizing first is what makes the comparison mean what it reads like.

    Handled, because each one occurs in a real export of this project's data:

    - `int` and `numpy` integers, the inferred dtype of an unquoted code column
    - `str`, with surrounding whitespace or quotes
    - `"110004.0"` and `110004.0`, the float round-trip a missing value in the
      column forces pandas into
    - `"0110004"`, a zero-padded export, which pads to the same canonical width
      as `110004` so both sides still match

    Returns None for a value that carries no identifier (empty, NA, NaN), so a
    caller can count rejects instead of silently comparing against `"nan"`. A
    code that is not purely numeric is returned stripped but otherwise
    untouched: this function normalizes representation, it never invents a
    mapping between differently-spelled codes.
    """
    if value is None:
        return None
    # bool is an int subclass, and a True municipality code is nonsense.
    if isinstance(value, bool):
        return None
    if isinstance(value, float):
        # NaN is the float pandas uses for a missing code.
        if value != value:
            return None
        if value.is_integer():
            value = int(value)
    if isinstance(value, int):
        text = str(value)
    else:
        text = str(value).strip().strip("'\"").strip()
    if text.lower() in cfg.NULL_ID_TOKENS:
        return None
    # A float round-trip leaves a trailing ".0"; a genuine code has no decimals.
    if re.fullmatch(r"\d+\.0+", text):
        text = text.split(".", 1)[0]
    if not text.isdigit():
        return text
    # Leading zeros are padding, never part of the code: an export padded to the
    # full 7-digit IBGE width and one at ANS's 6 must land on the same key. The
    # significant digits are what identify the municipality, so they are
    # recovered first and then padded once to the canonical width. A code that
    # is genuinely wider (an IBGE code carrying its check digit) has no leading
    # zero to strip and so is left alone rather than conflated with a shorter one.
    significant = text.lstrip("0") or "0"
    return significant.zfill(width) if len(significant) < width else significant


def normalized_id_set(values) -> tuple[set, int]:
    """Return (normalized ids, number of values that carried no identifier)."""
    ids, rejected = set(), 0
    for raw in values:
        normalized = normalize_municipality_id(raw)
        if normalized is None:
            rejected += 1
        else:
            ids.add(normalized)
    return ids, rejected


# --------------------------------------------------------------------------
# loading helpers (stdlib only, so --selftest runs on a bare Python image)
# --------------------------------------------------------------------------

def read_rows(path: Path, delimiter: str = ",") -> list:
    """Read a CSV into dicts. utf-8-sig, because the ANS exports carry a BOM."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def require_columns(rows: list, columns, label: str) -> list:
    """Return the missing column names, so a caller reports instead of raising."""
    if not rows:
        return [f"{label} is empty"]
    return [c for c in columns if c not in rows[0]]


def fold(text: str) -> str:
    """Accent- and case-folded text, for matching Portuguese labels.

    'Rondônia', 'RONDONIA' and ' rondonia ' all fold to the same key, so the
    Caderno's own spelling does not have to be guessed exactly.
    """
    decomposed = unicodedata.normalize("NFKD", str(text))
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", stripped).strip().lower()


def parse_number(text):
    """Parse a Caderno cell into a float, or None when it is not a number.

    Handles the Brazilian convention the publication uses ('2.014.130' and
    '1.234,5') as well as the plain one ('2014130', '1234.5'), by deciding
    which separator is the decimal one from its position rather than assuming a
    locale.
    """
    if text is None:
        return None
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return float(text)
    raw = str(text).strip().replace("\xa0", " ").replace(" ", "")
    if not raw or raw in {"-", "--", "n/d", "N/D", "..."}:
        return None
    negative = raw.startswith("(") and raw.endswith(")")
    raw = raw.strip("()").lstrip("+")
    if raw.startswith("-"):
        negative, raw = True, raw[1:]
    if not re.fullmatch(r"[\d.,]+", raw):
        return None
    if "," in raw and "." in raw:
        # The rightmost separator is the decimal one.
        decimal = "," if raw.rfind(",") > raw.rfind(".") else "."
        raw = raw.replace("," if decimal == "." else ".", "")
        raw = raw.replace(decimal, ".")
    elif "," in raw:
        # A single comma is decimal unless it groups thousands ('2,014,130').
        raw = raw.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", raw) else raw.replace(",", ".")
    elif raw.count(".") > 1 or re.fullmatch(r"\d{1,3}(\.\d{3})+", raw):
        raw = raw.replace(".", "")
    try:
        number = float(raw)
    except ValueError:
        return None
    return -number if negative else number


# --------------------------------------------------------------------------
# check: sealed-holdout identifier counts
# --------------------------------------------------------------------------

CRIT_IDS = "Identifier normalization (the 93-against-186 defect class)"


def check_sealed_holdout_ids(report, repo: Path) -> None:
    data = repo / cfg.DATA_DIR
    manifest_path = data / cfg.SPLIT_MANIFEST
    frame_path = data / cfg.MODELING_TABLE
    absent = [p.name for p in (manifest_path, frame_path) if not p.exists()]
    if absent:
        # Every check this function owns reports its own SKIP. A check that
        # simply prints nothing when its input is missing is indistinguishable
        # from a check that was never written.
        for name in ("sealed_ids_agree", "sealed_ids_count", "sealed_ids_dtype_gap"):
            report.add(name, CRIT_IDS, SKIP,
                       "git-ignored project data is not on this machine", absent)
        return

    manifest = read_rows(manifest_path)
    frame = read_rows(frame_path)
    missing = (require_columns(manifest, (cfg.GROUP_COLUMN, cfg.SPLIT_COLUMN), cfg.SPLIT_MANIFEST)
               + require_columns(frame, (cfg.GROUP_COLUMN, cfg.SPLIT_COLUMN), cfg.MODELING_TABLE))
    if missing:
        for name in ("sealed_ids_agree", "sealed_ids_count", "sealed_ids_dtype_gap"):
            report.add(name, CRIT_IDS, FAIL, "expected columns are missing", missing)
        return

    def sealed(rows):
        return [r[cfg.GROUP_COLUMN] for r in rows if r[cfg.SPLIT_COLUMN] == cfg.SEALED_LABEL]

    manifest_ids, manifest_rejects = normalized_id_set(sealed(manifest))
    frame_ids, frame_rejects = normalized_id_set(sealed(frame))
    expected = cfg.EXPECTED_SEALED_MUNICIPALITIES

    evidence = []
    if manifest_rejects or frame_rejects:
        evidence.append(f"rows with no usable id: manifest {manifest_rejects}, frame {frame_rejects}")

    if manifest_ids != frame_ids:
        only_manifest = sorted(manifest_ids - frame_ids)[:5]
        only_frame = sorted(frame_ids - manifest_ids)[:5]
        report.add("sealed_ids_agree", CRIT_IDS, FAIL,
                   f"manifest and frame disagree on which municipalities are sealed "
                   f"({len(manifest_ids)} vs {len(frame_ids)})",
                   evidence + [f"only in the manifest: {only_manifest}",
                               f"only in the frame: {only_frame}"])
    else:
        report.add("sealed_ids_agree", CRIT_IDS, PASS,
                   f"manifest ids == frame ids ({len(manifest_ids)} municipalities)", evidence)

    counted = sorted({len(manifest_ids), len(frame_ids)})
    if counted == [expected]:
        report.add("sealed_ids_count", CRIT_IDS, PASS,
                   f"manifest ids == frame ids == {expected}")
    else:
        report.add("sealed_ids_count", CRIT_IDS, FAIL,
                   f"expected {expected} sealed municipalities, counted {counted}")

    # The same two sources read the way notebook 7 reads them: the manifest with
    # dtype=str, the modeling frame with inferred dtypes. Unioning those without
    # normalizing is exactly what recorded 186, so the harness measures the gap
    # instead of asserting the story.
    # A non-numeric code cannot be read as an int at all, in which case pandas
    # would not have inferred an int column either and the gap is not
    # measurable. That is a diagnostic, so it reports instead of raising.
    try:
        inferred = {int(v) for v in sealed(frame)}
    except (TypeError, ValueError):
        report.add("sealed_ids_dtype_gap", CRIT_IDS, SKIP,
                   f"{cfg.MODELING_TABLE} holds non-numeric municipality codes, so the "
                   "inferred-dtype comparison does not apply")
        return
    inflated = len({str(v) for v in sealed(manifest)} | inferred)
    if inflated == len(manifest_ids):
        report.add("sealed_ids_dtype_gap", CRIT_IDS, PASS,
                   "the two sources compare equal even without normalization")
    else:
        report.add("sealed_ids_dtype_gap", CRIT_IDS, PASS,
                   f"normalization is load-bearing: an unnormalized union of the same two "
                   f"sources yields {inflated}, not {len(manifest_ids)}",
                   [f"str ids from {cfg.SPLIT_MANIFEST} and int ids from {cfg.MODELING_TABLE} "
                    f"share no element; see {cfg.FINDING_DOC}"])


def check_development_ids(report, repo: Path) -> None:
    """The complement of the sealed set, so a split that loses rows is visible."""
    path = repo / cfg.DATA_DIR / cfg.SPLIT_MANIFEST
    if not path.exists():
        report.add("development_ids_count", CRIT_IDS, SKIP, f"{cfg.SPLIT_MANIFEST} is absent")
        return
    rows = read_rows(path)
    if require_columns(rows, (cfg.GROUP_COLUMN, cfg.SPLIT_COLUMN), cfg.SPLIT_MANIFEST):
        report.add("development_ids_count", CRIT_IDS, FAIL, "expected columns are missing")
        return
    dev, _ = normalized_id_set(
        r[cfg.GROUP_COLUMN] for r in rows if r[cfg.SPLIT_COLUMN] == cfg.DEVELOPMENT_LABEL
    )
    sealed, _ = normalized_id_set(
        r[cfg.GROUP_COLUMN] for r in rows if r[cfg.SPLIT_COLUMN] == cfg.SEALED_LABEL
    )
    overlap = dev & sealed
    if overlap:
        report.add("development_ids_count", CRIT_IDS, FAIL,
                   f"{len(overlap)} municipality/ies are labelled both development and sealed",
                   sorted(overlap)[:5])
    elif len(dev) != cfg.EXPECTED_DEVELOPMENT_MUNICIPALITIES:
        report.add("development_ids_count", CRIT_IDS, FAIL,
                   f"expected {cfg.EXPECTED_DEVELOPMENT_MUNICIPALITIES} development "
                   f"municipalities, counted {len(dev)}")
    else:
        report.add("development_ids_count", CRIT_IDS, PASS,
                   f"{len(dev)} development municipalities, disjoint from the {len(sealed)} sealed")


# --------------------------------------------------------------------------
# check: the frozen ART-7 count, read but never written
# --------------------------------------------------------------------------

CRIT_FROZEN = "Frozen ART-7 evidence (read-only)"


def check_frozen_holdout_count(report, repo: Path) -> None:
    path = repo / cfg.FROZEN_CONFIG
    if not path.exists():
        report.add("frozen_holdout_count", CRIT_FROZEN, SKIP, f"{cfg.FROZEN_CONFIG} is absent")
        return
    try:
        frozen = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add("frozen_holdout_count", CRIT_FROZEN, FAIL, f"invalid JSON: {exc}")
        return

    recorded = frozen.get(cfg.FROZEN_COUNT_FIELD)
    expected = cfg.EXPECTED_SEALED_MUNICIPALITIES
    if recorded == expected:
        report.add("frozen_holdout_count", CRIT_FROZEN, PASS,
                   f"{cfg.FROZEN_COUNT_FIELD} == {expected}")
        return

    evidence = [
        f"the sealed holdout holds {expected} municipalities "
        f"({cfg.SPLIT_MANIFEST} and {Path(cfg.RELEASE_MANIFEST).name} both say so)",
        f"root cause and reproduction: {cfg.FINDING_DOC}",
        "ART-7 is frozen: this is reported, not patched. Re-freezing the package is "
        "a separate, out-of-scope change.",
    ]
    if recorded == 2 * expected:
        evidence.insert(1, f"{recorded} is exactly 2 x {expected}: the two sealed sets "
                           "were unioned without being normalized to a common type first")
    report.add("frozen_holdout_count", CRIT_FROZEN, FAIL,
               f"{cfg.FROZEN_COUNT_FIELD} records {recorded}, not {expected}", evidence)


def check_release_manifest_agreement(report, repo: Path) -> None:
    """The release manifest is the second frozen record of the same count."""
    path = repo / cfg.RELEASE_MANIFEST
    if not path.exists():
        report.add("release_manifest_holdout_count", CRIT_FROZEN, SKIP,
                   f"{Path(cfg.RELEASE_MANIFEST).name} is absent")
        return
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add("release_manifest_holdout_count", CRIT_FROZEN, FAIL, f"invalid JSON: {exc}")
        return
    dataset = manifest.get("dataset", {})
    recorded = dataset.get("sealed_holdout_municipalities")
    expected = cfg.EXPECTED_SEALED_MUNICIPALITIES
    if recorded == expected:
        report.add("release_manifest_holdout_count", CRIT_FROZEN, PASS,
                   f"sealed_holdout_municipalities == {expected}, "
                   f"which is the count {Path(cfg.FROZEN_CONFIG).name} should carry")
    else:
        report.add("release_manifest_holdout_count", CRIT_FROZEN, FAIL,
                   f"sealed_holdout_municipalities records {recorded}, not {expected}")


# --------------------------------------------------------------------------
# check: the target formula
# --------------------------------------------------------------------------

CRIT_TARGET = "Target definition (the modelled quantity is the documented one)"


def target_formula_failures(rows, tolerance: float = cfg.TARGET_RELATIVE_TOLERANCE) -> list:
    """Rows where the stored target is not claim_count / exposure * scale.

    Zero exposure is defined to be a zero rate rather than undefined, which is
    what the pipeline writes and what the documentation states.
    """
    failures = []
    for index, row in enumerate(rows, start=2):  # +2: the header is line 1
        try:
            exposure = float(row[cfg.EXPOSURE_COLUMN])
            count = float(row[cfg.COUNT_COLUMN])
            stored = float(row[cfg.TARGET_COLUMN])
            stored_link = float(row[cfg.RATE_PER_LINK_COLUMN])
        except (TypeError, ValueError) as exc:
            failures.append(f"line {index}: non-numeric value ({exc})")
            continue
        quotient = count / exposure if exposure else 0.0
        for label, stored_value, expected in (
            (cfg.TARGET_COLUMN, stored, quotient * cfg.TARGET_SCALE),
            (cfg.RATE_PER_LINK_COLUMN, stored_link, quotient),
        ):
            if abs(stored_value - expected) > tolerance * max(1.0, abs(expected)):
                failures.append(
                    f"line {index}: {label}={stored_value!r}, but "
                    f"{cfg.COUNT_COLUMN}={count:g} / {cfg.EXPOSURE_COLUMN}={exposure:g} "
                    f"gives {expected!r}"
                )
    return failures


def check_target_formula(report, repo: Path) -> None:
    path = repo / cfg.DATA_DIR / cfg.MODELING_TABLE
    if not path.exists():
        report.add("target_formula", CRIT_TARGET, SKIP, f"{cfg.MODELING_TABLE} is absent")
        return
    rows = read_rows(path)
    columns = (cfg.EXPOSURE_COLUMN, cfg.COUNT_COLUMN, cfg.TARGET_COLUMN, cfg.RATE_PER_LINK_COLUMN)
    missing = require_columns(rows, columns, cfg.MODELING_TABLE)
    if missing:
        report.add("target_formula", CRIT_TARGET, FAIL, "expected columns are missing", missing)
        return
    failures = target_formula_failures(rows)
    if failures:
        report.add("target_formula", CRIT_TARGET, FAIL,
                   f"{len(failures)} of {len(rows)} rows do not satisfy the target formula",
                   failures)
    else:
        report.add("target_formula", CRIT_TARGET, PASS,
                   f"all {len(rows):,} rows satisfy {cfg.TARGET_COLUMN} = "
                   f"{cfg.COUNT_COLUMN} / {cfg.EXPOSURE_COLUMN} x {cfg.TARGET_SCALE:g} "
                   f"and {cfg.RATE_PER_LINK_COLUMN} = the same quotient unscaled")


# --------------------------------------------------------------------------
# check: the July census against ANS's Caderno de Informacao
# --------------------------------------------------------------------------

CRIT_CADERNO = "External cross-validation (ANS Caderno, tables 4 and 14)"


def july_census_by_state(path: Path) -> dict:
    """The project's own July medical-plan census, summed per federative unit.

    The interim census this reads is already medical-only: the pipeline drops
    dental-only coverage upstream, which is the same scope as the Caderno's
    "Assistencia medica com ou sem odontologia".
    """
    totals = {}
    for row in read_rows(path):
        uf = str(row[cfg.CENSUS_STATE_COLUMN]).strip().upper()
        totals[uf] = totals.get(uf, 0.0) + float(row[cfg.EXPOSURE_COLUMN] or 0)
    return totals


def _sheet_says(cells, marker: str) -> bool:
    """Whether a sheet's first rows carry an expected heading."""
    text = fold(" ".join(str(v) for (row, _), v in cells.items() if row < 10))
    return fold(marker) in text


def _labelled_rows(cells, label_column: int, names) -> dict:
    """{UF: row index} for rows whose label cell names a watched state."""
    found = {}
    for (row, column), value in cells.items():
        if column != label_column:
            continue
        uf = names.get(fold(value))
        if uf is not None:
            found.setdefault(uf, row)
    return found


def medical_beneficiaries_band(total, medical_rate, dental_rate,
                               decimals: int = cfg.CADERNO_RATE_DECIMALS):
    """The medical share of `total` implied by two published coverage rates.

    Both rates are percentages of the same state population, so the population
    cancels and the medical share is `m / (m + d)`. No external population
    figure is needed, and none is assumed.

    The rates are published rounded, so this returns the `(low, high)` band the
    rounding allows rather than a false point estimate. The share rises with
    `m` and falls with `d`, so the extremes are reached at opposite corners of
    the rounding interval.
    """
    if total is None or medical_rate is None or dental_rate is None:
        return None
    total, medical_rate, dental_rate = float(total), float(medical_rate), float(dental_rate)
    if total <= 0 or medical_rate <= 0 or dental_rate < 0:
        return None
    half = 0.5 * 10 ** -decimals
    low_m, high_m = max(medical_rate - half, 0.0), medical_rate + half
    low_d, high_d = max(dental_rate - half, 0.0), dental_rate + half
    low = total * low_m / (low_m + high_d) if low_m + high_d else 0.0
    high = total * high_m / (high_m + low_d) if high_m + low_d else 0.0
    return (min(low, high), max(low, high))


def gap_to_band_pct(value: float, band) -> float:
    """Signed distance from `value` to the nearest edge of `band`, in percent.

    Zero when the value falls inside the band, which is agreement: the band is
    the whole range the published rounding permits.
    """
    low, high = band
    if low <= value <= high:
        return 0.0
    edge = low if value < low else high
    return (value - edge) / edge * 100.0 if edge else float("inf")


def read_caderno_edition(path: Path, states=None) -> tuple[dict, list]:
    """Derive {UF: (low, high)} medical beneficiaries from one Caderno edition.

    Returns the bands and a list of complaints. A complaint means the workbook
    did not look the way this check expects, which is reported rather than
    worked around: a renumbered or restructured edition must not be read as if
    nothing had changed.
    """
    names = states if states is not None else cfg.CADERNO_STATE_NAMES
    try:
        sheets = xls_reader.read_workbook(path)
    except xls_reader.XlsError as exc:
        return {}, [f"{path.name}: {exc}"]
    except Exception as exc:  # a malformed workbook must not crash the harness
        return {}, [f"{path.name}: could not be read ({type(exc).__name__}: {exc})"]

    complaints = []
    rates = sheets.get(cfg.CADERNO_RATE_SHEET)
    totals = sheets.get(cfg.CADERNO_TOTAL_SHEET)
    if rates is None:
        complaints.append(f"{path.name}: no sheet named {cfg.CADERNO_RATE_SHEET!r}")
    if totals is None:
        complaints.append(f"{path.name}: no sheet named {cfg.CADERNO_TOTAL_SHEET!r}")
    if complaints:
        return {}, complaints

    for cells, marker, sheet in (
        (rates, cfg.CADERNO_RATE_SHEET_MARKER, cfg.CADERNO_RATE_SHEET),
        (rates, cfg.CADERNO_RATE_MEDICAL_MARKER, cfg.CADERNO_RATE_SHEET),
        (rates, cfg.CADERNO_RATE_DENTAL_MARKER, cfg.CADERNO_RATE_SHEET),
        (totals, cfg.CADERNO_TOTAL_SHEET_MARKER, cfg.CADERNO_TOTAL_SHEET),
        (totals, cfg.CADERNO_TOTAL_COLUMN_MARKER, cfg.CADERNO_TOTAL_SHEET),
    ):
        if not _sheet_says(cells, marker):
            complaints.append(f"{path.name}: sheet {sheet!r} does not mention {marker!r}, "
                              "so this edition may be laid out differently")
    if complaints:
        return {}, complaints

    rate_rows = _labelled_rows(rates, cfg.CADERNO_RATE_LABEL_COLUMN, names)
    total_rows = _labelled_rows(totals, cfg.CADERNO_TOTAL_LABEL_COLUMN, names)

    bands = {}
    for uf in names.values():
        rate_row, total_row = rate_rows.get(uf), total_rows.get(uf)
        if rate_row is None or total_row is None:
            continue
        band = medical_beneficiaries_band(
            parse_number(totals.get((total_row, cfg.CADERNO_TOTAL_COLUMN))),
            parse_number(rates.get((rate_row, cfg.CADERNO_RATE_MEDICAL_COLUMN))),
            parse_number(rates.get((rate_row, cfg.CADERNO_RATE_DENTAL_COLUMN))),
        )
        if band is not None:
            bands[uf] = band
    return bands, complaints


def compare_against_references(census: dict, references: dict,
                               tolerance_pct: float = cfg.CADERNO_TOLERANCE_PCT,
                               states=None) -> tuple[list, list, list]:
    """Compare a July census against two reference editions, per state.

    `references` maps an edition's competency to {UF: (low, high)}. A state is
    flagged only when July misses *both* editions by more than
    `tolerance_pct`, which is what the acceptance criterion asks for: July sits
    between June and September, so tracking either end is agreement.

    Returns `(flagged, missing_from_census, not_fully_referenced)`. The last two
    are why a state could not be judged, and a caller must not report success
    while either is non-empty: a gate that silently skips its own subjects is
    not a gate.
    """
    watched = list(states if states is not None else cfg.NORTH_STATES)
    flagged, missing, unreferenced = [], [], []
    for uf in watched:
        july = census.get(uf)
        if july is None:
            missing.append(f"{uf}: absent from the July census")
            continue
        gaps, absent = {}, []
        for competency, table in sorted(references.items()):
            band = table.get(uf)
            if band is None:
                absent.append(competency)
            else:
                gaps[competency] = gap_to_band_pct(july, band)
        if absent or len(gaps) < 2:
            unreferenced.append(
                f"{uf}: not covered by {', '.join(absent) or 'both editions'}, "
                f"so the gap against both reference points cannot be taken")
            continue
        if min(abs(gap) for gap in gaps.values()) > tolerance_pct:
            detail = ", ".join(
                f"{competency} {references[competency][uf][0]:,.0f}-"
                f"{references[competency][uf][1]:,.0f} ({gap:+.1f}%)"
                for competency, gap in sorted(gaps.items()))
            flagged.append(f"{uf}: July {july:,.0f} vs {detail}")
    return flagged, missing, unreferenced


def check_caderno_consistency(report, repo: Path, caderno_dir: Path) -> None:
    census_path = repo / cfg.DATA_DIR / cfg.CENSUS_TABLE
    if not census_path.exists():
        report.add("caderno_state_totals", CRIT_CADERNO, SKIP, f"{cfg.CENSUS_TABLE} is absent")
        return
    rows = read_rows(census_path)
    missing_columns = require_columns(
        rows, (cfg.CENSUS_STATE_COLUMN, cfg.EXPOSURE_COLUMN), cfg.CENSUS_TABLE)
    if missing_columns:
        report.add("caderno_state_totals", CRIT_CADERNO, FAIL,
                   "expected census columns are missing", missing_columns)
        return
    census = july_census_by_state(census_path)

    references, notes = {}, []
    for filename, competency in sorted(cfg.CADERNO_EDITIONS.items()):
        path = caderno_dir / filename
        if not path.exists():
            notes.append(f"{filename} (reporting {competency}) is not in {caderno_dir}")
            continue
        bands, complaints = read_caderno_edition(path)
        notes.extend(complaints)
        if bands:
            references[competency] = bands
            notes.append(f"{filename}: {len(bands)} North states for {competency}, derived from "
                         f"{cfg.CADERNO_RATE_SHEET} rates and {cfg.CADERNO_TOTAL_SHEET} totals")

    if not references:
        report.add("caderno_state_totals", CRIT_CADERNO, SKIP,
                   "no ANS Caderno edition is available to compare against",
                   notes + ["fetch them with: pixi run download-ans-caderno"])
        return

    flagged, absent_from_census, unreferenced = compare_against_references(census, references)

    if flagged:
        report.add("caderno_state_totals", CRIT_CADERNO, FAIL,
                   f"{len(flagged)} North-region state(s) sit more than "
                   f"{cfg.CADERNO_TOLERANCE_PCT:g}% from both ANS reference points",
                   flagged + absent_from_census + unreferenced + notes)
        return
    if absent_from_census:
        report.add("caderno_state_totals", CRIT_CADERNO, FAIL,
                   f"{len(absent_from_census)} North-region state(s) are missing from the "
                   f"July census, so the census cannot be cross-validated",
                   absent_from_census + unreferenced + notes)
        return
    if unreferenced:
        report.add("caderno_state_totals", CRIT_CADERNO, SKIP,
                   f"partial coverage: {len(unreferenced)} of {len(cfg.NORTH_STATES)} "
                   f"North-region state(s) could not be compared against both editions",
                   unreferenced + notes)
        return
    report.add("caderno_state_totals", CRIT_CADERNO, PASS,
               f"all {len(cfg.NORTH_STATES)} North-region states are within "
               f"{cfg.CADERNO_TOLERANCE_PCT:g}% of both ANS reference points "
               f"({', '.join(sorted(references))})",
               notes)


# --------------------------------------------------------------------------
# notebook 8: the committed file and, with --execute, a fresh run of it
# --------------------------------------------------------------------------

NOTEBOOK_CRITERION = "Notebook 8 (final model)"
FRESH_CRITERION = "Notebook 8, fresh run (--execute)"


def add_findings(report, criterion: str, findings, prefix: str = "") -> None:
    for name, status, detail, items in findings:
        report.add(prefix + name, criterion, status, detail, items)


def check_notebook8(report, repo: Path, execute: bool) -> None:
    """Check the committed notebook, then re-run it and check the fresh copy.

    The committed file is checked as it stands: a release candidate carries a full run, the published
    copy has its outputs cleared, and the check says which one it is looking at. The fresh run is the
    one that must always be clean, because it is what a reader gets by following the notebook.
    """
    path = repo / nb8.NOTEBOOK
    if not path.exists():
        report.add("notebook_present", NOTEBOOK_CRITERION, SKIP, f"{nb8.NOTEBOOK} not found")
        return
    add_findings(report, NOTEBOOK_CRITERION, nb8.check_notebook(nb8.load_notebook(path), require_executed=False))
    if not execute:
        report.add("fresh_run", FRESH_CRITERION, SKIP, "pass --execute to re-run the notebook")
        return
    code, fresh, message = nb8.execute_notebook(path, repo)
    if fresh is None:
        report.add("fresh_run", FRESH_CRITERION, FAIL, f"no executed notebook produced: {message}")
        return
    if code != 0:
        report.add("fresh_run_process", FRESH_CRITERION, FAIL, message)
    add_findings(report, FRESH_CRITERION, nb8.check_notebook(fresh, require_executed=True))


# --------------------------------------------------------------------------
# check: the final-report figure lock (#182)
# --------------------------------------------------------------------------

CRIT_FIGURES = "Final-report figures (frozen, hash-locked, source-traceable)"


def figure_check_name(figure_relative: str) -> str:
    """The report line for one manifest record: the figure's own file name.

    Naming the record after its figure is what makes a failure point at the file
    that drifted instead of at one opaque aggregate line.
    """
    return Path(figure_relative).name or "(record names no figure)"


def check_report_figures(report, repo: Path) -> None:
    """Verify the committed final-report figure manifest against the files on disk.

    The same shape as `artifact7_qa.check_visual_package`: every figure is hashed
    as raw bytes and every source through the shared `content_sha256` (LF-normalized
    for text), so a CRLF checkout and a Linux, macOS or Colab one agree. Each record
    reports on its own line, so drift names the figure it belongs to.

    The documentation-citation sub-check is soft on purpose: the figures exist before
    the final report cites them, and editing the report is out of scope here, so a
    figure that is not named yet SKIPs rather than failing the harness.
    """
    manifest_path = repo / cfg.REPORT_FIGURES_MANIFEST
    if not manifest_path.exists():
        report.add(
            "report_figures_manifest",
            CRIT_FIGURES,
            SKIP,
            f"{cfg.REPORT_FIGURES_MANIFEST} is absent",
        )
        return
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add(
            "report_figures_manifest", CRIT_FIGURES, FAIL, f"invalid JSON: {exc}"
        )
        return

    records = payload.get("records") or []
    if not records:
        report.add(
            "report_figures_manifest",
            CRIT_FIGURES,
            FAIL,
            "the manifest lists no figure records",
        )
    else:
        report.add(
            "report_figures_manifest",
            CRIT_FIGURES,
            PASS,
            f"{len(records)} figure records in {Path(cfg.REPORT_FIGURES_MANIFEST).name}",
        )

    contract = payload.get("hash_contract")
    if contract == cfg.REPORT_FIGURES_HASH_CONTRACT:
        report.add(
            "report_figures_hash_contract",
            CRIT_FIGURES,
            PASS,
            "the manifest carries the Artifact 7 hash contract",
        )
    else:
        report.add(
            "report_figures_hash_contract",
            CRIT_FIGURES,
            FAIL,
            f"hash contract is {contract!r}, not the Artifact 7 contract "
            f"{cfg.REPORT_FIGURES_HASH_CONTRACT!r}",
        )

    csv_paths = sorted(
        str(source.get("path", ""))
        for record in records
        for source in record.get("sources", [])
        if str(source.get("path", "")).lower().endswith(".csv")
    )
    if csv_paths:
        report.add(
            "report_figures_no_csv",
            CRIT_FIGURES,
            FAIL,
            "a CSV source is listed; the lock hashes result files, not raw data",
            csv_paths,
        )
    else:
        report.add(
            "report_figures_no_csv", CRIT_FIGURES, PASS, "no CSV source is listed"
        )

    for record in records:
        figure_relative = record.get("figure", "")
        name = figure_check_name(figure_relative)
        if not figure_relative:
            report.add(name, CRIT_FIGURES, FAIL, "the record names no figure")
            continue
        problems = []
        figure = repo / figure_relative
        if not figure.is_file():
            problems.append(f"missing figure: {figure_relative}")
        elif content_sha256(figure) != record.get("sha256"):
            problems.append(f"figure hash drift: {figure_relative}")
        sources = record.get("sources") or []
        for source in sources:
            source_relative = str(source.get("path", ""))
            source_path = repo / source_relative
            if not source_relative or not source_path.is_file():
                problems.append(f"missing source: {source_relative or '(unnamed)'}")
            elif content_sha256(source_path) != source.get("sha256"):
                problems.append(f"source hash drift: {source_relative}")
        if problems:
            detail = (
                problems[0]
                if len(problems) == 1
                else f"{len(problems)} mismatches, first: {problems[0]}"
            )
            report.add(name, CRIT_FIGURES, FAIL, detail, problems)
        else:
            report.add(
                name,
                CRIT_FIGURES,
                PASS,
                f"figure and {len(sources)} source(s) match the manifest",
            )

    doc_path = repo / cfg.FINAL_DOC
    if not doc_path.is_file():
        report.add(
            "report_figures_documented",
            CRIT_FIGURES,
            SKIP,
            f"{cfg.FINAL_DOC} is not present on this machine",
        )
        return
    doc_text = doc_path.read_text(encoding="utf-8")
    unnamed = [
        figure_check_name(r.get("figure", ""))
        for r in records
        if figure_check_name(r.get("figure", "")) not in doc_text
    ]
    if not unnamed:
        report.add(
            "report_figures_documented",
            CRIT_FIGURES,
            PASS,
            f"all {len(records)} figures are named in {cfg.FINAL_DOC}",
        )
    else:
        report.add(
            "report_figures_documented",
            CRIT_FIGURES,
            SKIP,
            f"{len(unnamed)} of {len(records)} figures are not yet named in "
            f"{cfg.FINAL_DOC}; citing them is out of scope for this issue",
            unnamed,
        )


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------

def selftest() -> int:
    """Run every check's logic against deliberately broken samples.

    Proves the harness fails when it should and stays quiet when it should, so
    a clean report means the artifact is clean rather than the harness being
    blind. Stdlib only and data-free, so CI can run it on a bare image.
    """
    import tempfile

    failures = []

    def expect(label: str, ok: bool) -> None:
        print(f"  {'OK  ' if ok else 'MISS'} {label}")
        if not ok:
            failures.append(label)

    print("selftest: identifier normalization")
    # The defect itself: the int and the str must collapse to one id.
    expect("an int and a str municipality id normalize to the same value",
           normalize_municipality_id(110004) == normalize_municipality_id("110004"))
    expect("a union of the two forms has one element, not two",
           len({normalize_municipality_id(110004), normalize_municipality_id("110004")}) == 1)
    expect("an unnormalized union of the two forms really does double",
           len({110004, "110004"}) == 2)
    expect("a float round-trip normalizes to the same value",
           normalize_municipality_id(110004.0) == normalize_municipality_id("110004.0")
           == normalize_municipality_id("110004"))
    expect("surrounding whitespace and quotes are stripped",
           normalize_municipality_id('  "110004" ') == normalize_municipality_id(110004))
    expect("a zero-padded export lands on the canonical width",
           normalize_municipality_id("0110004") == normalize_municipality_id(110004) == "110004")
    expect("padding is absorbed at a wider canonical width too",
           normalize_municipality_id("0110004", width=7) == normalize_municipality_id(110004, width=7))
    expect("a short code is padded to the canonical width",
           normalize_municipality_id(4321) == "004321")
    expect("a code wider than the canonical width is not truncated",
           normalize_municipality_id("1100045") == "1100045")
    expect("an IBGE code with its check digit is not conflated with the ANS code",
           normalize_municipality_id("1100045") != normalize_municipality_id("110004"))
    expect("distinct municipalities stay distinct",
           normalize_municipality_id(110004) != normalize_municipality_id(110029))
    for empty in (None, "", "  ", "nan", "NaN", "<NA>", "N/A", float("nan"), True):
        expect(f"{empty!r} carries no identifier", normalize_municipality_id(empty) is None)
    expect("a non-numeric code is returned stripped, not invented",
           normalize_municipality_id(" 11000A ") == "11000a" or
           normalize_municipality_id(" 11000A ") == "11000A")
    ids, rejects = normalized_id_set([110004, "110004", " 110029 ", "", None])
    expect("normalized_id_set collapses duplicates and counts rejects",
           ids == {"110004", "110029"} and rejects == 2)

    print("selftest: sealed-holdout id checks on a seeded split")
    sealed_codes = [110000 + i for i in range(cfg.EXPECTED_SEALED_MUNICIPALITIES)]
    dev_codes = [120000 + i for i in range(cfg.EXPECTED_DEVELOPMENT_MUNICIPALITIES)]

    def write_split(directory: Path, sealed, development, sealed_as_str_in_frame=True):
        manifest = directory / cfg.SPLIT_MANIFEST
        frame = directory / cfg.MODELING_TABLE
        with manifest.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow([cfg.GROUP_COLUMN, cfg.SPLIT_COLUMN])
            for code in sealed:
                writer.writerow([code, cfg.SEALED_LABEL])
            for code in development:
                writer.writerow([code, cfg.DEVELOPMENT_LABEL])
        with frame.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow([cfg.GROUP_COLUMN, cfg.SPLIT_COLUMN, cfg.EXPOSURE_COLUMN,
                             cfg.COUNT_COLUMN, cfg.RATE_PER_LINK_COLUMN, cfg.TARGET_COLUMN])
            for code in sealed:
                writer.writerow([code, cfg.SEALED_LABEL, 100, 2, 0.02, 20.0])
            for code in development:
                writer.writerow([code, cfg.DEVELOPMENT_LABEL, 100, 2, 0.02, 20.0])
        return manifest, frame

    def statuses(report):
        return {r.name: r.status for r in report.results}

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / cfg.DATA_DIR).mkdir(parents=True)
        write_split(repo / cfg.DATA_DIR, sealed_codes, dev_codes)
        report = Report()
        check_sealed_holdout_ids(report, repo)
        check_development_ids(report, repo)
        check_target_formula(report, repo)
        got = statuses(report)
        expect("a correct split passes sealed_ids_agree", got["sealed_ids_agree"] == PASS)
        expect("a correct split passes sealed_ids_count", got["sealed_ids_count"] == PASS)
        expect("a correct split passes development_ids_count",
               got["development_ids_count"] == PASS)
        expect("a correct frame passes target_formula", got["target_formula"] == PASS)

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / cfg.DATA_DIR).mkdir(parents=True)
        # 92 sealed instead of 93: the count check must catch an off-by-one.
        write_split(repo / cfg.DATA_DIR, sealed_codes[:-1], dev_codes)
        report = Report()
        check_sealed_holdout_ids(report, repo)
        expect("a short sealed set fails sealed_ids_count",
               statuses(report)["sealed_ids_count"] == FAIL)

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        data = repo / cfg.DATA_DIR
        data.mkdir(parents=True)
        # The manifest and the frame seal different municipalities.
        write_split(data, sealed_codes, dev_codes)
        rows = (data / cfg.SPLIT_MANIFEST).read_text(encoding="utf-8").replace(
            f"{sealed_codes[0]},{cfg.SEALED_LABEL}", f"999999,{cfg.SEALED_LABEL}", 1)
        (data / cfg.SPLIT_MANIFEST).write_text(rows, encoding="utf-8")
        report = Report()
        check_sealed_holdout_ids(report, repo)
        expect("disagreeing sealed sets fail sealed_ids_agree",
               statuses(report)["sealed_ids_agree"] == FAIL)

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        data = repo / cfg.DATA_DIR
        data.mkdir(parents=True)
        # Zero-padded manifest against unpadded frame: normalization must absorb it.
        write_split(data, sealed_codes, dev_codes)
        padded = [f"{cfg.GROUP_COLUMN},{cfg.SPLIT_COLUMN}"]
        padded += [f"0{c},{cfg.SEALED_LABEL}" for c in sealed_codes]
        padded += [f"0{c},{cfg.DEVELOPMENT_LABEL}" for c in dev_codes]
        (data / cfg.SPLIT_MANIFEST).write_text("\n".join(padded) + "\n", encoding="utf-8")
        report = Report()
        check_sealed_holdout_ids(report, repo)
        got = statuses(report)
        expect("a zero-padded manifest still agrees with the frame",
               got["sealed_ids_agree"] == PASS and got["sealed_ids_count"] == PASS)
        gap = next(r for r in report.results if r.name == "sealed_ids_dtype_gap")
        expect("the dtype-gap line reports that normalization was load-bearing",
               "load-bearing" in gap.detail)

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / cfg.DATA_DIR).mkdir(parents=True)
        # A municipality labelled both development and sealed is a leak.
        write_split(repo / cfg.DATA_DIR, sealed_codes, dev_codes + [sealed_codes[0]])
        report = Report()
        check_development_ids(report, repo)
        expect("a municipality in both splits fails development_ids_count",
               statuses(report)["development_ids_count"] == FAIL)

    print("selftest: target formula")
    good = [{cfg.EXPOSURE_COLUMN: "250", cfg.COUNT_COLUMN: "5",
             cfg.RATE_PER_LINK_COLUMN: "0.02", cfg.TARGET_COLUMN: "20.0"},
            {cfg.EXPOSURE_COLUMN: "0", cfg.COUNT_COLUMN: "0",
             cfg.RATE_PER_LINK_COLUMN: "0.0", cfg.TARGET_COLUMN: "0.0"}]
    expect("a correct row and a zero-exposure row are not flagged",
           target_formula_failures(good) == [])
    wrong_scale = [{cfg.EXPOSURE_COLUMN: "250", cfg.COUNT_COLUMN: "5",
                    cfg.RATE_PER_LINK_COLUMN: "0.02", cfg.TARGET_COLUMN: "0.02"}]
    expect("a target left unscaled is flagged", len(target_formula_failures(wrong_scale)) == 1)
    inverted = [{cfg.EXPOSURE_COLUMN: "250", cfg.COUNT_COLUMN: "5",
                 cfg.RATE_PER_LINK_COLUMN: "50.0", cfg.TARGET_COLUMN: "20.0"}]
    expect("an inverted rate_per_link is flagged", len(target_formula_failures(inverted)) == 1)
    nonnumeric = [{cfg.EXPOSURE_COLUMN: "250", cfg.COUNT_COLUMN: "five",
                   cfg.RATE_PER_LINK_COLUMN: "0.02", cfg.TARGET_COLUMN: "20.0"}]
    expect("a non-numeric cell is reported, not raised",
           len(target_formula_failures(nonnumeric)) == 1)

    print("selftest: Caderno number and label parsing")
    expect("Brazilian thousands separators parse", parse_number("2.014.130") == 2014130.0)
    expect("a Brazilian decimal comma parses", parse_number("1.234,5") == 1234.5)
    expect("grouped commas parse", parse_number("2,014,130") == 2014130.0)
    expect("a plain integer parses", parse_number("888992") == 888992.0)
    expect("a float cell parses", parse_number(5.2) == 5.2)
    expect("a non-numeric cell is not a number", parse_number("Pará") is None)
    expect("an empty cell is not a number", parse_number("") is None)
    expect("a dash placeholder is not a number", parse_number("-") is None)
    expect("accents and case fold together", fold("RONDÔNIA") == fold(" rondonia "))

    print("selftest: the binary .xls reader")
    for label in xls_reader.selftest():
        expect(f"xls_reader: {label}", False)
    if not xls_reader.selftest():
        expect("the .xls reader round-trips a workbook it builds itself", True)

    print("selftest: deriving medical beneficiaries from rates and a total")
    # Acre, June 2025, as the real editions report it: table 4 gives 5.2% medical
    # and 2.2% dental-only, table 14 gives 65,654 beneficiaries in total.
    band = medical_beneficiaries_band(65654, 5.2, 2.2)
    expect("the derived band brackets the point estimate",
           band[0] < 65654 * 5.2 / 7.4 < band[1])
    expect("the band is tight enough to be useful",
           (band[1] - band[0]) / (65654 * 5.2 / 7.4) < 0.05)
    expect("a state with no dental coverage is all medical",
           abs(medical_beneficiaries_band(1000, 10.0, 0.0)[1] - 1000.0) < 1e-6)
    expect("a missing total yields no band", medical_beneficiaries_band(None, 5.2, 2.2) is None)
    expect("a missing rate yields no band", medical_beneficiaries_band(65654, None, 2.2) is None)
    expect("a zero medical rate yields no band",
           medical_beneficiaries_band(65654, 0.0, 2.2) is None)
    expect("a value inside the band has no gap", gap_to_band_pct(46000, (45000, 47000)) == 0.0)
    expect("a value below the band has a negative gap",
           gap_to_band_pct(45000, (45900, 46200)) < 0)
    expect("a value above the band has a positive gap",
           gap_to_band_pct(47000, (45900, 46200)) > 0)
    expect("the gap is measured to the nearest edge, not the midpoint",
           abs(gap_to_band_pct(46200 * 1.10, (45900, 46200)) - 10.0) < 1e-9)

    print("selftest: Caderno consistency comparison")
    june = {"AC": (45900, 46200), "AM": (688000, 692000), "PA": (900000, 910000)}
    september = {"AC": (46400, 46700), "AM": (700000, 704000), "PA": (896000, 903000)}
    references = {"2025-06": june, "2025-09": september}
    watched = ["AC", "AM", "PA"]
    census = {"AC": 45977.0, "AM": 688933.0, "PA": 888992.0}

    flagged, absent, unreferenced = compare_against_references(
        census, references, states=watched)
    expect("a census close to the editions is not flagged", flagged == [])
    expect("nothing is absent when the census covers every state", absent == [])
    expect("nothing is unreferenced when both editions cover every state", unreferenced == [])

    drifted = dict(census, PA=1_400_000.0)
    flagged, _, _ = compare_against_references(drifted, references, states=watched)
    expect("a state far from both editions is flagged",
           len(flagged) == 1 and flagged[0].startswith("PA:"))
    expect("the flag quotes both reference points",
           "2025-06" in flagged[0] and "2025-09" in flagged[0])

    near_one = dict(census, PA=901_000.0)
    flagged, _, _ = compare_against_references(near_one, references, states=watched)
    expect("a state inside one edition's band is not flagged", flagged == [])

    # AC 6 asks for the gap against *both* editions, so one edition is not
    # enough to flag on: that is partial coverage, not agreement and not a flag.
    flagged, _, unreferenced = compare_against_references(
        drifted, {"2025-06": june}, states=watched)
    expect("a single edition never produces a flag", flagged == [])
    expect("a single edition leaves every state unreferenced",
           len(unreferenced) == len(watched))

    flagged, _, unreferenced = compare_against_references(
        census, {"2025-06": june, "2025-09": {k: v for k, v in september.items() if k != "PA"}},
        states=watched)
    expect("a state one edition omits is unreferenced, not flagged",
           flagged == [] and len(unreferenced) == 1 and unreferenced[0].startswith("PA:"))

    flagged, absent, _ = compare_against_references(
        {k: v for k, v in census.items() if k != "AC"}, references, states=watched)
    expect("a state missing from the census is reported absent, not flagged",
           flagged == [] and len(absent) == 1 and absent[0].startswith("AC:"))

    inside = {"AC": (45000, 46000)}
    over = dict(census, AC=46000 * 1.06)
    flagged, _, _ = compare_against_references(
        over, {"2025-06": inside, "2025-09": inside}, states=["AC"])
    expect("a gap outside the tolerance is flagged", len(flagged) == 1)
    under = dict(census, AC=46000 * 1.04)
    flagged, _, _ = compare_against_references(
        under, {"2025-06": inside, "2025-09": inside}, states=["AC"])
    expect("a gap inside the tolerance is not flagged", flagged == [])

    print("selftest: the Caderno check never passes on partial coverage")

    def caderno_status(census_rows, references_for_check):
        """Drive check_caderno_consistency with references already in hand."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / cfg.DATA_DIR).mkdir(parents=True)
            path = repo / cfg.DATA_DIR / cfg.CENSUS_TABLE
            with path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow([cfg.CENSUS_STATE_COLUMN, cfg.EXPOSURE_COLUMN])
                for uf, value in census_rows.items():
                    writer.writerow([uf, int(value)])
            real = globals()["read_caderno_edition"]
            globals()["read_caderno_edition"] = lambda p, states=None: (
                references_for_check.get(p.name, {}), [])
            try:
                empty = repo / "cadernos"
                empty.mkdir()
                for filename in cfg.CADERNO_EDITIONS:
                    if filename in references_for_check:
                        (empty / filename).write_bytes(b"stub")
                report = Report()
                check_caderno_consistency(report, repo, empty)
            finally:
                globals()["read_caderno_edition"] = real
            return next(r for r in report.results if r.name == "caderno_state_totals")

    full = {uf: (1000.0, 1010.0) for uf in cfg.NORTH_STATES}
    all_states = {uf: 1005.0 for uf in cfg.NORTH_STATES}
    result = caderno_status(all_states, {"caderno_set25.xls": full, "caderno_dez25.xls": full})
    expect("full coverage inside both bands passes", result.status == PASS)

    # One state dropped from the census: the check must not claim success.
    short_census = {uf: 1005.0 for uf in cfg.NORTH_STATES if uf != "RR"}
    result = caderno_status(short_census, {"caderno_set25.xls": full, "caderno_dez25.xls": full})
    expect("a state missing from the census does not pass", result.status != PASS)
    expect("a state missing from the census fails", result.status == FAIL)

    # One state dropped from an edition: partial coverage, so SKIP, never PASS.
    partial = {uf: band for uf, band in full.items() if uf != "RR"}
    result = caderno_status(all_states, {"caderno_set25.xls": full, "caderno_dez25.xls": partial})
    expect("partial reference coverage does not pass", result.status != PASS)
    expect("partial reference coverage skips with a stated reason",
           result.status == SKIP and "partial coverage" in result.detail)

    # Only one edition on disk: no state has both reference points.
    result = caderno_status(all_states, {"caderno_set25.xls": full})
    expect("a single available edition does not pass", result.status != PASS)
    expect("a single available edition skips as partial coverage",
           result.status == SKIP and "partial coverage" in result.detail)

    # A drifted state still fails even while another state is unreferenced, so a
    # coverage gap can never mask a real disagreement.
    drifted_census = dict(all_states, PA=5000.0)
    result = caderno_status(drifted_census,
                            {"caderno_set25.xls": full, "caderno_dez25.xls": partial})
    expect("a real disagreement outranks a coverage gap", result.status == FAIL)

    print("selftest: frozen ART-7 evidence is read, never written")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        frozen = repo / cfg.FROZEN_CONFIG
        frozen.parent.mkdir(parents=True)
        payload = json.dumps({cfg.FROZEN_COUNT_FIELD: 2 * cfg.EXPECTED_SEALED_MUNICIPALITIES})
        frozen.write_text(payload, encoding="utf-8")
        before = frozen.read_bytes()
        report = Report()
        check_frozen_holdout_count(report, repo)
        result = next(r for r in report.results if r.name == "frozen_holdout_count")
        expect("a doubled frozen count fails", result.status == FAIL)
        expect("the failure names the doubling as the cause",
               any("2 x" in line for line in result.evidence))
        expect("the check does not touch the frozen file", frozen.read_bytes() == before)

        frozen.write_text(json.dumps(
            {cfg.FROZEN_COUNT_FIELD: cfg.EXPECTED_SEALED_MUNICIPALITIES}), encoding="utf-8")
        report = Report()
        check_frozen_holdout_count(report, repo)
        expect("a correct frozen count passes",
               statuses(report)["frozen_holdout_count"] == PASS)

        manifest = repo / cfg.RELEASE_MANIFEST
        for recorded, wanted, label in (
            (cfg.EXPECTED_SEALED_MUNICIPALITIES, PASS, "a correct release-manifest count passes"),
            (2 * cfg.EXPECTED_SEALED_MUNICIPALITIES, FAIL, "a doubled release-manifest count fails"),
            (None, FAIL, "a release manifest with no sealed count fails"),
        ):
            manifest.write_text(json.dumps(
                {"dataset": {"sealed_holdout_municipalities": recorded}}), encoding="utf-8")
            before = manifest.read_bytes()
            report = Report()
            check_release_manifest_agreement(report, repo)
            expect(label, statuses(report)["release_manifest_holdout_count"] == wanted)
            expect("the release-manifest check does not touch the file",
                   manifest.read_bytes() == before)

        manifest.write_text("{not json", encoding="utf-8")
        report = Report()
        check_release_manifest_agreement(report, repo)
        expect("an unparseable release manifest fails rather than raising",
               statuses(report)["release_manifest_holdout_count"] == FAIL)
        manifest.unlink()
        report = Report()
        check_release_manifest_agreement(report, repo)
        expect("an absent release manifest skips",
               statuses(report)["release_manifest_holdout_count"] == SKIP)


    print("selftest: notebook 8 checks")

    def cell(count, text="", stream="stdout", error=None, data=None, source="x = 1"):
        outputs = []
        if text:
            outputs.append({"output_type": "stream", "name": stream, "text": [text]})
        if data:
            outputs.append({"output_type": "display_data", "data": data})
        if error:
            outputs.append({"output_type": "error", "ename": error, "evalue": "", "traceback": []})
        return {"cell_type": "code", "execution_count": count, "source": [source], "outputs": outputs}

    good_integrity = ("preregistration          matches the lock: True\n"
                      "sensitivity_declaration  matches the lock: True\n"
                      "automl_search            matches the lock: True\n"
                      "decision record          names this lock: True\n")

    def run(cells, require=True):
        return {f[0]: f[1] for f in nb8.check_notebook({"cells": cells}, require_executed=require)}

    clean = [cell(1), cell(2, good_integrity)]
    expect("a clean full run passes every notebook 8 check",
           all(v == PASS for v in run(clean).values()))
    expect("a notebook with no outputs fails when a full run is required",
           run([cell(None, source="a"), cell(None, source="b")])["notebook_executed"] == FAIL)
    expect("a notebook with no outputs only skips when none is required",
           run([cell(None, source="a")], require=False)["notebook_executed"] == SKIP)
    expect("counts that do not run 1..N fail",
           run([cell(1), cell(3, good_integrity)])["notebook_executed"] == FAIL)
    expect("a code cell that never ran fails",
           run([cell(1), cell(None, good_integrity)])["notebook_executed"] == FAIL)
    expect("a stored error output fails",
           run([cell(1, error="ValueError"), cell(2, good_integrity)])["no_error_outputs"] == FAIL)
    expect("stderr in the saved run fails",
           run([cell(1, "warn", stream="stderr"), cell(2, good_integrity)])["no_stderr_outputs"] == FAIL)
    expect("a partner market-share column in an output fails",
           run([cell(1, "MARKET_SHARE_PCT 0.0"), cell(2, good_integrity)])["no_partner_fields_in_outputs"] == FAIL)
    expect("a partner column in a markdown display fails too",
           run([cell(1, data={"text/markdown": ["| CD_CNES |"]}), cell(2, good_integrity)])
           ["no_partner_fields_in_outputs"] == FAIL)
    expect("an image does not trigger the partner scan",
           run([cell(1, data={"image/png": "MARKET_SHARE_PCT"}), cell(2, good_integrity)])
           ["no_partner_fields_in_outputs"] == PASS)
    expect("a Styler repr instead of a table fails",
           run([cell(1, data={"text/plain": ["<pandas.io.formats.style.Styler at 0x1>"]}),
                cell(2, good_integrity)])["no_styler_reprs"] == FAIL)
    expect("an integrity cell with a False match fails",
           run([cell(1), cell(2, good_integrity.replace("automl_search            matches the lock: True",
                                                          "automl_search            matches the lock: False"))])
           ["integrity_cell_all_true"] == FAIL)
    expect("an integrity cell that never checks the decision record fails",
           run([cell(1), cell(2, good_integrity.replace("names this lock: True", ""))])
           ["integrity_cell_all_true"] == FAIL)
    expect("a machine-specific path in the source fails",
           run([cell(1, source="open('/Users/someone/data.json')"), cell(2, good_integrity)])
           ["no_absolute_paths"] == FAIL)
    expect("a Colab path is portable",
           run([cell(1, source="Path('/content/drive/MyDrive/inteli-g03')"), cell(2, good_integrity)])
           ["no_absolute_paths"] == PASS)

    print("selftest: the final-report figure lock")

    def make_figure_repo(
        repo: Path,
        figure_sha: str | None = None,
        source_sha: str | None = None,
        contract: str | None = None,
        drop_figure: bool = False,
        csv_source: bool = False,
    ) -> str:
        """Write a one-record manifest and the files it lists; return the figure path."""
        figure_relative = "assets/final_model/report_figures/synthetic_2025.png"
        source_relative = (
            "assets/final_model/synthetic_source_2025.csv"
            if csv_source
            else "assets/final_model/synthetic_source_2025.json"
        )
        figure = repo / figure_relative
        figure.parent.mkdir(parents=True, exist_ok=True)
        figure.write_bytes(b"\x89PNG\r\n\x1a\n synthetic figure")
        source = repo / source_relative
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text('{"synthetic": true}\n', encoding="utf-8")
        record = {
            "figure": figure_relative,
            "sha256": figure_sha or content_sha256(figure),
            "sources": [
                {
                    "path": source_relative,
                    "sha256": source_sha or content_sha256(source),
                }
            ],
        }
        payload = {
            "artifact": "final_report_figures_manifest",
            "records": [record],
            "hash_contract": contract or cfg.REPORT_FIGURES_HASH_CONTRACT,
        }
        manifest = repo / cfg.REPORT_FIGURES_MANIFEST
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        if drop_figure:
            figure.unlink()
        return figure_relative

    def run_figure_check(repo: Path):
        report = Report()
        check_report_figures(report, repo)
        return report

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        figure_relative = make_figure_repo(repo)
        got = statuses(run_figure_check(repo))
        expect(
            "a good synthetic figure manifest passes its record",
            got[figure_check_name(figure_relative)] == PASS,
        )
        expect(
            "a good synthetic manifest carries the Artifact 7 hash contract",
            got["report_figures_hash_contract"] == PASS,
        )
        expect(
            "a good synthetic manifest lists no CSV",
            got["report_figures_no_csv"] == PASS,
        )
        expect(
            "the citation sub-check skips while the final report is not updated",
            got["report_figures_documented"] == SKIP,
        )

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        figure_relative = make_figure_repo(repo, figure_sha="0" * 64)
        result = next(
            r
            for r in run_figure_check(repo).results
            if r.name == figure_check_name(figure_relative)
        )
        expect(
            "a figure sha that does not match fails the record", result.status == FAIL
        )
        expect(
            "the figure-sha failure names the drift",
            any("figure hash drift" in line for line in result.evidence),
        )

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        figure_relative = make_figure_repo(repo, source_sha="1" * 64)
        result = next(
            r
            for r in run_figure_check(repo).results
            if r.name == figure_check_name(figure_relative)
        )
        expect(
            "a source sha that does not match fails the record", result.status == FAIL
        )
        expect(
            "the source-sha failure names the drift",
            any("source hash drift" in line for line in result.evidence),
        )

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        figure_relative = make_figure_repo(repo, drop_figure=True)
        result = next(
            r
            for r in run_figure_check(repo).results
            if r.name == figure_check_name(figure_relative)
        )
        expect("a missing figure file fails the record", result.status == FAIL)
        expect(
            "the missing-figure failure names the file",
            any("missing figure" in line for line in result.evidence),
        )

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        make_figure_repo(repo, contract="sha256; something else")
        expect(
            "a manifest written under a foreign hash contract fails",
            statuses(run_figure_check(repo))["report_figures_hash_contract"] == FAIL,
        )

    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        make_figure_repo(repo, csv_source=True)
        expect(
            "a CSV source is rejected by the manifest",
            statuses(run_figure_check(repo))["report_figures_no_csv"] == FAIL,
        )

    if failures:
        print(f"\nthe harness did not behave as expected: {', '.join(failures)}")
        return 1
    print("\nevery seeded defect was caught and no correct value was flagged")
    return 0


# --------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Artifact 8 QA harness")
    parser.add_argument("--selftest", action="store_true",
                        help="check the harness itself against deliberately broken samples")
    parser.add_argument("--repo", default=".", help="repository root")
    parser.add_argument("--caderno-dir", default=cfg.CADERNO_DIR,
                        help="folder holding the ANS Caderno editions")
    parser.add_argument("--execute", action="store_true",
                        help="re-run notebooks/8_final_model.ipynb in a temporary folder and check the fresh run")
    parser.add_argument("--notebook-only", action="store_true",
                        help="run only the notebook 8 checks, skipping the identifier and Caderno checks "
                             "(and so the documented 186-against-93 finding that makes the full run exit 1)")
    args = parser.parse_args()

    if args.selftest:
        return selftest()

    repo = Path(args.repo).resolve()
    caderno_dir = Path(args.caderno_dir)
    if not caderno_dir.is_absolute():
        caderno_dir = repo / caderno_dir

    report = Report()
    if not args.notebook_only:
        check_sealed_holdout_ids(report, repo)
        check_development_ids(report, repo)
        check_frozen_holdout_count(report, repo)
        check_release_manifest_agreement(report, repo)
        check_target_formula(report, repo)
        check_caderno_consistency(report, repo, caderno_dir)
        check_report_figures(report, repo)
    check_notebook8(report, repo, args.execute)

    print("Artifact 8 QA harness")
    print(f"repository:  {repo}")
    print(f"data:        {cfg.DATA_DIR}")
    print(f"caderno dir: {caderno_dir}")
    print(report.render())

    if report.failed:
        print("\nBlocking items:")
        for r in report.failed:
            print(f"  - {r.name}: {r.detail}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

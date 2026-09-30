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
import qa8_config as cfg  # noqa: E402
from artifact7_qa import FAIL, PASS, SKIP, Report  # noqa: E402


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
        report.add("sealed_ids_agree", CRIT_IDS, SKIP,
                   "git-ignored project data is not on this machine", absent)
        return

    manifest = read_rows(manifest_path)
    frame = read_rows(frame_path)
    missing = (require_columns(manifest, (cfg.GROUP_COLUMN, cfg.SPLIT_COLUMN), cfg.SPLIT_MANIFEST)
               + require_columns(frame, (cfg.GROUP_COLUMN, cfg.SPLIT_COLUMN), cfg.MODELING_TABLE))
    if missing:
        report.add("sealed_ids_agree", CRIT_IDS, FAIL, "expected columns are missing", missing)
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
# check: the July census against ANS's Caderno de Informação, table 4
# --------------------------------------------------------------------------

CRIT_CADERNO = "External cross-validation (ANS Caderno, table 4)"


# Tags that end a run of text sitting outside a table cell. A Caderno heading
# lives in one of these, and it is the anchor that tells table 4 from table 5,
# so the harvester keeps that text instead of only reading cells.
_BLOCK_TAGS = frozenset(
    {"p", "div", "table", "tr", "caption", "body", "h1", "h2", "h3", "h4", "h5", "h6",
     "li", "ul", "ol", "section", "font", "b", "strong", "span", "hr"}
)


class _TableHarvester:
    """Flatten an HTML document into rows of cells, in document order.

    Brazilian public bodies routinely publish an `.xls` that is really an HTML
    document, so this is a first-class input shape rather than a fallback.

    Text outside a `<td>` becomes a single-cell row of its own. That matters:
    the Caderno prints "Tabela 4 - ..." in a paragraph above the table, and
    without it the extractor cannot tell table 4 from any other table that
    lists the same state names.
    """

    def __init__(self) -> None:
        from html.parser import HTMLParser

        class Parser(HTMLParser):
            def __init__(self) -> None:
                super().__init__(convert_charrefs=True)
                self.rows, self.row, self.cell, self.loose = [], [], [], []
                self.in_cell = False

            def _flush_loose(self):
                text = "".join(self.loose).strip()
                self.loose = []
                if text:
                    self.rows.append([text])

            def handle_starttag(self, tag, attrs):
                if tag in ("td", "th"):
                    self._flush_loose()
                    self.in_cell, self.cell = True, []
                elif tag == "tr":
                    self._flush_loose()
                    self.row = []
                elif tag == "br":
                    if self.in_cell:
                        self.cell.append(" ")
                    else:
                        self._flush_loose()
                elif tag in _BLOCK_TAGS and not self.in_cell:
                    self._flush_loose()

            def handle_endtag(self, tag):
                if tag in ("td", "th") and self.in_cell:
                    self.row.append("".join(self.cell).strip())
                    self.in_cell = False
                elif tag == "tr":
                    if any(c for c in self.row):
                        self.rows.append(self.row)
                    self.row = []
                elif tag in _BLOCK_TAGS and not self.in_cell:
                    self._flush_loose()

            def handle_data(self, data):
                if self.in_cell:
                    self.cell.append(data)
                else:
                    self.loose.append(data)

            def close(self):
                super().close()
                if any(c for c in self.row):
                    self.rows.append(self.row)
                    self.row = []
                self._flush_loose()

        self._parser = Parser()

    def rows(self, text: str) -> list:
        self._parser.feed(text)
        self._parser.close()
        return self._parser.rows


def _decode(payload: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return payload.decode(encoding)
        except UnicodeDecodeError:
            continue
    return payload.decode("latin-1", errors="replace")


def load_caderno_rows(path: Path) -> tuple[list, str]:
    """Return (rows of cells, how it was read) for one Caderno file.

    Three shapes reach this function in practice, so it sniffs rather than
    trusting the extension:

    - a real binary workbook (OLE2/BIFF or a zipped OOXML), which needs pandas
      and an Excel engine and is therefore optional
    - an HTML table saved as `.xls`
    - delimited text saved as `.xls`, or a sibling CSV/TSV export

    Raises LookupError with an actionable message when the file is a binary
    workbook and no engine is installed, so the check SKIPs with an
    instruction instead of failing on a missing optional dependency.
    """
    head = path.open("rb").read(8)
    if head.startswith(b"\xd0\xcf\x11\xe0") or head.startswith(b"PK\x03\x04"):
        try:
            import pandas as pd
        except ImportError as exc:
            raise LookupError(
                f"{path.name} is a binary workbook and pandas is not installed "
                f"({exc}). Either run this check inside the pixi environment, or export "
                f"table 4 next to it as {path.stem}.table4.csv."
            ) from exc
        try:
            sheets = pd.read_excel(path, sheet_name=None, header=None, dtype=object)
        except Exception as exc:  # engine missing, or a sheet pandas cannot open
            raise LookupError(
                f"{path.name} is a binary workbook that pandas could not open ({exc}). "
                f"Install an Excel engine (xlrd for .xls, openpyxl for .xlsx), or export "
                f"table 4 next to it as {path.stem}.table4.csv."
            ) from exc
        rows = []
        for frame in sheets.values():
            for record in frame.itertuples(index=False, name=None):
                cells = ["" if v is None or v != v else str(v) for v in record]
                if any(c.strip() for c in cells):
                    rows.append(cells)
        return rows, "binary workbook via pandas"

    text = _decode(path.read_bytes())
    lowered = text[:4096].lower()
    if "<table" in lowered or "<html" in lowered or lowered.lstrip().startswith("<"):
        return _TableHarvester().rows(text), "HTML table"

    sample = "\n".join(text.splitlines()[:50])
    delimiter = max((";", "\t", ","), key=sample.count)
    rows = [row for row in csv.reader(text.splitlines(), delimiter=delimiter) if any(row)]
    return rows, f"delimited text (separator {delimiter!r})"


def _state_row_values(rows, names) -> list:
    """(row index, UF, value) for every row that names a state and holds a number.

    The label is the row's first non-empty cell and the value its first numeric
    cell after that label, which is how every edition of table 4 is laid out.
    """
    found = []
    for index, row in enumerate(rows):
        cells = [str(c) for c in row]
        label_at = next((i for i, c in enumerate(cells) if c.strip()), None)
        if label_at is None:
            continue
        uf = names.get(fold(cells[label_at]))
        if uf is None:
            continue
        for cell in cells[label_at + 1:]:
            number = parse_number(cell)
            if number is not None:
                found.append((index, uf, number))
                break
    return found


def extract_state_totals(rows, states=None) -> tuple[dict, str]:
    """Pull {UF: beneficiaries} out of table 4 of a parsed Caderno sheet.

    Returns (totals, how it was located), because how the table was found is
    evidence a reader needs: the same state names appear in several tables of
    the Caderno, and the first number next to "Acre" is a different quantity in
    each one.

    Preferred path: scan from the "Tabela 4" heading to the next numbered
    table, and read only inside that window.

    When the sheet carries no such heading - which is the normal shape of a
    hand-exported table-4 CSV - fall back to the largest contiguous block of
    state rows. If two blocks tie for largest, the table cannot be identified,
    so this returns nothing rather than guessing: a QA harness reporting no
    number is recoverable, one reporting the wrong number is not.
    """
    names = states if states is not None else cfg.CADERNO_STATE_NAMES
    start = re.compile(cfg.CADERNO_TABLE_MARKER)
    end = re.compile(cfg.CADERNO_TABLE_END_MARKER)

    windows, open_at = [], None
    for index, row in enumerate(rows):
        text = fold(" ".join(str(c) for c in row))
        if open_at is None:
            if start.search(text):
                open_at = index + 1
        elif end.search(text):
            windows.append((open_at, index))
            open_at = None
    if open_at is not None:
        windows.append((open_at, len(rows)))

    candidates = _state_row_values(rows, names)

    if windows:
        totals = {}
        for first, last in windows:
            for _, uf, value in (c for c in candidates if first <= c[0] < last):
                totals.setdefault(uf, value)
            if len(totals) == len(names):
                break
        return totals, f"anchored on the {cfg.CADERNO_TABLE_LABEL} heading"

    if not candidates:
        return {}, "no state row was found in the sheet"

    # Group the state rows into contiguous blocks. A stray one-row mention of a
    # state in another table becomes its own block and loses to the real table.
    blocks, block = [], [candidates[0]]
    for entry in candidates[1:]:
        if entry[0] == block[-1][0] + 1:
            block.append(entry)
        else:
            blocks.append(block)
            block = [entry]
    blocks.append(block)

    ranked = sorted(blocks, key=lambda b: len({uf for _, uf, _ in b}), reverse=True)
    best = len({uf for _, uf, _ in ranked[0]})
    if len(ranked) > 1 and len({uf for _, uf, _ in ranked[1]}) == best:
        tied = sum(1 for b in ranked if len({uf for _, uf, _ in b}) == best)
        return {}, (f"no {cfg.CADERNO_TABLE_LABEL} heading, and {tied} blocks of state rows "
                    f"are equally large, so {cfg.CADERNO_TABLE_LABEL} cannot be identified")
    totals = {}
    for _, uf, value in ranked[0]:
        totals.setdefault(uf, value)
    return totals, (f"no {cfg.CADERNO_TABLE_LABEL} heading; used the largest contiguous "
                    f"block of state rows ({best} states)")


def july_census_by_state(path: Path) -> dict:
    """The project's own July medical-plan census, summed per federative unit.

    The interim census this reads is already medical-only: the pipeline drops
    dental-only coverage upstream, which is the same scope as table 4.
    """
    totals = {}
    for row in read_rows(path):
        uf = str(row[cfg.CENSUS_STATE_COLUMN]).strip().upper()
        totals[uf] = totals.get(uf, 0.0) + float(row[cfg.EXPOSURE_COLUMN] or 0)
    return totals


def compare_against_references(census: dict, references: dict,
                               tolerance_pct: float = cfg.CADERNO_TOLERANCE_PCT,
                               states=None) -> tuple[list, list]:
    """Compare a July census with two reference editions, per state.

    `references` maps an edition label to {UF: beneficiaries}. A state is
    flagged only when July misses *every* available reference by more than
    `tolerance_pct`: July genuinely sits between June and September, so being
    close to one of them is agreement, not luck.

    Returns (flagged, unchecked): one line per state that is far from both, and
    one per state no edition covers.
    """
    watched = list(states if states is not None else cfg.NORTH_STATES)
    flagged, unchecked = [], []
    for uf in watched:
        july = census.get(uf)
        if july is None:
            unchecked.append(f"{uf}: absent from the July census")
            continue
        gaps = {}
        for label, table in references.items():
            reference = table.get(uf)
            if reference:
                gaps[label] = (july - reference) / reference * 100.0
        if not gaps:
            unchecked.append(f"{uf}: no reference edition covers it")
            continue
        if min(abs(g) for g in gaps.values()) > tolerance_pct:
            detail = ", ".join(
                f"{label} {references[label][uf]:,.0f} ({gap:+.1f}%)"
                for label, gap in sorted(gaps.items())
            )
            flagged.append(f"{uf}: July {july:,.0f} vs {detail}")
    return flagged, unchecked


def check_caderno_consistency(report, repo: Path, caderno_dir: Path) -> None:
    census_path = repo / cfg.DATA_DIR / cfg.CENSUS_TABLE
    if not census_path.exists():
        report.add("caderno_state_totals", CRIT_CADERNO, SKIP,
                   f"{cfg.CENSUS_TABLE} is absent")
        return
    rows = read_rows(census_path)
    missing = require_columns(rows, (cfg.CENSUS_STATE_COLUMN, cfg.EXPOSURE_COLUMN), cfg.CENSUS_TABLE)
    if missing:
        report.add("caderno_state_totals", CRIT_CADERNO, FAIL,
                   "expected census columns are missing", missing)
        return
    census = july_census_by_state(census_path)

    references, notes = {}, []
    for filename, competency in cfg.CADERNO_EDITIONS.items():
        candidates = [caderno_dir / filename,
                      caderno_dir / f"{Path(filename).stem}.table4.csv"]
        path = next((p for p in candidates if p.exists()), None)
        if path is None:
            notes.append(f"{filename} (reporting {competency}) is not in {caderno_dir}")
            continue
        try:
            parsed, how = load_caderno_rows(path)
        except LookupError as exc:
            notes.append(str(exc))
            continue
        totals, located = extract_state_totals(parsed)
        covered = {uf: v for uf, v in totals.items() if uf in cfg.NORTH_STATES}
        if not covered:
            notes.append(f"{path.name}: read as {how}, but table 4 yielded no "
                         f"North-region state ({located})")
            continue
        missing_states = [uf for uf in cfg.NORTH_STATES if uf not in covered]
        note = (f"{path.name}: read as {how}, {located}, "
                f"{len(covered)} North states for {competency}")
        if missing_states:
            note += f" (not covered: {', '.join(missing_states)})"
        references[competency] = covered
        notes.append(note)

    if not references:
        report.add("caderno_state_totals", CRIT_CADERNO, SKIP,
                   "no ANS Caderno edition is available to compare against", notes)
        return

    flagged, unchecked = compare_against_references(census, references)
    if flagged:
        report.add("caderno_state_totals", CRIT_CADERNO, FAIL,
                   f"{len(flagged)} North-region state(s) sit more than "
                   f"{cfg.CADERNO_TOLERANCE_PCT:g}% from every ANS reference point",
                   flagged + notes)
        return
    detail = (f"every North-region state is within {cfg.CADERNO_TOLERANCE_PCT:g}% of an ANS "
              f"reference point ({', '.join(sorted(references))})")
    if len(references) < len(cfg.CADERNO_EDITIONS):
        detail += f"; {len(cfg.CADERNO_EDITIONS) - len(references)} edition(s) unavailable"
    report.add("caderno_state_totals", CRIT_CADERNO, PASS, detail, unchecked + notes)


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
    expect("a non-numeric cell is not a number", parse_number("Pará") is None)
    expect("an empty cell is not a number", parse_number("") is None)
    expect("a dash placeholder is not a number", parse_number("-") is None)
    expect("accents and case fold together", fold("RONDÔNIA") == fold(" rondonia "))

    table4 = [
        ["Tabela 4 - Beneficiários por Unidade da Federação"],
        ["Unidade da Federação", "Assistência médica"],
        ["Acre", "46.096"],
        ["Amazonas", "687.398"],
        ["Amapá", "64.515"],
        ["Pará", "891.472"],
        ["Rondônia", "164.021"],
        ["Roraima", "32.070"],
        ["Tocantins", "130.967"],
        ["Tabela 5 - Something else"],
        ["Acre", "999.999"],
    ]
    totals, located = extract_state_totals(table4)
    expect("table 4 yields all seven North states", len(totals) == 7)
    expect("table 4 values are read, not table 5's", totals.get("AC") == 46096.0)
    expect("an accented state name resolves", totals.get("PA") == 891472.0)
    expect("the locator reports that it anchored on the heading", "anchored" in located)

    # A state named in an earlier table must not be mistaken for table 4's row.
    with_table3 = [["Tabela 3 - Operadoras em atividade"], ["Acre", "7"]] + table4
    totals, _ = extract_state_totals(with_table3)
    expect("a state named in Tabela 3 does not shadow its table 4 row",
           totals.get("AC") == 46096.0 and len(totals) == 7)

    html = ("<html><body><p>Tabela 3 - Operadoras</p><table>"
            "<tr><td>Acre</td><td>7</td></tr></table>"
            "<p>Tabela 4 - Beneficiarios por UF</p><table>"
            "<tr><th>UF</th><th>Total</th></tr>"
            "<tr><td>Acre</td><td>46.096</td></tr>"
            "<tr><td>Par&aacute;</td><td>891.472</td></tr>"
            "</table><p>Tabela 5 - Taxa</p><table>"
            "<tr><td>Acre</td><td>5,2</td></tr></table></body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "caderno_set25.xls"
        path.write_text(html, encoding="utf-8")
        rows, how = load_caderno_rows(path)
        expect("an HTML document saved as .xls is read", how == "HTML table")
        expect("a heading outside a table cell is kept as an anchor row",
               ["Tabela 4 - Beneficiarios por UF"] in rows)
        harvested, located = extract_state_totals(rows)
        expect("only table 4's numbers are extracted from the HTML",
               harvested == {"AC": 46096.0, "PA": 891472.0})
        expect("the HTML locator reports the anchor", "anchored" in located)

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "caderno_dez25.table4.csv"
        path.write_text("UF;Total\nAcre;46096\nPará;891472\n", encoding="utf-8")
        rows, how = load_caderno_rows(path)
        expect("a semicolon-delimited export is read", how.startswith("delimited text"))
        harvested, located = extract_state_totals(rows)
        expect("a headingless export is read as one contiguous block",
               harvested == {"AC": 46096.0, "PA": 891472.0})
        expect("the locator says no heading was present", "no" in located and "heading" in located)

    # Two equally large blocks of state rows and no heading: refuse to guess.
    ambiguous = [["Acre", "7"], ["Pará", "9"], [""], ["Acre", "46096"], ["Pará", "891472"]]
    harvested, located = extract_state_totals(ambiguous)
    expect("an ambiguous headingless sheet yields nothing rather than a guess",
           harvested == {} and "cannot be identified" in located)

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "caderno_set25.xls"
        path.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1padding")
        try:
            load_caderno_rows(path)
            engine_available = True
        except LookupError as exc:
            engine_available = False
            expect("a binary workbook with no engine asks for a CSV export",
                   "table4.csv" in str(exc))
        if engine_available:
            expect("a binary workbook is read when an engine is installed", True)

    print("selftest: Caderno consistency comparison")
    june = {"AC": 46000.0, "AM": 680000.0, "PA": 880000.0}
    september = {"AC": 46500.0, "AM": 695000.0, "PA": 900000.0}
    references = {"2025-06": june, "2025-09": september}
    between = {"AC": 46096.0, "AM": 687398.0, "PA": 891472.0}
    flagged, unchecked = compare_against_references(between, references, states=["AC", "AM", "PA"])
    expect("a census between the two editions is not flagged", flagged == [])
    expect("nothing is reported unchecked when both editions cover the states", unchecked == [])
    drifted = dict(between, PA=1_400_000.0)
    flagged, _ = compare_against_references(drifted, references, states=["AC", "AM", "PA"])
    expect("a state far from both editions is flagged",
           len(flagged) == 1 and flagged[0].startswith("PA:"))
    near_one = dict(between, PA=900_000.0)
    flagged, _ = compare_against_references(near_one, references, states=["AC", "AM", "PA"])
    expect("a state matching one edition exactly is not flagged", flagged == [])
    flagged, _ = compare_against_references(between, {"2025-06": june}, states=["AC", "AM", "PA"])
    expect("a single available edition still compares", flagged == [])
    flagged, unchecked = compare_against_references(between, references, states=["AC", "RR"])
    expect("a state no edition covers is reported unchecked, not flagged",
           flagged == [] and len(unchecked) == 1 and unchecked[0].startswith("RR:"))
    flagged, unchecked = compare_against_references({}, references, states=["AC"])
    expect("a state missing from the census is reported unchecked",
           flagged == [] and "absent from the July census" in unchecked[0])
    tiny_gap = dict(between, AC=46000.0 * 1.04)
    flagged, _ = compare_against_references(tiny_gap, {"2025-06": june}, states=["AC"])
    expect("a gap inside the tolerance is not flagged", flagged == [])
    over_gap = dict(between, AC=46000.0 * 1.06)
    flagged, _ = compare_against_references(over_gap, {"2025-06": june}, states=["AC"])
    expect("a gap outside the tolerance is flagged", len(flagged) == 1)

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
    args = parser.parse_args()

    if args.selftest:
        return selftest()

    repo = Path(args.repo).resolve()
    caderno_dir = Path(args.caderno_dir)
    if not caderno_dir.is_absolute():
        caderno_dir = repo / caderno_dir

    report = Report()
    check_sealed_holdout_ids(report, repo)
    check_development_ids(report, repo)
    check_frozen_holdout_count(report, repo)
    check_release_manifest_agreement(report, repo)
    check_target_formula(report, repo)
    check_caderno_consistency(report, repo, caderno_dir)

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

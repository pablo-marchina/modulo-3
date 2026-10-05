#!/usr/bin/env python3
"""A minimal, dependency-free writer for `.xlsx` workbooks with several sheets.

The MVP prediction base has to ship as an XLSX carrying a column-dictionary sheet beside the data,
and the pinned environment has no Excel engine. The alternative was adding `openpyxl`, which
rewrites `pixi.lock` for every teammate and re-triggers the CI jobs that watch it, so the little of
the format this project actually needs is implemented here instead. This mirrors
`src/qa/xls_reader.py`, which hand-rolls the reading side of the same trade for the QA harness.

Scope, kept narrow on purpose: a workbook of flat sheets, a bold frozen header row, numbers written
as numbers, text written as inline strings, and blanks for missing values. Formulas, dates, merged
cells, charts, number formats and reading are all out of scope. A value that is neither numeric,
boolean nor missing is written as its `str()`.

NaN is written as a blank cell, because XLSX has no numeric NaN. Infinity has no representation
either and is rejected rather than silently turned into text, so a broken number cannot reach the
partner's workbook looking like a label.

Reference: ECMA-376 Part 1 (SpreadsheetML); the parts written here are the minimum Excel,
LibreOffice and pandas' own reader all accept.

Usage:
    from xlsx_writer import write_workbook
    write_workbook(path, {"prediction_base": base_df, "column_dictionary": dictionary_df})

    python src/reporting/xlsx_writer.py --selfcheck
"""

from __future__ import annotations

import argparse
import math
import re
import zipfile
from pathlib import Path

# Workbook limits (ECMA-376 / Excel). Exceeding either produces a file Excel refuses to open, so
# the writer fails loudly instead.
MAX_ROWS = 1_048_576
MAX_COLUMNS = 16_384

# Sheet-name rules Excel enforces: 31 characters, none of these, non-blank, unique per workbook.
MAX_SHEET_NAME = 31
FORBIDDEN_SHEET_CHARS = r"[]:*?/\\"

# Column width is sized from the widest cell, so the dictionary sheet reads without dragging
# borders. Capped because one long sentence should not push the rest of the table off-screen.
MIN_COLUMN_WIDTH = 8.0
MAX_COLUMN_WIDTH = 60.0
WIDTH_PADDING = 2.0

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_RELS_DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_RELS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CONTENT_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"

XML_DECLARATION = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'

# XML 1.0 forbids most control characters outright; they cannot be escaped, only dropped. Excel
# writes them as nothing too, so a stray \x00 in a source string does not corrupt the workbook.
_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

# Style indexes into the `cellXfs` table written by `_styles_xml`: plain body cells and the bold
# header row.
STYLE_DEFAULT = 0
STYLE_HEADER = 1


def column_letter(index: int) -> str:
    """Spreadsheet column name for a 0-based index: 0 -> A, 25 -> Z, 26 -> AA."""
    if index < 0:
        raise ValueError(f"column index must be non-negative, got {index}")
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def escape(text: str) -> str:
    """Escape a string for XML character data and drop the characters XML cannot carry."""
    text = _ILLEGAL_XML.sub("", text)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _unwrap(value):
    """Turn a numpy/pandas scalar into the plain Python value behind it.

    The frames this writes come from pandas, so a cell is typically `numpy.float64` or
    `numpy.int64` rather than `float` or `int`. `numpy.float64` happens to subclass `float`, but
    `numpy.int64` and `numpy.bool_` subclass nothing useful, so the numeric branch below would miss
    them. `.item()` is the same unwrapping the repo's JSON writers use.
    """
    if isinstance(value, (str, bytes)):
        return value
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return item()
        except (ValueError, TypeError):  # pragma: no cover - multi-element array in a cell
            return value
    return value


def _is_missing(value) -> bool:
    """True for None and float NaN, both of which become a blank cell.

    `sheet_from_dataframe` converts with `na_value=None`, so pandas' own NA sentinels arrive here
    as None and need no separate branch. A NaN that reaches a cell some other way is still caught:
    `numpy.float64` subclasses `float`.
    """
    if value is None:
        return True
    return isinstance(value, float) and math.isnan(value)


def _cell(reference: str, value, style: int) -> str:
    """One `<c>` element. `style` indexes the `cellXfs` table."""
    attributes = f' s="{style}"' if style else ""
    if _is_missing(value):
        return f'<c r="{reference}"{attributes}/>'
    value = _unwrap(value)
    # bool before int: in Python `True` is an `int`, and writing it as 1 would lose the type.
    if isinstance(value, bool):
        return f'<c r="{reference}"{attributes} t="b"><v>{int(value)}</v></c>'
    if isinstance(value, (int, float)):
        if isinstance(value, float):
            if math.isnan(value):
                return f'<c r="{reference}"{attributes}/>'
            if math.isinf(value):
                raise ValueError(
                    f"cell {reference} is {value}; XLSX has no representation for infinity, so "
                    "the source number must be fixed rather than written as text"
                )
        return f'<c r="{reference}"{attributes}><v>{value!r}</v></c>'
    text = escape(str(value))
    # xml:space="preserve" keeps leading/trailing spaces, which Excel would otherwise trim.
    return (
        f'<c r="{reference}"{attributes} t="inlineStr">'
        f'<is><t xml:space="preserve">{text}</t></is></c>'
    )


def _column_widths(headers, rows):
    """Width per column from the widest cell seen, clamped to the readable band."""
    widths = [len(str(header)) for header in headers]
    for row in rows:
        for index, value in enumerate(row):
            if _is_missing(value):
                continue
            length = len(str(_unwrap(value)))
            if length > widths[index]:
                widths[index] = length
    return [
        min(MAX_COLUMN_WIDTH, max(MIN_COLUMN_WIDTH, width + WIDTH_PADDING))
        for width in widths
    ]


def _worksheet_xml(headers, rows) -> str:
    """The `<worksheet>` part: a frozen bold header row, then the body."""
    n_rows = len(rows) + 1
    if n_rows > MAX_ROWS:
        raise ValueError(f"{n_rows} rows exceeds the XLSX limit of {MAX_ROWS}")
    if len(headers) > MAX_COLUMNS:
        raise ValueError(f"{len(headers)} columns exceeds the XLSX limit of {MAX_COLUMNS}")

    references = [column_letter(index) for index in range(len(headers))]
    widths = _column_widths(headers, rows)
    cols = "".join(
        f'<col min="{index + 1}" max="{index + 1}" width="{width:.2f}" customWidth="1"/>'
        for index, width in enumerate(widths)
    )

    parts = [
        XML_DECLARATION,
        f'<worksheet xmlns="{NS_MAIN}">',
        # ySplit="1" keeps the header visible while the partner scrolls a 20k-row table.
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>",
        f"<cols>{cols}</cols>" if cols else "",
        "<sheetData>",
        '<row r="1">'
        + "".join(
            _cell(f"{reference}1", header, STYLE_HEADER)
            for reference, header in zip(references, headers)
        )
        + "</row>",
    ]
    for offset, row in enumerate(rows):
        number = offset + 2
        parts.append(
            f'<row r="{number}">'
            + "".join(
                _cell(f"{reference}{number}", value, STYLE_DEFAULT)
                for reference, value in zip(references, row)
            )
            + "</row>"
        )
    parts.append("</sheetData></worksheet>")
    return "".join(parts)


def _styles_xml() -> str:
    """Two cell formats: the default, and bold for the header row.

    The two fills and the empty border are not decoration: Excel expects the first fill to be
    `none` and the second `gray125`, and rejects a `styleSheet` that omits the collections.
    """
    return (
        XML_DECLARATION
        + f'<styleSheet xmlns="{NS_MAIN}">'
        "<fonts count=\"2\"><font/><font><b/></font></fonts>"
        '<fills count="2"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border/></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        "</cellXfs></styleSheet>"
    )


def _workbook_xml(names) -> str:
    sheets = "".join(
        f'<sheet name="{escape(name)}" sheetId="{index + 1}" r:id="rId{index + 1}"/>'
        for index, name in enumerate(names)
    )
    return (
        XML_DECLARATION
        + f'<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_RELS_DOC}">'
        f"<sheets>{sheets}</sheets></workbook>"
    )


def _workbook_rels_xml(n_sheets: int) -> str:
    relationships = "".join(
        f'<Relationship Id="rId{index + 1}" '
        f'Type="{NS_RELS_DOC}/worksheet" Target="worksheets/sheet{index + 1}.xml"/>'
        for index in range(n_sheets)
    )
    relationships += (
        f'<Relationship Id="rId{n_sheets + 1}" '
        f'Type="{NS_RELS_DOC}/styles" Target="styles.xml"/>'
    )
    return (
        XML_DECLARATION
        + f'<Relationships xmlns="{NS_RELS_PKG}">{relationships}</Relationships>'
    )


def _root_rels_xml() -> str:
    return (
        XML_DECLARATION
        + f'<Relationships xmlns="{NS_RELS_PKG}">'
        f'<Relationship Id="rId1" Type="{NS_RELS_DOC}/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )


def _content_types_xml(n_sheets: int) -> str:
    sheet_overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{index + 1}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for index in range(n_sheets)
    )
    return (
        XML_DECLARATION
        + f'<Types xmlns="{NS_CONTENT_TYPES}">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
        'officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-'
        'officedocument.spreadsheetml.styles+xml"/>'
        f"{sheet_overrides}</Types>"
    )


def _validate_sheet_names(names) -> None:
    seen = set()
    for name in names:
        if not name or not str(name).strip():
            raise ValueError("sheet names must not be blank")
        name = str(name)
        if len(name) > MAX_SHEET_NAME:
            raise ValueError(
                f"sheet name {name!r} is {len(name)} characters; Excel allows {MAX_SHEET_NAME}"
            )
        bad = sorted(set(name) & set(FORBIDDEN_SHEET_CHARS))
        if bad:
            raise ValueError(f"sheet name {name!r} contains forbidden character(s) {bad}")
        lowered = name.lower()
        if lowered in seen:
            raise ValueError(f"duplicate sheet name {name!r} (Excel compares case-insensitively)")
        seen.add(lowered)


def sheet_from_dataframe(frame):
    """`(headers, rows)` for a pandas DataFrame, with the index left out.

    Column order is the frame's own. Values are handed over as they are; `_cell` unwraps the numpy
    scalars and turns the missing ones into blanks.
    """
    headers = [str(column) for column in frame.columns]
    rows = frame.to_numpy(dtype=object, na_value=None).tolist()
    return headers, rows


def write_workbook(path, sheets) -> Path:
    """Write `sheets` to `path` as an XLSX workbook and return the path.

    `sheets` maps sheet name to either a pandas DataFrame or a `(headers, rows)` pair. Insertion
    order becomes tab order, so the data sheet goes in before its dictionary. The file is written
    in one `zipfile` pass and deflated: the prediction base is mostly repeated short strings, which
    compress to a fraction of the CSV.
    """
    path = Path(path)
    if not sheets:
        raise ValueError("a workbook needs at least one sheet")
    _validate_sheet_names(sheets.keys())

    prepared = []
    for name, sheet in sheets.items():
        if hasattr(sheet, "columns"):
            prepared.append((str(name), *sheet_from_dataframe(sheet)))
        else:
            headers, rows = sheet
            prepared.append((str(name), [str(h) for h in headers], [list(r) for r in rows]))

    path.parent.mkdir(parents=True, exist_ok=True)
    n_sheets = len(prepared)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _content_types_xml(n_sheets))
        archive.writestr("_rels/.rels", _root_rels_xml())
        archive.writestr("xl/workbook.xml", _workbook_xml([name for name, _, _ in prepared]))
        archive.writestr("xl/_rels/workbook.xml.rels", _workbook_rels_xml(n_sheets))
        archive.writestr("xl/styles.xml", _styles_xml())
        for index, (_, headers, rows) in enumerate(prepared):
            archive.writestr(
                f"xl/worksheets/sheet{index + 1}.xml", _worksheet_xml(headers, rows)
            )
    return path


# --- reading back, for verification only --------------------------------------------------------
# These two exist so a caller can prove that what landed on disk is what it handed over -- the
# prediction base asserts its CSV and its XLSX carry the same data, and that assertion is only worth
# making against the real bytes. They understand exactly what `write_workbook` emits (inline
# strings, numbers, booleans, blanks) and are not a general-purpose XLSX reader: a workbook from
# Excel itself would use a shared-string table, which is deliberately not handled here.
def sheet_names(path) -> list[str]:
    """Sheet names of a workbook, in tab order."""
    import xml.etree.ElementTree as ElementTree

    with zipfile.ZipFile(Path(path)) as archive:
        workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    return [
        node.get("name") for node in workbook.find(f"{{{NS_MAIN}}}sheets")
    ]


def read_sheet(path, sheet):
    """`(headers, rows)` read back from a workbook this module wrote.

    `sheet` is a name or a 0-based index. Numeric cells come back as `int` or `float`, booleans as
    `bool`, blank cells as `None`, everything else as `str`. Cells absent from the XML (a blank at
    the end of a row) are filled in from the header count, so every row has the same width.
    """
    import xml.etree.ElementTree as ElementTree

    path = Path(path)
    names = sheet_names(path)
    if isinstance(sheet, str):
        if sheet not in names:
            raise KeyError(f"workbook has no sheet {sheet!r}; it has {names}")
        index = names.index(sheet)
    else:
        index = int(sheet)

    with zipfile.ZipFile(path) as archive:
        worksheet = ElementTree.fromstring(
            archive.read(f"xl/worksheets/sheet{index + 1}.xml")
        )
    body = worksheet.find(f"{{{NS_MAIN}}}sheetData")
    if body is None:
        return [], []

    parsed = []
    for row in body.findall(f"{{{NS_MAIN}}}row"):
        cells = {}
        for cell in row.findall(f"{{{NS_MAIN}}}c"):
            reference = cell.get("r") or ""
            letters = "".join(character for character in reference if character.isalpha())
            cells[_letter_index(letters)] = _read_cell(cell)
        if cells:
            width = max(cells) + 1
            parsed.append([cells.get(position) for position in range(width)])
        else:
            parsed.append([])

    if not parsed:
        return [], []
    headers = [("" if value is None else str(value)) for value in parsed[0]]
    rows = [row + [None] * (len(headers) - len(row)) for row in parsed[1:]]
    return headers, [row[: len(headers)] for row in rows]


def _letter_index(letters: str) -> int:
    """Inverse of `column_letter`: A -> 0, AA -> 26."""
    index = 0
    for character in letters:
        index = index * 26 + (ord(character.upper()) - ord("A") + 1)
    return index - 1


def _read_cell(cell):
    kind = cell.get("t")
    if kind == "inlineStr":
        node = cell.find(f"{{{NS_MAIN}}}is/{{{NS_MAIN}}}t")
        return "" if node is None or node.text is None else node.text
    value = cell.find(f"{{{NS_MAIN}}}v")
    if value is None or value.text is None:
        return None
    if kind == "b":
        return value.text == "1"
    text = value.text
    try:
        return int(text)
    except ValueError:
        return float(text)


def _selfcheck() -> None:
    """Round-trip a workbook with the stdlib only: write it, then parse every part back.

    No Excel engine is involved on either side, which is the point: the check proves the bytes are
    well-formed SpreadsheetML with the cells and types that went in, on a bare Python image.
    """
    import tempfile
    import xml.etree.ElementTree as ElementTree

    headers = ["text", "number", "flag", "blank", "awkward & <chars>"]
    rows = [
        ["alpha", 1, True, None, "a & b < c"],
        ["beta", -2.5, False, float("nan"), "  padded  "],
    ]
    dictionary = (["column", "meaning"], [["text", "a label"], ["number", "a value"]])

    with tempfile.TemporaryDirectory() as directory:
        path = write_workbook(Path(directory) / "selfcheck.xlsx", {
            "data": (headers, rows),
            "column_dictionary": dictionary,
        })
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            required = {
                "[Content_Types].xml",
                "_rels/.rels",
                "xl/workbook.xml",
                "xl/_rels/workbook.xml.rels",
                "xl/styles.xml",
                "xl/worksheets/sheet1.xml",
                "xl/worksheets/sheet2.xml",
            }
            missing = required - names
            assert not missing, f"workbook is missing part(s): {sorted(missing)}"
            for member in names:
                ElementTree.fromstring(archive.read(member))  # every part must parse

            sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            body = sheet.find(f"{{{NS_MAIN}}}sheetData")
            assert len(body) == len(rows) + 1, "header row plus one row per record"

            cells = {
                cell.get("r"): cell
                for row in body
                for cell in row.findall(f"{{{NS_MAIN}}}c")
            }
            assert cells["A1"].get("t") == "inlineStr", "header is a string cell"
            assert cells["A1"].get("s") == str(STYLE_HEADER), "header row is bold"
            assert cells["B2"].find(f"{{{NS_MAIN}}}v").text == "1", "int stays numeric"
            assert cells["B3"].find(f"{{{NS_MAIN}}}v").text == "-2.5", "float stays numeric"
            assert cells["C2"].get("t") == "b", "bool keeps its type"
            assert cells["D2"].find(f"{{{NS_MAIN}}}v") is None, "None is a blank cell"
            assert cells["D3"].find(f"{{{NS_MAIN}}}v") is None, "NaN is a blank cell"
            text = cells["E2"].find(f"{{{NS_MAIN}}}is/{{{NS_MAIN}}}t").text
            assert text == "a & b < c", f"escaping round-trips, got {text!r}"
            padded = cells["E3"].find(f"{{{NS_MAIN}}}is/{{{NS_MAIN}}}t").text
            assert padded == "  padded  ", f"spaces preserved, got {padded!r}"

            workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
            tabs = [
                node.get("name")
                for node in workbook.find(f"{{{NS_MAIN}}}sheets")
            ]
            assert tabs == ["data", "column_dictionary"], f"tab order kept, got {tabs}"

        # The verification reader must recover exactly what was written, types included: the
        # prediction base's CSV-versus-XLSX assertion is built on this round-trip.
        assert sheet_names(path) == ["data", "column_dictionary"]
        back_headers, back_rows = read_sheet(path, "data")
        assert back_headers == headers, f"headers round-trip, got {back_headers}"
        assert back_rows == [
            ["alpha", 1, True, None, "a & b < c"],
            ["beta", -2.5, False, None, "  padded  "],
        ], f"cells round-trip, got {back_rows}"
        assert read_sheet(path, 1)[0] == ["column", "meaning"], "sheets reachable by index"
        try:
            read_sheet(path, "absent")
        except KeyError:
            pass
        else:  # pragma: no cover
            raise AssertionError("an unknown sheet name should raise")

    assert column_letter(0) == "A" and column_letter(25) == "Z"
    assert column_letter(26) == "AA" and column_letter(701) == "ZZ"
    assert column_letter(702) == "AAA"
    for bad, reason in (
        ("x" * 32, "too long"),
        ("a/b", "forbidden character"),
        ("", "blank"),
    ):
        try:
            _validate_sheet_names([bad])
        except ValueError:
            pass
        else:  # pragma: no cover - the guard is the point of the check
            raise AssertionError(f"sheet name {bad!r} should be rejected ({reason})")
    try:
        _cell("A1", float("inf"), STYLE_DEFAULT)
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("infinity should be rejected, not written as text")

    print("xlsx_writer selfcheck: OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--selfcheck",
        action="store_true",
        help="write and re-parse a small workbook; needs no project data",
    )
    args = parser.parse_args()
    if args.selfcheck:
        _selfcheck()
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

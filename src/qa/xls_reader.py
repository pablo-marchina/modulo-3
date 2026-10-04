"""A minimal, dependency-free reader for legacy binary `.xls` workbooks.

ANS publishes the *Caderno de Informação da Saúde Suplementar* as a real OLE2
(BIFF8) workbook. The Artifact 8 QA harness has to read it, and the harness is
deliberately stdlib-only so CI can run its selftest on a bare Python image.
Pulling in pandas plus an Excel engine would change `pixi.lock`, which is an
environment decision outside the scope of a QA card, so the little of the format
this project actually needs is implemented here instead.

Scope, kept narrow on purpose: enough of the OLE2 container to extract the
`Workbook` stream, and enough of BIFF8 to recover cell values as text and
numbers. Formatting, dates, charts, formulas beyond their cached result, and
writing are all out of scope.

Reference: [MS-CFB] for the container and [MS-XLS] for the record stream.
"""

from __future__ import annotations

import struct

# --- OLE2 / Compound File ----------------------------------------------------
OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
HEADER_SIZE = 512

# --- BIFF8 records we read ---------------------------------------------------
BOUNDSHEET = 0x0085
SST = 0x00FC
CONTINUE = 0x003C
LABELSST = 0x00FD
LABEL = 0x0204
RK = 0x027E
MULRK = 0x00BD
NUMBER = 0x0203
FORMULA = 0x0006
STRING = 0x0207
EOF_RECORD = 0x000A


class XlsError(Exception):
    """The file is not a workbook this reader can make sense of."""


def _u16(buf, off):
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def _streams(data: bytes) -> dict:
    """Every stream in an OLE2 container, as {name: bytes}."""
    if not data.startswith(OLE_SIGNATURE):
        raise XlsError("not an OLE2 compound file")
    sector_size = 1 << _u16(data, 30)
    mini_size = 1 << _u16(data, 32)
    fat_count = _u32(data, 44)
    dir_start = _u32(data, 48)
    mini_cutoff = _u32(data, 56)
    minifat_start = _u32(data, 60)
    difat_start = _u32(data, 68)
    difat_count = _u32(data, 72)

    def sector(index):
        start = HEADER_SIZE + index * sector_size
        block = data[start:start + sector_size]
        if len(block) < sector_size:
            block += b"\0" * (sector_size - len(block))
        return block

    # The first 109 FAT sector numbers live in the header; the rest, if any,
    # follow a chain of DIFAT sectors whose last entry points at the next one.
    fat_sectors = list(struct.unpack_from("<109I", data, 76))
    nxt, left = difat_start, difat_count
    while nxt not in (ENDOFCHAIN, FREESECT) and left > 0:
        values = struct.unpack(f"<{sector_size // 4}I", sector(nxt))
        fat_sectors.extend(values[:-1])
        nxt = values[-1]
        left -= 1
    fat_sectors = [s for s in fat_sectors if s != FREESECT][:fat_count]

    fat = []
    for index in fat_sectors:
        fat.extend(struct.unpack(f"<{sector_size // 4}I", sector(index)))

    def chain(start):
        out, cur, guard = [], start, 0
        while cur not in (ENDOFCHAIN, FREESECT) and cur < len(fat) and guard <= len(fat):
            out.append(cur)
            cur = fat[cur]
            guard += 1
        return out

    def read_big(start, size=None):
        payload = b"".join(sector(s) for s in chain(start))
        return payload[:size] if size is not None else payload

    directory = read_big(dir_start)
    entries = []
    for offset in range(0, len(directory) - 127, 128):
        entry = directory[offset:offset + 128]
        name_bytes = _u16(entry, 64)
        name = entry[:max(0, name_bytes - 2)].decode("utf-16-le", "replace")
        entries.append((name, entry[66], _u32(entry, 116),
                        struct.unpack_from("<Q", entry, 120)[0]))
    if not entries:
        raise XlsError("the compound file has no directory entries")

    root = next((e for e in entries if e[1] == 5), None)
    mini_stream = read_big(root[2]) if root and root[2] != ENDOFCHAIN else b""
    minifat = []
    if minifat_start not in (ENDOFCHAIN, FREESECT):
        raw = read_big(minifat_start)
        minifat = list(struct.unpack(f"<{len(raw) // 4}I", raw))

    def read_mini(start, size):
        out, cur, guard = [], start, 0
        while cur not in (ENDOFCHAIN, FREESECT) and cur < len(minifat) and guard <= len(minifat):
            out.append(mini_stream[cur * mini_size:(cur + 1) * mini_size])
            cur = minifat[cur]
            guard += 1
        return b"".join(out)[:size]

    streams = {}
    for name, kind, start, size in entries:
        if kind != 2:  # 2 = stream, 5 = root storage
            continue
        streams[name] = read_mini(start, size) if size < mini_cutoff else read_big(start, size)
    return streams


# --- BIFF record stream ------------------------------------------------------

def records(stream: bytes) -> list:
    """[(offset, record id, payload)] over a BIFF record stream."""
    out, pos = [], 0
    while pos + 4 <= len(stream):
        rid, length = struct.unpack_from("<HH", stream, pos)
        out.append((pos, rid, stream[pos + 4:pos + 4 + length]))
        pos += 4 + length
    return out


def rk_value(encoded: int) -> float:
    """Decode an RK number: a float64 with its low 34 bits dropped, or an
    int30, either optionally divided by 100."""
    body = encoded & 0xFFFFFFFC
    if encoded & 0x02:
        number = float(struct.unpack("<i", struct.pack("<I", body))[0] >> 2)
    else:
        number = struct.unpack("<d", struct.pack("<II", 0, body))[0]
    return number / 100 if encoded & 0x01 else number


def _unicode_string(buf, offset, length, wide):
    if wide:
        return buf[offset:offset + length * 2].decode("utf-16-le", "replace")
    return buf[offset:offset + length].decode("cp1252", "replace")


def parse_sst(chunks: list) -> list:
    """The shared-string table, whose strings may span CONTINUE records.

    `chunks[0]` is the SST payload and the rest are the CONTINUE payloads that
    follow it. A string split across a record boundary starts its remainder
    with a fresh option byte, which is the part of this format that most
    repays being written out explicitly.
    """
    if not chunks:
        return []
    unique = _u32(chunks[0], 4)
    strings, index, offset = [], 0, 8

    def advance_past_empty():
        nonlocal index, offset
        while index < len(chunks) and offset >= len(chunks[index]):
            index += 1
            offset = 0

    while len(strings) < unique:
        advance_past_empty()
        if index >= len(chunks):
            break
        buf = chunks[index]
        if offset + 3 > len(buf):
            break
        char_count, options = struct.unpack_from("<HB", buf, offset)
        offset += 3
        run_count = extra_bytes = 0
        if options & 0x08:  # rich text
            run_count = _u16(chunks[index], offset)
            offset += 2
        if options & 0x04:  # Far East extension
            extra_bytes = struct.unpack_from("<i", chunks[index], offset)[0]
            offset += 4
        wide = options & 0x01
        pieces, remaining = [], char_count
        while remaining > 0:
            buf = chunks[index]
            available = len(buf) - offset
            take = min(remaining, available // 2 if wide else available)
            if take > 0:
                pieces.append(_unicode_string(buf, offset, take, wide))
                offset += take * 2 if wide else take
                remaining -= take
            if remaining > 0:
                index += 1
                if index >= len(chunks):
                    break
                wide = chunks[index][0] & 0x01  # fresh option byte after the split
                offset = 1
        strings.append("".join(pieces))
        for skip in (run_count * 4, extra_bytes):
            while skip > 0:
                advance_past_empty()
                if index >= len(chunks):
                    break
                step = min(skip, len(chunks[index]) - offset)
                offset += step
                skip -= step
    return strings


def read_workbook(path) -> dict:
    """Read a legacy `.xls` file into {sheet name: {(row, column): value}}.

    Values are `str` or `float`. Empty and unsupported cells are simply absent
    from the mapping, so a caller reads with `.get(...)` and treats a missing
    cell as blank.
    """
    with open(path, "rb") as handle:
        data = handle.read()
    streams = _streams(data)
    stream = streams.get("Workbook") or streams.get("Book")
    if stream is None:
        raise XlsError("no Workbook stream: not an Excel 97-2003 file")

    parsed = records(stream)

    sheets = []
    for _, rid, payload in parsed:
        if rid != BOUNDSHEET or len(payload) < 8:
            continue
        position = _u32(payload, 0)
        count, options = payload[6], payload[7]
        sheets.append((_unicode_string(payload, 8, count, options & 0x01), position))

    shared = []
    for i, (_, rid, payload) in enumerate(parsed):
        if rid != SST:
            continue
        chunks = [payload]
        for _, following, next_payload in parsed[i + 1:]:
            if following != CONTINUE:
                break
            chunks.append(next_payload)
        shared = parse_sst(chunks)
        break

    by_offset = {offset: i for i, (offset, _, _) in enumerate(parsed)}

    def cells_from(position):
        start = by_offset.get(position)
        if start is None:
            return {}
        cells, pending_formula = {}, None
        for _, rid, payload in parsed[start:]:
            if rid == EOF_RECORD:
                break
            if rid == LABELSST and len(payload) >= 10:
                row, column, _, index = struct.unpack_from("<HHHI", payload, 0)
                cells[(row, column)] = shared[index] if index < len(shared) else ""
            elif rid == LABEL and len(payload) >= 9:
                row, column = struct.unpack_from("<HH", payload, 0)
                count, options = _u16(payload, 6), payload[8]
                cells[(row, column)] = _unicode_string(payload, 9, count, options & 0x01)
            elif rid == NUMBER and len(payload) >= 14:
                row, column = struct.unpack_from("<HH", payload, 0)
                cells[(row, column)] = struct.unpack_from("<d", payload, 6)[0]
            elif rid == RK and len(payload) >= 10:
                row, column = struct.unpack_from("<HH", payload, 0)
                cells[(row, column)] = rk_value(_u32(payload, 6))
            elif rid == MULRK and len(payload) >= 6:
                row, first = struct.unpack_from("<HH", payload, 0)
                last = _u16(payload, len(payload) - 2)
                for step, column in enumerate(range(first, last + 1)):
                    at = 4 + step * 6 + 2
                    if at + 4 <= len(payload) - 2:
                        cells[(row, column)] = rk_value(_u32(payload, at))
            elif rid == FORMULA and len(payload) >= 14:
                row, column = struct.unpack_from("<HH", payload, 0)
                result = payload[6:14]
                if result[6:8] == b"\xff\xff":
                    # A cached string, boolean or error. Only a string is
                    # useful here, and it arrives in the next STRING record.
                    pending_formula = (row, column) if result[0] == 0 else None
                else:
                    cells[(row, column)] = struct.unpack("<d", result)[0]
            elif rid == STRING and pending_formula is not None and len(payload) >= 3:
                count, options = _u16(payload, 0), payload[2]
                cells[pending_formula] = _unicode_string(payload, 3, count, options & 0x01)
                pending_formula = None
        return cells

    return {name: cells_from(position) for name, position in sheets}


# --- selftest ----------------------------------------------------------------

def _biff(rid: int, payload: bytes) -> bytes:
    return struct.pack("<HH", rid, len(payload)) + payload


def _synthetic_xls() -> bytes:
    """Build the smallest OLE2 workbook that exercises the whole read path.

    Written rather than checked in as a fixture, so the selftest stays
    data-free and the container layout it depends on is visible.
    """
    sheet_name = "tab 4"
    # Two shared strings, the second deliberately long enough to be split
    # across a CONTINUE record so parse_sst's boundary handling is exercised.
    long_label = "Rondônia " + "x" * 300
    shared = [sheet_name, long_label]

    def sst_string(text):
        return struct.pack("<HB", len(text), 0x01) + text.encode("utf-16-le")

    blob = struct.pack("<II", len(shared), len(shared)) + b"".join(sst_string(s) for s in shared)
    first, rest = blob[:120], blob[120:]
    # A CONTINUE resumes mid-string, so it must carry a fresh option byte. The
    # split is placed on an even byte boundary of the wide string's characters.
    sst_records = _biff(SST, first) + _biff(CONTINUE, b"\x01" + rest)

    globals_substream = (
        _biff(0x0809, struct.pack("<HH", 0x0600, 0x0005))
        + _biff(BOUNDSHEET, struct.pack("<IHBB", 0, 0, len(sheet_name), 0x00)
                + sheet_name.encode("cp1252"))
        + sst_records
        + _biff(EOF_RECORD, b"")
    )
    sheet_substream = (
        _biff(0x0809, struct.pack("<HH", 0x0600, 0x0010))
        + _biff(LABELSST, struct.pack("<HHHI", 0, 0, 0, 1))          # the long string
        + _biff(LABEL, struct.pack("<HHHHB", 1, 0, 0, 4, 0x00) + b"Acre")
        + _biff(NUMBER, struct.pack("<HHH", 1, 1, 0) + struct.pack("<d", 5.2))
        + _biff(RK, struct.pack("<HHH", 2, 1, 0) + struct.pack("<I", (65654 << 2) | 0x02))
        + _biff(MULRK, struct.pack("<HH", 3, 1)
                + struct.pack("<HI", 0, (100 << 2) | 0x02)
                + struct.pack("<HI", 0, (25000 << 2) | 0x02)
                + struct.pack("<H", 2))
        + _biff(EOF_RECORD, b"")
    )
    # BOUNDSHEET carries the absolute offset of its sheet's BOF.
    position = len(globals_substream)
    globals_substream = globals_substream.replace(
        struct.pack("<IHBB", 0, 0, len(sheet_name), 0x00),
        struct.pack("<IHBB", position, 0, len(sheet_name), 0x00), 1)
    workbook = globals_substream + sheet_substream
    # Keep the stream above the mini-stream cutoff so it is stored in ordinary
    # sectors, which is the only storage path this reader needs for a Caderno.
    workbook += b"\0" * max(0, 4096 - len(workbook))

    sector_size, cutoff = 512, 4096
    data_sectors = (len(workbook) + sector_size - 1) // sector_size
    padded = workbook + b"\0" * (data_sectors * sector_size - len(workbook))

    header = bytearray(b"\0" * HEADER_SIZE)
    header[0:8] = OLE_SIGNATURE
    struct.pack_into("<H", header, 24, 0x003E)   # minor version
    struct.pack_into("<H", header, 26, 0x0003)   # major version
    struct.pack_into("<H", header, 28, 0xFFFE)   # little endian
    struct.pack_into("<H", header, 30, 9)        # 512-byte sectors
    struct.pack_into("<H", header, 32, 6)        # 64-byte mini sectors
    struct.pack_into("<I", header, 44, 1)        # one FAT sector
    struct.pack_into("<I", header, 48, 1)        # directory starts at sector 1
    struct.pack_into("<I", header, 56, cutoff)
    struct.pack_into("<I", header, 60, ENDOFCHAIN)  # no mini FAT
    struct.pack_into("<I", header, 64, 0)
    struct.pack_into("<I", header, 68, ENDOFCHAIN)  # no DIFAT
    struct.pack_into("<I", header, 72, 0)
    for slot in range(109):
        struct.pack_into("<I", header, 76 + slot * 4, 0 if slot == 0 else FREESECT)

    entries_per_sector = sector_size // 4
    fat = [FREESECT] * entries_per_sector
    fat[0] = 0xFFFFFFFD          # the FAT sector itself
    fat[1] = ENDOFCHAIN          # the directory, one sector
    for i in range(data_sectors):
        fat[2 + i] = ENDOFCHAIN if i == data_sectors - 1 else 3 + i
    fat_sector = b"".join(struct.pack("<I", v) for v in fat)

    def dir_entry(name, kind, start, size):
        entry = bytearray(b"\0" * 128)
        encoded = name.encode("utf-16-le")
        entry[0:len(encoded)] = encoded
        struct.pack_into("<H", entry, 64, len(encoded) + 2)
        entry[66] = kind
        entry[67] = 1  # black, so the red-black tree is at least well formed
        struct.pack_into("<I", entry, 68, FREESECT)   # left sibling
        struct.pack_into("<I", entry, 72, FREESECT)   # right sibling
        struct.pack_into("<I", entry, 76, 1 if kind == 5 else FREESECT)  # child
        struct.pack_into("<I", entry, 116, start)
        struct.pack_into("<Q", entry, 120, size)
        return bytes(entry)

    directory = (dir_entry("Root Entry", 5, ENDOFCHAIN, 0)
                 + dir_entry("Workbook", 2, 2, len(workbook)))
    if len(directory) < sector_size:
        directory += b"\0" * (sector_size - len(directory))

    return bytes(header) + fat_sector + directory[:sector_size] + padded


def selftest() -> list:
    """Failures this reader must not have. Empty list means everything passed."""
    failures = []

    def expect(label, ok):
        if not ok:
            failures.append(label)

    # RK encodes four combinations, and all four occur in a Caderno.
    expect("RK integer", rk_value((65654 << 2) | 0x02) == 65654.0)
    expect("RK integer scaled by 100", rk_value((520 << 2) | 0x03) == 5.2)
    expect("RK negative integer",
           rk_value((struct.unpack("<I", struct.pack("<i", -42 << 2))[0] & 0xFFFFFFFC) | 0x02) == -42.0)
    packed = struct.unpack("<II", struct.pack("<d", 1234.5))[1]
    expect("RK truncated float", abs(rk_value(packed & 0xFFFFFFFC) - 1234.5) < 1e-9)

    # A record stream is length-prefixed, so a short final record must not loop.
    stream = _biff(NUMBER, b"\0" * 14) + b"\x03\x02"
    expect("records stops on a truncated tail", len(records(stream)) == 1)

    # The shared-string table, including a string split across a CONTINUE.
    text = "Rondônia"
    blob = struct.pack("<II", 1, 1) + struct.pack("<HB", len(text), 0x01) + text.encode("utf-16-le")
    expect("SST reads one wide string", parse_sst([blob]) == [text])
    split_at = 8 + 3 + 6
    expect("SST resumes across a CONTINUE",
           parse_sst([blob[:split_at], b"\x01" + blob[split_at:]]) == [text])
    narrow = struct.pack("<II", 1, 1) + struct.pack("<HB", 4, 0x00) + b"Acre"
    expect("SST reads a narrow string", parse_sst([narrow]) == ["Acre"])

    # The whole path, container included, against a workbook built here.
    try:
        import tempfile
        import os

        handle, name = tempfile.mkstemp(suffix=".xls")
        try:
            with os.fdopen(handle, "wb") as fh:
                fh.write(_synthetic_xls())
            sheets = read_workbook(name)
        finally:
            os.unlink(name)
        expect("the synthetic workbook exposes its sheet", list(sheets) == ["tab 4"])
        cells = sheets.get("tab 4", {})
        expect("a long LABELSST string round-trips",
               str(cells.get((0, 0), "")).startswith("Rondônia "))
        expect("a long LABELSST string is not truncated", len(str(cells.get((0, 0), ""))) == 309)
        expect("an inline LABEL round-trips", cells.get((1, 0)) == "Acre")
        expect("a NUMBER round-trips", cells.get((1, 1)) == 5.2)
        expect("an RK round-trips", cells.get((2, 1)) == 65654.0)
        expect("a MULRK spreads across its columns",
               cells.get((3, 1)) == 100.0 and cells.get((3, 2)) == 25000.0)
    except Exception as exc:  # a broken reader must not take the harness down
        failures.append(f"synthetic workbook round-trip raised {exc!r}")

    try:
        _streams(b"not a workbook")
    except XlsError:
        pass
    except Exception as exc:
        failures.append(f"a non-workbook raised {type(exc).__name__}, not XlsError")
    else:
        failures.append("a non-workbook was accepted")

    return failures

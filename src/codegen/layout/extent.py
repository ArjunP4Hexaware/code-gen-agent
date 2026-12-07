"""A worksheet's REAL used range (M11 item 11).

A sheet may carry a styled but EMPTY cell a million rows down (Excel keeps
formatting a user dragged to the bottom). openpyxl then reports
``max_row = 1,048,538`` — and every ``iter_rows`` over the sheet, in normal
mode, CREATES a cell object for every row up to it: 34 columns x a million
rows. That, not the data, is what ran the v0.6.2 parser past its budget on a
sheet holding 336 real rows (SHAPES_ROUND2 §3).

So documents are loaded through :func:`load_document`, which drops each
worksheet's dead tail right after the load — EMPTY cells only (styled, no
value) more than ``stop_after`` rows (config ``extractor.used_range_empty_rows``)
below the data (the exact cut: :func:`trim_worksheet`). openpyxl derives
``max_row`` from the cells it holds, so every scan downstream is bounded
without a change at the call site.

A cell WITH a value is never dropped: rows with values far below a long run
of empty rows are kept and read (the sheet is then slower to scan, never
incomplete), and ``TrimReport`` counts them.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path


@dataclass
class TrimReport:
    """Per sheet: (declared max_row, used max_row, valued rows found below a
    long run of empty rows — kept and read)."""

    sheets: dict[str, tuple[int, int, int]] = field(default_factory=dict)

    @property
    def trimmed(self) -> dict[str, tuple[int, int, int]]:
        return {name: v for name, v in self.sheets.items() if v[0] != v[1]}

    def notes(self) -> list[str]:
        out = []
        for name, (declared, used, beyond) in self.trimmed.items():
            note = (f"sheet {name!r}: used range {used} row(s) (the sheet reached row "
                    f"{declared:,}, formatting only)")
            if beyond:
                note += (f"; {beyond} row(s) with values lie below a run of empty rows — "
                         "kept and read")
            out.append(note)
        return out


def used_max_row(valued_rows: list[int], stop_after: int) -> tuple[int, int]:
    """(last row before the first gap of >= ``stop_after`` empty rows, the
    number of valued rows beyond it). ``valued_rows`` sorted ascending."""
    if not valued_rows:
        return 0, 0
    last = valued_rows[0]
    for index, row in enumerate(valued_rows[1:], start=1):
        if stop_after > 0 and row - last - 1 >= stop_after:
            return last, len(valued_rows) - index
        last = row
    return last, 0


def trim_worksheet(ws, stop_after: int) -> tuple[int, int, int]:
    """Drop the empty cells of the dead tail. (declared, used, beyond).

    The cut is the EARLIER of two bounds — the last held cell (valued or only
    styled) before the first gap of ``stop_after`` rows holding no cell at
    all, and ``stop_after`` rows past the last VALUED row — but never above
    the last valued row: no cell with a value is ever dropped. The first
    bound keeps a normal sheet's trailing formatted rows, so a clean sheet
    and a copy of it with one styled cell a million rows down trim to the
    SAME max_row (fingerprint input); the second bounds a sheet whose
    formatting was dragged down row after row without a gap."""
    cells = getattr(ws, "_cells", None)
    if cells is None:                                    # a read-only sheet: nothing held
        return ws.max_row or 0, ws.max_row or 0, 0
    declared = ws.max_row or 0
    if stop_after <= 0 or not cells:
        return declared, declared, 0
    valued = sorted({row for (row, _col), cell in cells.items()
                     if cell.value is not None and cell.value != ""})
    used, beyond = used_max_row(valued, stop_after)
    held, _ = used_max_row(sorted({row for (row, _col) in cells}), stop_after)
    last_valued = valued[-1] if valued else 0
    # Never above the last valued row: values below a long gap are KEPT.
    cut = max(min(held, used + stop_after), last_valued)
    # Only a sheet whose cells run past the cut loses anything: a sheet with a
    # few formatted empty rows keeps its exact max_row, so no cached layout
    # profile is invalidated. A sheet holding NO value is cut at its held
    # cells or ``stop_after``, whichever is first.
    if cut < declared:
        for key in [k for k in cells if k[0] > cut]:
            del cells[key]
        dims = getattr(ws, "row_dimensions", None)
        if dims is not None:
            for row in [r for r in list(dims) if isinstance(r, int) and r > cut]:
                del dims[row]
        merged = getattr(ws, "merged_cells", None)
        if merged is not None:                           # a merge wholly in the dead tail
            for rng in [r for r in merged.ranges if r.min_row > cut]:
                merged.remove(rng)
    return declared, (ws.max_row or 0), beyond


def trim_workbook(workbook, stop_after: int) -> TrimReport:
    report = TrimReport()
    for ws in workbook.worksheets:
        report.sheets[ws.title] = trim_worksheet(ws, stop_after)
    return report


# post239 (2026-12-07): the dead tail is cut from the sheet XML BEFORE openpyxl reads it -
# a million formatted empty rows cost ~27 s to build and are then deleted by the trim. Cut
# only rows the trim always deletes: the trim's cut never passes (last valued row +
# stop_after), and a row past (last valued + 2 x stop_after) cannot move it (its `held`
# bound is then above `used + stop_after`, see trim_worksheet). The LAST row holding a
# cell is kept, after a gap of at least stop_after rows, so `declared` (the sheet's
# max_row, in the trim report and its notes) is what a full load reports; the trim then
# deletes that row as before. Anything unexpected in a sheet's XML (a prefixed namespace,
# a row without an `r`, rows out of order) = the sheet is passed through whole.
_ROW = re.compile(rb"<row\b([^>]*?)(?:/>|>(.*?)</row>)", re.S)
_ROW_TAG = re.compile(rb"<row[\s/>]")
_ROW_NUMBER = re.compile(rb'\br="(\d+)"')
_VALUE_TAGS = (b"<v", b"<is", b"<f")       # any of them = a valued row (conservative)


def _sheet_without_dead_rows(xml: bytes, stop_after: int) -> bytes | None:
    """The sheet XML with its dead rows cut, or None to leave it as it is."""
    if b"<sheetData" not in xml:
        return None
    rows = list(_ROW.finditer(xml))
    if not rows or len(rows) != len(_ROW_TAG.findall(xml)):
        return None
    numbers = []
    last_valued = last_cell = 0
    last_cell_match = None
    for match in rows:
        number = _ROW_NUMBER.search(match.group(1))
        if number is None:
            return None
        n = int(number.group(1))
        if numbers and n <= numbers[-1]:
            return None
        numbers.append(n)
        body = match.group(2) or b""
        if any(tag in body for tag in _VALUE_TAGS):
            last_valued = n
        if b"<c" in body:
            last_cell, last_cell_match = n, match
    keep_to = last_valued + 2 * stop_after
    if last_cell_match is None or last_cell < keep_to + stop_after + 1:
        return None
    first_cut = next(i for i, n in enumerate(numbers) if n > keep_to)
    return (xml[:rows[first_cut].start()] + last_cell_match.group(0)
            + xml[rows[-1].end():])


def without_dead_rows(data: bytes, stop_after: int) -> bytes:
    """The .xlsx bytes with each worksheet's dead rows cut (see above); the file as it is
    when nothing is cut or it is no zip openpyxl would read the same way."""
    if stop_after <= 0:
        return data
    try:
        source = zipfile.ZipFile(BytesIO(data))
        changed = {}
        for info in source.infolist():
            name = info.filename
            if name.startswith("xl/worksheets/") and name.endswith(".xml"):
                cut = _sheet_without_dead_rows(source.read(info), stop_after)
                if cut is not None:
                    changed[name] = cut
    except (zipfile.BadZipFile, OSError, ValueError):
        return data
    if not changed:
        return data
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as target:
        for info in source.infolist():
            target.writestr(info, changed.get(info.filename) or source.read(info),
                            compress_type=info.compress_type)
    return out.getvalue()


# post238 (2026-12-07): a run's layout step opened the same STTM up to 9 times, and a
# sheet formatted a million rows down costs openpyxl ~27 s a load BEFORE the trim (pair 3:
# 142 s a run). The trimmed workbook is kept per (path, content, stop_after) and every
# caller gets its own copy, unpickled from the bytes kept (0.03 s; identical cells, styles,
# merges and trim report), so no caller can change what the next one reads. NEVER
# copy.deepcopy: it empties openpyxl's style lists (every cell.font -> IndexError). A few
# entries only: a run reads 2-3 files.
_CACHE_SIZE = 4
_document_cache: dict[tuple[str, str, int], bytes] = {}


def load_document(path: Path, stop_after: int):
    """``load_workbook(path, data_only=True)`` trimmed to the used range —
    the ONE way a document workbook is opened for discovery and extraction.
    Loaded once per (path, content, stop_after) per process, a fresh copy each call."""
    import hashlib
    import pickle

    from openpyxl import load_workbook

    data = Path(path).read_bytes()
    key = (str(path), hashlib.sha256(data).hexdigest(), stop_after)
    if key not in _document_cache:
        workbook = load_workbook(BytesIO(without_dead_rows(data, stop_after)), data_only=True)
        workbook.trim_report = trim_workbook(workbook, stop_after)   # type: ignore[attr-defined]
        while len(_document_cache) >= _CACHE_SIZE:
            _document_cache.pop(next(iter(_document_cache)))
        _document_cache[key] = pickle.dumps(workbook, protocol=pickle.HIGHEST_PROTOCOL)
    return pickle.loads(_document_cache[key])  # noqa: S301 - bytes this process pickled

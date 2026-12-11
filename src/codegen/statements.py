"""Statements: every document read into one shape, with no field knowledge.

READER_GENERALIZATION Phase 1 (docs/acfc/READER_GENERALIZATION.md §3 Steps A + scopes).
A statement is (scope, label path, value text, grammar, coordinates). The grammars are
generic - a label | value row, a column under its header (and band), `label: value`
lines, a heading line and the lines under it, `<bracketed>` tokens, one line of a list -
and each one is applied to every cell. No grammar knows a field: deciding which
statement states which field is Phase 2's job (config vocabulary + one binding + one
conflict policy).

Nothing on the run path imports this module: it changes no output. Its only users are
the measuring tool (`tools/check/statements.py`: dump, coverage of today's reader) and
the corpus test. Statements carry document text, so they stay in memory or in a scratch
dir, never in a report or the repo.
"""
from __future__ import annotations

import io
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

# a label: a short single line that is not itself a number or a path
_LABEL_MAX = 80
_LINE_LABEL = re.compile(r"^\s*(?P<label>[^:\n]{1,80}?)\s*:-?\s*(?P<value>.*?)\s*$")
_TOKEN = re.compile(r"<([^<>\n]{1,200})>")
_REQUIREMENT = re.compile(r"^\s*solution\s+requirement\b", re.IGNORECASE)
_IDENTIFIER = re.compile(r"[A-Za-z][\w*.]*_[\w*.]+")
_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*$", re.IGNORECASE)   # abfss://, https://


@dataclass(frozen=True)
class Scope:
    """Where a fact may apply: the document, a table, a requirement table, a sheet."""
    id: str                                   # "document", "table[3]", "sheet[1]"
    kind: str                                 # document | table | requirement | sheet
    evidence: tuple[str, ...] = ()            # identity evidence (names it mentions)


@dataclass(frozen=True)
class Statement:
    scope: str
    path: tuple[str, ...]                     # label path, outermost first
    value: str
    grammar: str                 # cell | line | block | token | list | scope (a sheet's name)
    coord: tuple[int, ...]                    # (table, row, col[, line]) / (sheet, row, col)


def _clean(text: object) -> str:
    return "" if text is None else str(text).strip()


def _is_label(text: str) -> bool:
    """A cell that can label the cells after it: one short line, not a number."""
    return (bool(text) and "\n" not in text and len(text) <= _LABEL_MAX
            and not re.fullmatch(r"[\d\s.,:/-]+", text))


def _line_label(line: str) -> tuple[str, str] | None:
    """`label: value` (or `label :- value`); never a URI scheme (`abfss://...`)."""
    m = _LINE_LABEL.match(line)
    if m is None:
        return None
    label, value = m.group("label").strip(), m.group("value")
    if not label or (_SCHEME.fullmatch(label) and value.startswith("//")):
        return None
    return label, value


def cell_statements(text: str, base: tuple[str, ...], scope: str,
                    coord: tuple[int, ...]) -> Iterator[Statement]:
    """Every grammar on one cell: the whole cell, its lines (list), its `label: value`
    lines, the lines under a heading line (a label with no value: the lines after it,
    the first one first - post84's path on the next line; `label: value` lines under it
    nest one level - post196's Load Type > STG), and `<tokens>`."""
    text = _clean(text)
    if not text:
        return
    yield Statement(scope, base, text, "cell", coord)
    lines = [ln.strip() for ln in text.splitlines()]
    filled = [(i, ln) for i, ln in enumerate(lines) if ln]
    if len(filled) > 1:
        for n, (i, ln) in enumerate(filled):
            yield Statement(scope, (*base, f"[{n}]"), ln, "list", (*coord, i))
    heading: str | None = None
    for i, ln in filled:
        pair = _line_label(ln)
        if pair is not None and pair[1]:
            label, value = pair
            yield Statement(scope, (*base, label), value, "line", (*coord, i))
            if heading is not None:
                yield Statement(scope, (*base, heading, label), value, "block", (*coord, i))
            continue
        if pair is not None:     # a label with no value: a heading over the lines after it
            heading = pair[0]
            continue
        if heading is not None:
            yield Statement(scope, (*base, heading), ln, "block", (*coord, i))
    for m in _TOKEN.finditer(text):
        yield Statement(scope, (*base, "<>"), m.group(1).strip(), "token", coord)


# ------------------------------------------------------------------ .docx


def _table_scope(t: int, rows: list[list[str]]) -> Scope:
    first = next((_clean(c) for row in rows for c in row if _clean(c)), "")
    kind = "requirement" if _REQUIREMENT.match(first) else "table"
    names = []
    for row in rows:
        cells = [_clean(c) for c in row]
        if kind == "requirement" and len(cells) > 1 and cells[0].lower() == "name":
            names.append(cells[1])
        names += _IDENTIFIER.findall(" ".join(cells))
    return Scope(f"table[{t}]", kind, tuple(dict.fromkeys(n for n in names if n)))


def _rows_statements(rows: list[list[str]], scope: str, coord: tuple[int, ...],
                     base: tuple[str, ...] = (), nested: dict | None = None,
                     ) -> Iterator[Statement]:
    """A table's grammars: each row as label | values (the first filled cell labels the
    rest; a short cell between labels the cell after it, one level down), each column
    under its header cell (row 0), and every cell's own grammars."""
    header = [_clean(c) for c in rows[0]] if rows else []
    for r, row in enumerate(rows):
        cells = [_clean(c) for c in row]
        filled = [c for c, text in enumerate(cells) if text]
        label = cells[filled[0]] if filled and _is_label(cells[filled[0]]) else None
        for c, text in enumerate(cells):
            if not text:
                continue
            where = (*coord, r, c)
            if label is not None and c > filled[0]:
                yield from cell_statements(text, (*base, label), scope, where)
                prev = filled[filled.index(c) - 1]
                if prev > filled[0] and _is_label(cells[prev]):    # label | sub-label | value
                    yield from cell_statements(text, (*base, label, cells[prev]), scope, where)
            if r > 0 and c < len(header) and _is_label(header[c]) and header[c] != text:
                yield from cell_statements(text, (*base, header[c]), scope, where)
            if label is None or c == filled[0]:
                yield from cell_statements(text, base, scope, where)
            inner = (nested or {}).get((coord[0], r, c)) if nested is not None else None
            if inner:
                inner_base = (*base, label) if label is not None and c > filled[0] else base
                yield from _rows_statements(inner, scope, (*coord, r, c), inner_base)


def docx_statements(content) -> tuple[list[Scope], list[Statement]]:
    """A `codegen.extract.frd_docx.DocxContent` -> (scopes, statements)."""
    scopes = [Scope("document", "document")]
    out: list[Statement] = []
    for i, (_next_table, text) in enumerate(content.paragraphs):
        out.extend(cell_statements(text, (), "document", (-1, i, 0)))
    for t, rows in enumerate(content.tables):
        scope = _table_scope(t, rows)
        scopes.append(scope)
        out.extend(_rows_statements(rows, scope.id, (t,), nested=content.nested))
    return scopes, _unique(out)


def frd_statements(path: Path) -> tuple[list[Scope], list[Statement]]:
    from codegen.extract.frd_docx import read_docx

    return docx_statements(read_docx(Path(path), prose_ok=True))


# ------------------------------------------------------------------ .xlsx


def _band_labels(row: list[str], width: int) -> list[str | None]:
    """A band row (few labels over many columns): each label forward-filled."""
    out, current = [], None
    for c in range(width):
        text = row[c] if c < len(row) else ""
        current = text or current
        out.append(current)
    return out


def sheet_statements(rows: list[list[object]], s: int, scope: str) -> Iterator[Statement]:
    """One sheet: label | value rows (first filled cell + the next, wherever the row
    starts - post229's shape), a column under its header (the first row with 3+ filled
    cells, its band the sparse row above it) - and every cell's own grammars."""
    texts = [[_clean(c) for c in row] for row in rows]
    header_index = next((r for r, row in enumerate(texts)
                         if sum(1 for c in row if c) >= 3), None)
    header = texts[header_index] if header_index is not None else []
    band: list[str | None] = [None] * len(header)
    if header_index:
        above = texts[header_index - 1]
        if 1 <= sum(1 for c in above if c) < sum(1 for c in header if c):
            band = _band_labels(above, len(header))
    for r, row in enumerate(texts):
        filled = [c for c, text in enumerate(row) if text]
        for c, text in enumerate(row):
            if not text:
                continue
            where = (s, r, c)
            yield from cell_statements(text, (), scope, where)
            if (filled and c == filled[0] + 1 and len(filled) <= 3
                    and _is_label(row[filled[0]]) and filled[1] == c):
                yield from cell_statements(text, (row[filled[0]],), scope, where)
            if header_index is not None and r > header_index and c < len(header) \
                    and header[c] and header[c] != text:
                path = (band[c], header[c]) if band[c] else (header[c],)
                yield from cell_statements(text, path, scope, where)


def sttm_statements(path: Path) -> tuple[list[Scope], list[Statement]]:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(Path(path).read_bytes()), read_only=True, data_only=True)
    scopes: list[Scope] = []
    out: list[Statement] = []
    try:
        for s, ws in enumerate(wb.worksheets):
            scope = Scope(f"sheet[{s}]", "sheet", (ws.title,))
            scopes.append(scope)
            out.append(Statement(scope.id, ("<sheet>",), ws.title, "scope", (s,)))
            rows = [list(row) for row in ws.iter_rows(values_only=True)]
            out.extend(sheet_statements(rows, s, scope.id))
    finally:
        wb.close()
    return scopes, _unique(out)


# ------------------------------------------------------------------ helpers


def _unique(statements: Iterable[Statement]) -> list[Statement]:
    return list(dict.fromkeys(statements))


def norm(value: object) -> str:
    """The comparison form of a value: case-folded, whitespace runs collapsed."""
    return re.sub(r"\s+", " ", str(value)).strip().casefold()


__all__ = ["Scope", "Statement", "cell_statements", "docx_statements", "frd_statements",
           "norm", "sheet_statements", "sttm_statements"]

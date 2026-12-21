"""The LOAD DRAFT of an EDH / BSL STTM read with no FRD (post268, ``codegen edh-ddl``).

Soham, 2026-12-21: "fill from the STTM, leave whatever we couldn't find blank". Per
target table the SOURCE QUERY only, as a reviewed draft for the data engineer:

- each target column ``<source table>.<source column> AS <column>`` when its rows state
  exactly ONE source column that is a name; otherwise an ``/* OPEN: ... */`` marker
  ("No mapping", no source stated, several sources, a cell that is no column name) -
  never NULL, a literal or any other value the STTM does not state;
- ``FROM`` the first stated source table; every further one an ``-- OPEN JOIN`` line
  (how it combines - a join, a union - is not stated: the criteria text, quoted above
  the query, is what the engineer reads to write it);
- how the query loads the target (MERGE and its keys, INSERT, overwrite), the SCD2
  handling of the columns the SCD2 column marks, surrogate keys and filters: OPEN lines.

Document text only ever sits in a ``--`` line (``comment1``: one line, it cannot end the
comment); an ``/* OPEN */`` marker holds this module's own words only. The draft is not
runnable until every OPEN is filled - the banner says so. Byte-stable: no timestamp, no
version. Nothing here reaches the DDL, and the DDL's held-back rule does not apply: a
draft is written for every table (a held table's target reads OPEN where it is open).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from codegen.config import EdhSttmLoadConfig
from codegen.contracts.gold import GoldFeed
from codegen.emit.comment_text import comment1
from codegen.layouts.edh_sttm import DIGIT_FIRST_RE, IDENTIFIER_RE, EdhSttmRead

KINDS = ("one source", "no mapping", "no source", "several sources", "not a name")


@dataclass
class EdhLoad:
    text: str
    columns: dict[str, int] = field(default_factory=dict)   # kind -> count
    tables: int = 0
    straight: int = 0          # one source table, no criteria, every column one source
    open_lines: int = 0


def _norm(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _text(value) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def _ident(part: str) -> str | None:
    if IDENTIFIER_RE.match(part):
        return part
    if DIGIT_FIRST_RE.match(part):
        return f"`{part}`"
    return None


def _table_ref(cell: str) -> str | None:
    """A source table cell as a 1-3 part name, else None (a list, prose, a path)."""
    parts = cell.split(".")
    if len(parts) > 3:
        return None
    refs = [_ident(p.strip()) if p == p.strip() else None for p in parts]
    return ".".join(refs) if all(refs) else None


def _no_mapping(cell: str | None, cfg: EdhSttmLoadConfig) -> bool:
    text = _norm(cell)
    return bool(text) and any(text.startswith(_norm(w)) for w in cfg.no_mapping_words)


def _target(feed: GoldFeed) -> str:
    t = feed.target
    return ".".join(comment1(v) if v else "<OPEN>" for v in
                    (t.catalog, t.schema_name, t.table))


def _table_draft(feed: GoldFeed, table, cfg: EdhSttmLoadConfig, out: EdhLoad,
                 blank: set[str]) -> str:
    def src(cells: dict, role: str) -> str | None:
        """A source cell as stated; a "states nothing" word (extractor.blank_words: NA,
        N/A, none ...) is no source - never a table or column named NA."""
        text = _text(cells.get(role))
        return None if text is None or _norm(text) in blank else text

    groups: dict[str, list[dict]] = {}
    for _r, cells in table.rows:
        groups.setdefault((_text(cells.get("target_column")) or "").lower(), []).append(cells)
    sources: list[str] = []                       # stated source tables, row order
    for _r, cells in table.rows:
        cell = src(cells, "source_table")
        if cell and not _no_mapping(cell, cfg) and cell not in sources:
            sources.append(cell)
    refs = {s: _table_ref(s) for s in sources}
    usable = [s for s in sources if refs[s]]
    # a column is qualified by its table's last part; two tables sharing it = OPEN
    last = [refs[s].split(".")[-1].lower() for s in usable]
    qualifier = {s: refs[s].split(".")[-1] for s in usable if last.count(
        refs[s].split(".")[-1].lower()) == 1}
    criteria = list(dict.fromkeys(c for _r, cells in table.rows
                                  if (c := _text(cells.get("criteria")))))
    marks = {_norm(m) for m in cfg.scd2_marks}
    scd2 = [col.target_attribute for col, rows in zip(feed.columns, groups.values(), strict=True)
            if any(_norm(_text(c.get("scd2"))) in marks for c in rows)]

    head = [f"-- ===== {_target(feed)} (sheets[{feed.manifest_index}], "
            f"{len(feed.columns)} column(s)) ====="]
    if feed.target.catalog is None or feed.target.schema_name is None:
        head.append("-- OPEN: the target catalog / schema is not stated (the DDL holds "
                    "this table back until it is answered)")
    head.append("-- OPEN: how this query loads the target (MERGE and its keys, INSERT, "
                "overwrite) is not stated")
    if scd2:
        head.append("-- SCD2 columns (the STTM's SCD2 column marks them): "
                    + ", ".join(comment1(c) for c in scd2))
        head.append("-- OPEN: the SCD2 handling (surrogate key, effective / end dates, "
                    "current flag) is not stated")
    if criteria:
        head.append("-- Data selection criteria, as the STTM states them:")
        head += [f"--   {comment1(c)}" for c in criteria]
    if any(not refs[s] for s in sources):
        head.append("-- OPEN: a source table cell is no table name - read it: "
                    + " | ".join(comment1(s) for s in sources if not refs[s]))

    body: list[str] = []
    notes: list[str] = []
    straight = len(sources) == 1 and bool(usable) and not criteria
    for col, rows in zip(feed.columns, groups.values(), strict=True):
        target = _ident(col.target_attribute)
        alias = target or "/* OPEN: the column name is no SQL identifier */"
        if target is None:
            notes.append(f"--   {comment1(col.target_attribute)}: the target column name "
                         "is no SQL identifier")
        pairs = list(dict.fromkeys(
            (src(c, "source_table"), src(c, "source_column")) for c in rows))
        stated = [(t, s) for t, s in pairs
                  if (t or s) and not _no_mapping(t, cfg) and not _no_mapping(s, cfg)]
        if not stated:
            kind = "no mapping" if any(_no_mapping(t, cfg) or _no_mapping(s, cfg)
                                       for t, s in pairs) else "no source"
            expr = ("/* OPEN: the STTM says No mapping */" if kind == "no mapping"
                    else "/* OPEN: no source stated */")
        elif len(stated) > 1:
            kind = "several sources"
            expr = f"/* OPEN: {len(stated)} sources - which / how combined is not stated */"
            notes.append(f"--   {comment1(col.target_attribute)}: "
                         + " | ".join(comment1(f"{t or ''}.{s or ''}") for t, s in stated))
        else:
            t, s = stated[0]
            src_col = _ident(s) if s else None
            qual = qualifier.get(t) if t else (
                qualifier.get(usable[0]) if len(usable) == 1 else None)
            if src_col and qual:
                kind, expr = "one source", f"{qual}.{src_col}"
            elif s is None:
                kind, expr = "no source", "/* OPEN: no source column stated */"
            else:
                kind = "not a name"
                expr = "/* OPEN: the source cell is no column name - see the note */"
                notes.append(f"--   {comment1(col.target_attribute)}: "
                             + comment1(f"{t or ''} / {s or ''}"))
        out.columns[kind] = out.columns.get(kind, 0) + 1
        straight = straight and kind == "one source"
        body.append(f"  {expr} AS {alias}")
    if notes:
        head.append("-- Columns to read (the source cells as stated):")
        head += notes

    if usable:
        frm = [f"FROM {refs[usable[0]]}"]
        frm += [f"-- OPEN JOIN: {refs[s]} - how it combines with {refs[usable[0]]} (a "
                "join, a union) is not stated; see the criteria above" for s in usable[1:]]
        if len(qualifier) < len(usable):
            frm.append("-- OPEN: two source tables share a table name - their columns are "
                       "left OPEN")
    else:
        frm = ["FROM /* OPEN: no source table stated */"]
    if criteria:
        frm.append("-- OPEN WHERE: the filter the criteria above state")
    if straight:
        out.straight += 1
    out.tables += 1
    lines = head + ["SELECT", ",\n".join(body) or "  /* OPEN: no columns */"] + frm
    # the terminator never sits inside a trailing -- comment
    end = "\n;\n" if lines[-1].startswith("--") else ";\n"
    text = "\n".join(lines) + end
    out.open_lines += text.count("OPEN")
    return text


def render_load(read: EdhSttmRead, cfg: EdhSttmLoadConfig, *, workbook: str,
                sha256: str, blank_words: list[str] | tuple[str, ...] = ()) -> EdhLoad:
    """``blank_words``: the config's one "states nothing" table (``extractor
    .blank_words``) - a source cell holding one is no source."""
    out = EdhLoad(text="")
    blank = {_norm(w) for w in blank_words}
    parts = [_table_draft(feed, table, cfg, out, blank)
             for feed, table in zip(read.contract.feeds, read.tables, strict=True)]
    head = [
        "-- GENERATED by codegen-data-engineer-agent — DO NOT EDIT BY HAND.",
        "-- LOAD DRAFT from the STTM alone (no FRD): codegen edh-ddl.",
        f"-- STTM {comment1(workbook)} sha256 {sha256}",
        "-- A DRAFT for review, NOT RUNNABLE until every OPEN below is filled: each column",
        "-- is its one stated source column; everything the STTM does not state (how the",
        "-- query loads the target, joins, filters, SCD2, keys) is marked OPEN.",
        "",
    ]
    out.text = "\n".join(head) + "\n" + "\n".join(parts)
    return out


def log_section(load: EdhLoad, name: str) -> str:
    kinds = ", ".join(f"{load.columns.get(k, 0)} {k}" for k in KINDS)
    return ("\n## Load draft\n\n"
            f"- File: `{name}` (a draft for review, not runnable as written)\n"
            f"- Tables: {load.tables}, {load.straight} a straight SELECT (one source "
            "table, no criteria, every column one source)\n"
            f"- Columns: {kinds}\n"
            f"- OPEN markers: {load.open_lines}\n")

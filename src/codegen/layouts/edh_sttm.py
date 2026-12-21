"""The EDH 2.0 STTM reader - STTM only, no FRD (post264, 2026-12-17).

The gold-layer "Lakehouse ... Model STTM" family (docs/acfc/GOLD_STTM_SHAPE.md §1): an
instructions / version sheet, sometimes a table list, then mapping sheets whose row 2 is
a band row (``Data Source`` ..., ``Target - EDH Layer`` ..., ``Notes / Comments``) and
whose header row names the source side (``Table / Segment``, ``Column``, ``Datatype``,
``Length``, ``Business Definition``, ``Data selection criteria``) and then the target
side from the target-table column on (``Target Table Name`` | ``Column Name`` |
``Datatype`` | ``Nullable`` | ``Length`` ...). ``Catalog Name`` / ``Schema Name`` sit on
either side; the band row says which.

post266 (2026-12-21): the BSL (consumption) STTM reads through the same grammar, by
config: its band row is STD / EDH / its own layer, the target block starts with ONE
combined ``Target Catalog & Schema`` cell (``catalog.schema``, split on its one dot -
any other shape is asked) LEFT of the table column - a location header whose own label
says target is target-side - then ``Target Column Name(Table)`` (the ``(View)`` names
are not read: no view is written), ``Datatype``, ``Description``, ``Nullable`` Yes / No.

Output: a :class:`~codegen.contracts.gold.GoldContract` (``dialect="edh_sttm"``), ONE
FEED PER TARGET TABLE (a sheet naming two tables gives two), by the gold contract's
three-way rule - only what the target DDL needs is read as a value:

- **filled** - the sheet states it: target table, column names, a Spark type, Nullable,
  the Business Definition (the column COMMENT), a catalog / schema under the target band;
- **question** - unstated or unreadable (printed QUESTION): the target catalog / schema
  when no target-band cell states them (ONE run-level question each, the values seen
  under another band as candidates), a type that is no Spark type, a Nullable word the
  config does not know, a column name that is no SQL identifier, a column named twice.

Never a guess, never a rewrite: an answer (``gaps:`` in answers.yaml) closes a question
by its key. Keys carry the table name, so they stay unique when one run reads several
workbooks: ``target_catalog`` / ``target_schema`` (every table without its own),
``<table>.target_catalog``, ``<table>.<column>.target_type`` ... A table with an open
question is HELD BACK from the DDL (codegen.emit.edh_ddl); the rest are written.
Reads the workbook from bytes (openpyxl 3.1.2 keeps a path-opened workbook's handle).
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook

from codegen.config import EdhSttmConfig
from codegen.contracts.gold import (
    GoldAnswer,
    GoldColumn,
    GoldContract,
    GoldFeed,
    GoldQuestion,
    GoldSource,
    GoldSourceSet,
    GoldTarget,
    GoldWhere,
)
from codegen.layout.discover import header_key

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# post265: a digit first, then letters / digits / _ - written in backticks when
# ``edh_sttm.backtick_digit_first`` is on (codegen.emit.edh_ddl quotes it)
DIGIT_FIRST_RE = re.compile(r"^[0-9][A-Za-z0-9_]*$")
_TYPE_RE = re.compile(r"^\s*([A-Za-z_]+)\s*(?:\(\s*(\d+)\s*(?:,\s*(\d+)\s*)?\))?\s*$")
RUN_KEYS = {"catalog": "target_catalog", "schema": "target_schema"}


class EdhSttmReadError(ValueError):
    """The workbook is not of this family (no mapping sheet found)."""


def _text(value) -> str | None:
    text = re.sub(r"[ \t]+\n", "\n", str(value)).strip() if value is not None else ""
    return text or None


@dataclass
class _Layout:
    header_row: int
    target_start: int                       # 0-based column of the target table
    cols: dict[str, int]                    # role -> 0-based column
    location_band: dict[str, str]           # catalog / schema -> "target" | "source"
    labels: set[str] = field(default_factory=set)   # header_key of every header cell


def _layout(rows: list[tuple], cfg: EdhSttmConfig) -> _Layout | None:
    """The mapping header of a sheet: the first row (of the first few) naming a target
    table AND a target column, the band row above it telling the sides apart."""
    tgt = {header_key(lab): role for role, labs in cfg.target_headers.items() for lab in labs}
    src = {header_key(lab): role for role, labs in cfg.source_headers.items() for lab in labs}
    loc = {header_key(lab): role for role, labs in cfg.location_headers.items()
           for lab in labs}
    for r, row in enumerate(rows[:cfg.header_search_rows]):
        keys = [header_key(v) if v is not None else "" for v in row]
        start = next((c for c, k in enumerate(keys) if tgt.get(k) == "target_table"), None)
        if start is None:
            continue
        cols: dict[str, int] = {"target_table": start}
        for c, k in enumerate(keys):
            if c > start and tgt.get(k) and tgt[k] not in cols:
                cols[tgt[k]] = c
            elif c < start and src.get(k) and src[k] not in cols:
                cols[src[k]] = c
        if not {"target_column", "source_table", "source_column"} <= set(cols):
            continue                     # a table list / model sheet, not a mapping
        band_row = rows[r - 1] if r > 0 else ()
        band, bands = "", []
        for c in range(len(keys)):
            cell = band_row[c] if c < len(band_row) else None
            band = _text(cell) or band
            bands.append(band)
        words = [w.lower() for w in cfg.target_band_words]
        band_of: dict[str, str] = {}
        for c, k in enumerate(keys):
            role = loc.get(k)
            if role and role not in cols:
                cols[role] = c
                label = bands[c].lower() if c < len(bands) else ""
                # post266: a header that itself says target ("Target Catalog & Schema",
                # left of the table column under the layer's own band) is target-side
                own = (_text(row[c]) or "").lower()
                band_of[role] = ("target" if any(w in label or w in own for w in words)
                                 or (not label and c > start) else "source")
        return _Layout(header_row=r + 1, target_start=start, cols=cols,
                       location_band=band_of, labels={k for k in keys if k})
    return None


@dataclass
class _Table:
    name: str
    sheet_index: int
    header_row: int
    rows: list[tuple[int, dict]] = field(default_factory=list)
    locations: dict[str, dict[str, set[str]]] = field(default_factory=dict)


def _tables(wb, cfg: EdhSttmConfig) -> list[_Table]:
    """Every target table of every mapping sheet, in workbook order."""
    tables: dict[str, _Table] = {}
    for sheet_index, ws in enumerate(wb.worksheets):
        rows = list(ws.iter_rows(values_only=True))
        lay = _layout(rows, cfg)
        if lay is None:
            continue
        blanks = 0
        last_table: str | None = None
        for r in range(lay.header_row, len(rows)):
            row = rows[r]
            cells = {role: (row[c] if c < len(row) else None) for role, c in lay.cols.items()}
            if all(_text(v) is None for v in cells.values()):
                blanks += 1
                if blanks >= cfg.blank_rows_end:
                    break
                continue
            blanks = 0
            column = _text(cells.get("target_column"))
            if column is None or header_key(column) in lay.labels:
                continue                                   # no target column / a header repeat
            table = _text(cells.get("target_table")) or last_table
            if table is None:
                continue
            last_table = table
            entry = tables.setdefault(table.lower(), _Table(table, sheet_index, lay.header_row))
            entry.rows.append((r + 1, cells))
            for role, value in _locations(cells):
                side = entry.locations.setdefault(role, {"target": set(), "source": set()})
                band = lay.location_band.get(role) or lay.location_band.get(
                    "catalog_schema", "source")
                side[band].add(value)
    return list(tables.values())


def _locations(cells: dict) -> list[tuple[str, str]]:
    """The catalog / schema a row states: their own cells, or (post266) one combined
    ``catalog.schema`` cell split on its one dot. A combined cell of another shape is
    kept whole under both roles - no SQL identifier, so each is a question quoting it."""
    found: list[tuple[str, str]] = []
    for role in ("catalog", "schema"):
        value = _text(cells.get(role))
        if value:
            found.append((role, value))
    combined = _text(cells.get("catalog_schema"))
    if combined and not found:
        parts = [part.strip() for part in combined.split(".")]
        if len(parts) == 2 and all(parts):
            found = [("catalog", parts[0]), ("schema", parts[1])]
        else:
            found = [("catalog", combined), ("schema", combined)]
    return found


def _type(cell: str | None, cfg: EdhSttmConfig) -> str | None:
    """The type as written (name upper-cased, spaces dropped) when it is a Spark type
    of a shape Databricks reads; else None (a question)."""
    if not cell:
        return None
    m = _TYPE_RE.match(cell)
    if not m:
        return None
    name, first, second = m.group(1).lower(), m.group(2), m.group(3)
    if name not in {t.lower() for t in cfg.spark_types}:
        return None
    params = {t.lower() for t in cfg.parameterised_types}
    if first is not None and name not in params:
        return None
    if name in ("varchar", "char") and (first is None or second is not None):
        return None
    args = "" if first is None else f"({first}" + (f",{second}" if second else "") + ")"
    return name.upper() + args


def column_name_ok(name: str, cfg: EdhSttmConfig) -> bool:
    """A column name the DDL can carry as stated: an identifier, or (the knob on) a
    digit-first name the emitter backticks."""
    return bool(IDENTIFIER_RE.match(name)) or bool(
        cfg.backtick_digit_first and DIGIT_FIRST_RE.match(name))


def _nullable(cell: str | None, cfg: EdhSttmConfig) -> bool | None | str:
    """True / False when the word is known, None when blank, "?" when unknown."""
    if not cell:
        return None
    key = header_key(cell)
    if key in {header_key(w) for w in cfg.nullable_false}:
        return False
    if key in {header_key(w) for w in cfg.nullable_true}:
        return True
    return "?"


def _feed(table: _Table, index: int, workbook: str, cfg: EdhSttmConfig,
          answers: dict[str, str], run_locations: dict[str, str | None]) -> GoldFeed:
    questions: list[GoldQuestion] = []
    answered: list[GoldAnswer] = []
    flags: list[str] = []
    filled: dict[str, int] = {}
    where = GoldWhere(file=workbook, block_index=table.sheet_index,
                      source_row=table.header_row)

    def fill(role: str) -> None:
        filled[role] = filled.get(role, 0) + 1

    def ask(key: str, role: str, reason: str, quoted: str | None = None,
            at: GoldWhere | None = None, candidates: list[str] | None = None) -> str | None:
        if key in answers:
            answered.append(GoldAnswer(key=key, role=role, value=answers[key]))
            fill(role)
            return answers[key]
        questions.append(GoldQuestion(key=key, role=role, reason=reason, quoted=quoted,
                                      where=at or where, candidates=candidates or []))
        return None

    fill("target_table")
    location: dict[str, str | None] = {}
    for role, run_key in RUN_KEYS.items():
        own = f"{table.name}.{run_key}"
        stated = sorted((table.locations.get(role) or {}).get("target", set()))
        if own in answers:
            location[role] = ask(own, run_key, "")
        elif len(stated) == 1:
            location[role] = stated[0]
            fill(run_key)
        elif len(stated) > 1:
            location[role] = ask(own, run_key, f"the sheet states {len(stated)} target "
                                 f"{role} names for this table; a table has one",
                                 candidates=stated)
        else:
            location[role] = run_locations.get(role)
            if location[role] is not None:
                fill(run_key)
            else:
                flags.append(f"edh_location_open:{run_key}")
    for role, value in list(location.items()):
        if value is not None and not IDENTIFIER_RE.match(value):
            questions.append(GoldQuestion(
                key=f"{table.name}.{RUN_KEYS[role]}", role=RUN_KEYS[role],
                reason=f"the target {role} is no SQL identifier", quoted=value, where=where))
            location[role] = None
    if location.get("catalog") is None or location.get("schema") is None:
        flags.append("edh_held:location")
    table_name = table.name
    if not IDENTIFIER_RE.match(table_name):
        table_name = ask(f"{table.name}.table_name", "table_name",
                         "the target table name is no SQL identifier: fix the STTM or "
                         "answer the name to use", quoted=table.name) or table.name
        if not IDENTIFIER_RE.match(table_name) and not any(
                q.key == f"{table.name}.table_name" for q in questions):
            questions.append(GoldQuestion(key=f"{table.name}.table_name", role="table_name",
                                          reason="the answered name is no SQL identifier "
                                                 "either", where=where))

    columns: list[GoldColumn] = []
    sources: dict[str, GoldSource] = {}
    # One target column may be mapped by several rows (a table loaded from several
    # sources, one sheet each): the rows are one column when they agree; a difference
    # in type or Nullable is a question, never a pick.
    groups: dict[str, list[tuple[int, dict]]] = {}
    for r, cells in table.rows:
        written = _text(cells.get("target_column")) or ""
        groups.setdefault(written.lower(), []).append((r, cells))
        source_table = _text(cells.get("source_table"))
        if source_table:
            parts = source_table.split(".")
            sources.setdefault(source_table, GoldSource(
                database=None, table=parts[-1],
                catalog_schema=".".join(parts[:-1]) if len(parts) == 3 else None))
    blank_nullable = 0
    differing_descriptions = 0
    backticked = 0
    for rows in groups.values():
        r, cells = rows[0]
        at = GoldWhere(file=workbook, block_index=table.sheet_index, source_row=r)
        written = _text(cells.get("target_column")) or ""
        name = written
        ckey = f"{table.name}.{written}"
        if not column_name_ok(name, cfg):
            name = ask(f"{ckey}.column_name", "column_name",
                       "the column name is no SQL identifier (a letter or _ first, then "
                       "letters, digits, _): fix the STTM or answer the name to use",
                       quoted=written, at=at) or ""
            if name and not column_name_ok(name, cfg):
                questions.append(GoldQuestion(key=f"{ckey}.column_name", role="column_name",
                                              reason="the answered name is no SQL "
                                                     "identifier either", where=at))
                name = ""
        else:
            fill("column_name")
            if not IDENTIFIER_RE.match(name):
                backticked += 1
        type_cells = list(dict.fromkeys(_text(c.get("data_type")) for _r, c in rows))
        types = list(dict.fromkeys(_type(t, cfg) for t in type_cells))
        spark = types[0] if len(types) == 1 else None
        if spark:
            fill("target_type")
        else:
            several = len(types) > 1
            spark = ask(f"{ckey}.target_type", "target_type",
                        (f"{len(rows)} rows map this column with {len(type_cells)} "
                         "different data types" if several else
                         "the data type cell is empty or no Spark type of a shape this "
                         "reader writes"),
                        quoted=" | ".join(t or "" for t in type_cells), at=at,
                        candidates=[t for t in types if t] if several else None)
            if spark is not None and _type(spark, cfg) is None:
                questions.append(GoldQuestion(key=f"{ckey}.target_type", role="target_type",
                                              reason="the answered type is no Spark type "
                                                     "of a shape this reader writes",
                                              where=at))
            spark = _type(spark, cfg) if spark else None
        null_cells = list(dict.fromkeys(_text(c.get("nullable")) for _r, c in rows))
        readings = list(dict.fromkeys(_nullable(n, cfg) for n in null_cells))
        nullable = readings[0] if len(readings) == 1 else "?"
        if nullable == "?":
            got = ask(f"{ckey}.nullable", "nullable",
                      ("the rows mapping this column state different Nullable values"
                       if len(readings) > 1 else "the Nullable cell is no word the "
                       "config knows (nullable_true / nullable_false)"),
                      quoted=" | ".join(n or "" for n in null_cells), at=at,
                      candidates=["NULLABLE", "NOT NULL"])
            nullable = _nullable(got, cfg) if got else None
            if nullable == "?":
                nullable = None
        elif nullable is None:
            blank_nullable += 1
        else:
            fill("nullable")
        descriptions = list(dict.fromkeys(d for _r, c in rows
                                          if (d := _text(c.get("description")))))
        description = descriptions[0] if descriptions else None
        if description:
            fill("description")
        if len(descriptions) > 1:
            differing_descriptions += 1
        columns.append(GoldColumn(
            target_attribute=name or written, block_index=table.sheet_index, source_row=r,
            source_table=_text(cells.get("source_table")),
            source_field=_text(cells.get("source_column")),
            description=description, source_format=None, target_format=type_cells[0],
            length=None, target_type=spark if isinstance(spark, str) else None,
            target_type_status="filled" if spark else None,
            nullable=nullable if isinstance(nullable, bool) else None,
            nullable_status="filled" if isinstance(nullable, bool) else None,
            expression=None, edit_class=None))
    if blank_nullable:
        flags.append(f"edh_nullable_unstated: {blank_nullable} column(s) - no Nullable "
                     "cell; written without NOT NULL")
    if backticked:
        flags.append(f"edh_column_backticked: {backticked} column name(s) start with a "
                     "digit - written as stated, in backticks")
    if differing_descriptions:
        flags.append(f"edh_description_differs: {differing_descriptions} column(s) mapped "
                     "by several rows with different Business Definitions - the COMMENT is "
                     "the first row's")
    return GoldFeed(
        index=index, manifest_index=table.sheet_index, blocks=[table.sheet_index],
        json_file=f"{workbook}#sheets[{table.sheet_index}]",
        target=GoldTarget(catalog=location.get("catalog"), schema=location.get("schema"),
                          table=table_name),
        refresh_schedule=None, load_mode=None, primary_key=[], scd2_mode=None,
        sk_strategy=None, columns=columns,
        source_sets=[GoldSourceSet(block_index=table.sheet_index,
                                   sources=list(sources.values()),
                                   columns=list(range(len(columns))))],
        regions=[], filled=filled, proposals=[], questions=questions, flags=flags,
        answered=answered)


@dataclass
class EdhSttmRead:
    contract: GoldContract
    # the run-level questions (target catalog / schema for every table without its own)
    run_questions: list[GoldQuestion]
    run_answered: list[GoldAnswer]
    # post268: each feed's rows as read (feed order; codegen.emit.edh_load groups them
    # per column as the feed's columns are grouped - insertion order)
    tables: list = field(default_factory=list)


def read_workbook(path: Path, cfg: EdhSttmConfig, *, answers: dict[str, str] | None = None,
                  contract_name: str | None = None) -> EdhSttmRead:
    """An EDH 2.0 STTM workbook -> a gold contract (one feed per target table)."""
    answers = dict(answers or {})
    wb = load_workbook(io.BytesIO(Path(path).read_bytes()), read_only=True,
                       data_only=True)
    tables = _tables(wb, cfg)
    if not tables:
        raise EdhSttmReadError("no mapping sheet: no sheet's first rows name a target "
                               "table and a target column")
    workbook = Path(path).name
    run_questions: list[GoldQuestion] = []
    run_answered: list[GoldAnswer] = []
    run_locations: dict[str, str | None] = {}
    for role, key in RUN_KEYS.items():
        configured = getattr(cfg, key)
        needs = [t for t in tables if not (t.locations.get(role) or {}).get("target")
                 and f"{t.name}.{key}" not in answers]
        if key in answers:
            run_locations[role] = answers[key]
            run_answered.append(GoldAnswer(key=key, role=key, value=answers[key]))
        elif configured:
            run_locations[role] = configured
        elif needs:
            seen = sorted({v for t in tables for v in
                           (t.locations.get(role) or {}).get("source", set())}
                          | {v for t in tables for v in
                             (t.locations.get(role) or {}).get("target", set())})
            where = ("; the workbook states " + ", ".join(repr(v) for v in seen)
                     + " under another band or for other tables") if seen else ""
            run_questions.append(GoldQuestion(
                key=key, role=key,
                reason=f"no target-band cell states the {role} of {len(needs)} of "
                       f"{len(tables)} table(s){where} - the answer applies to every "
                       f"such table (<table>.{key} answers one)",
                where=GoldWhere(file=workbook), candidates=seen))
            run_locations[role] = None
    feeds = [_feed(t, i, workbook, cfg, answers, run_locations) for i, t in enumerate(tables)]
    contract = GoldContract(contract_name=contract_name or Path(path).stem,
                            dialect="edh_sttm", extractor_version=None, feeds=feeds)
    return EdhSttmRead(contract=contract, run_questions=run_questions,
                       run_answered=run_answered, tables=tables)

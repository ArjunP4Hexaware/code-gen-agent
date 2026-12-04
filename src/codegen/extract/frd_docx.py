"""FRD .docx → FrdContract, deterministic, stdlib zipfile + XML (M2).

Two document families (docs/acfc/SHAPES_FOR_PORT.md §2):

- **F1** — six metadata section tables (Descriptive, Structural,
  Administrative, Technical, Data Quality, Vendor), each row 0 = section
  title, rows 1–3 = Name / Description / Functional Requirement, rows 4+ =
  label:value pairs. A document may carry several complete sets (one per
  sub-domain); each set becomes one feed.
- **F2** — no metadata tables; Solution Requirement tables whose row-4
  label names the metadata section. The requirement's Functional
  Requirement text becomes a rule of that section, and ``Label: value``
  pairs inside the row-4 text are read with the same label synonyms. A
  Solution Requirement table is found by its row labels (``sr_signal``: the
  ``solution_requirement_labels`` fingerprint), its caption a second signal —
  D1 post51 pairs 08-10 carried none.

Same discipline as the STTM path: :func:`discover_frd` builds an
:class:`~codegen.layout.frd_profile.FrdLayoutProfile` (positions + labels,
never values) from the label-synonym table in ``config/config.yaml``
``extractor.frd`` — populated only with the variants SHAPES_FOR_PORT §2
lists — and :func:`read_frd` copies cell text through it. Blank values stay
empty; a field with no source is null and listed as unresolved; every
sourced field records its table/row/col and the label seen. No python-docx.
"""

from __future__ import annotations

import fnmatch
import itertools
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from codegen.config import Config, FrdExtractorConfig
from codegen.contracts.frd import (
    BANNER_TEXT_REASON,
    UNSTATED_SOURCE,
    AcdItem,
    FieldEvidence,
    FrdContract,
    FrdFeed,
    FrdLayoutSummary,
    GroundingSummary,
    ProjectInfo,
    Provenance,
    TargetSpec,
    banner_text_problem,
)
from codegen.layout.frd_profile import (
    FrdFieldSource,
    FrdLayoutProfile,
    FrdSectionRef,
    FrdUnresolved,
    frd_fingerprint,
)
from codegen.run_errors import Coord, located

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_LOAD_STRATEGIES = ("Truncate and Load", "Append", "Upsert")
_ACD_TYPES = ("Assumption", "Constraint", "Dependency")
_PAIR_RE = re.compile(r"^\s*([^:]{1,60}?)\s*:\s*(.*)$")

# Which contract field each label key feeds (the synonyms for the label
# keys live in config). Scalars unless noted.
_SCALAR_FIELDS = {
    "object_name": "feed_name",
    "data_source": "source_system",
    "frequency": "frequency",
    "object_format": "file_format",
    "adls_location": "landing_location",
    "archive_schedule": "archive_retention",
    "source_data_dictionary": "sttm_reference",
    "pii_fields": "phi_pii_notes",
    "recycle_process": "recycle_rule",
    "primary_key": "key_statement",          # post70: a key signal
}
FALLBACK_FIELDS = {          # used only when the primary label is blank/absent
    "name": "feed_name",
    "vendor_name": "source_system",
}
# post172: the single-value fields a "<label>: <value>" line of a cell may state (any
# FRD label synonym of the field, or extractor.frd.cell_line_labels) - read only when
# the field's own row is absent or blank; composite fields (feed name, landing, targets,
# domain) keep their own readers.
_LINE_FIELDS = ("file_format", "frequency", "source_system", "delimiter")
_LIST_FIELDS = {
    "lobs": "lobs",
    "target_table_name": "tables",
    "traced_requirements": "requirement_ids",
}
RULE_LABELS = ("business_rules", "transformation_logic", "filter_criteria",
               "solution_acceptance_criteria", "functional_requirement")


class FrdDocxError(ValueError):
    """The document cannot be read as an F1/F2 FRD; message names the spot."""


class FrdUnreadableError(FrdDocxError):
    """No F1 / F2 table found (D1 post51 pairs 08-10). Carries the table count
    and each table's header-row fingerprint for the coordinates tier
    (``run_errors.error_tables``) — never a table's text."""

    def __init__(self, message: str, *, table_count: int, fingerprints: list[str]) -> None:
        super().__init__(message)
        self.table_count = table_count
        self.fingerprints = list(fingerprints)


# ------------------------------------------------------------- docx reading


@dataclass(frozen=True)
class DocxContent:
    tables: list[list[list[str]]]       # table -> row -> cell texts
    paragraphs: list[tuple[int, str]]   # (index of the next table, text) for body paragraphs
    # M7: tables nested INSIDE a cell, keyed (table, row, col) -> rows of cell
    # texts. The flat ``tables`` text of such a cell is the nested cells
    # joined by newlines (unchanged, so fingerprints stay stable).
    nested: dict[tuple[int, int, int], list[list[str]]] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.nested is None:
            object.__setattr__(self, "nested", {})


def _cell_text(tc) -> str:
    """Runs join with no separator (Word splits words across runs); a
    ``<w:br/>`` is a newline; paragraphs within the cell join with newlines."""
    paragraphs = []
    for p in tc.iter(f"{_W}p"):
        parts = []
        for node in p.iter():
            if node.tag == f"{_W}t":
                parts.append(node.text or "")
            elif node.tag == f"{_W}br":
                parts.append("\n")
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs).strip()


# A DOCTYPE / ENTITY declaration anywhere in the part (Word writes neither).
_DTD_RE = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)", re.IGNORECASE)


def read_docx(path: Path, prose_ok: bool = False) -> DocxContent:
    """``prose_ok`` (Chunk B): a document whose body is paragraphs only - the
    short free-form FRD - is returned with no tables (``discover_frd`` reads
    it as a ``prose`` FRD that places no field) instead of being refused."""
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml")
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        raise located(FrdDocxError(f"{path.name}: not a readable .docx ({exc})"),
                      Coord("FRD"), "frd.docx") from exc
    if _DTD_RE.search(xml):
        # post159 (pentest P2-10): Word never writes a DTD; one in an uploaded
        # FRD is an entity-expansion / external-entity attempt - refused unparsed.
        raise located(FrdDocxError(f"{path.name}: document.xml declares a DTD or an "
                                   "entity - refused"), Coord("FRD"), "frd.docx")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise located(FrdDocxError(f"{path.name}: not a readable .docx ({exc})"),
                      Coord("FRD"), "frd.docx") from exc
    body = root.find(f"{_W}body")
    if body is None:
        raise located(FrdDocxError(f"{path.name}: document has no body"),
                      Coord("FRD"), "frd.docx")
    tables: list[list[list[str]]] = []
    paragraphs: list[tuple[int, str]] = []
    nested: dict[tuple[int, int, int], list[list[str]]] = {}
    for child in body:
        if child.tag == f"{_W}tbl":
            rows = []
            for row_index, tr in enumerate(child.findall(f"{_W}tr")):
                cells = tr.findall(f"{_W}tc")
                rows.append([_cell_text(tc) for tc in cells])
                for col_index, tc in enumerate(cells):
                    inner = tc.findall(f"{_W}tbl")
                    if inner:
                        nested[(len(tables), row_index, col_index)] = [
                            [_cell_text(itc) for itc in itr.findall(f"{_W}tc")]
                            for tbl in inner for itr in tbl.findall(f"{_W}tr")]
            tables.append(rows)
        elif child.tag == f"{_W}p":
            text = "".join(t.text or "" for t in child.iter(f"{_W}t")).strip()
            if text:
                paragraphs.append((len(tables), text))
    if not tables and not (prose_ok and paragraphs):
        raise located(FrdDocxError(f"{path.name}: document carries no tables"),
                      Coord("FRD"), "frd.unreadable")
    return DocxContent(tables=tables, paragraphs=paragraphs, nested=nested)


# ---------------------------------------------------------------- discovery


def normalize_label(text: str) -> str:
    """Case-insensitive, whitespace/newline-collapsed, trailing-colon-free."""
    collapsed = re.sub(r"\s+", " ", text).strip().lower()
    return collapsed.rstrip(":").strip()


def label_key(text: str) -> str:
    """post200: a label's synonym-lookup key - :func:`normalize_label` without its
    spaces, so "FileName" / "File Name" are one label (the post195 class, FRD side;
    :func:`codegen.layout.discover.header_key` is the STTM / VDD twin). Used ONLY by
    :class:`LabelTable` / :class:`LabelSet`; every value comparison keeps
    :func:`normalize_label`."""
    return normalize_label(text).replace(" ", "")


class LabelTable(dict):
    """post200: a synonym -> key table (keys = :func:`normalize_label` spellings) whose
    lookups also match with spaces ignored: the exact spelling first, then
    :func:`label_key`. A space-free key two spellings of DIFFERENT keys share matches
    neither (never a pick). Iteration is the spellings as normalised (prefix tests
    unchanged)."""

    def __init__(self, pairs=()):
        super().__init__(pairs)
        keys: dict[str, set[str]] = {}
        for spelling, key in self.items():
            keys.setdefault(spelling.replace(" ", ""), set()).add(key)
        self._squashed = {k: next(iter(v)) for k, v in keys.items() if len(v) == 1}

    def get(self, label, default=None):
        if dict.__contains__(self, label):
            return dict.__getitem__(self, label)
        return self._squashed.get(label_key(label), default) if isinstance(label, str) \
            else default

    def __contains__(self, label) -> bool:
        return self.get(label) is not None

    def __getitem__(self, label):
        found = self.get(label)
        if found is None:
            raise KeyError(label)
        return found


class LabelSet(frozenset):
    """post200: a set of label spellings (:func:`normalize_label` form) whose ``in``
    also matches with spaces ignored (:func:`label_key`); ``|`` keeps that."""

    def __new__(cls, spellings=()):
        out = super().__new__(cls, (normalize_label(s) for s in spellings))
        out._squashed = frozenset(s.replace(" ", "") for s in out)
        return out

    def __contains__(self, label) -> bool:
        return frozenset.__contains__(self, label) or (
            isinstance(label, str) and label_key(label) in self._squashed)

    def __or__(self, other):
        return LabelSet([*self, *other])


def label_lookup(table: dict[str, list[str]]) -> LabelTable:
    return LabelTable((normalize_label(spelling), key) for key, spellings in table.items()
                      for spelling in spellings)


def _markers(config: FrdExtractorConfig) -> LabelTable:
    """``target_schema_markers`` as a marker -> layer lookup (post200: spaces ignored)."""
    return LabelTable((normalize_label(m), layer) for layer, spellings in
                      config.target_schema_markers.items() for m in spellings)


def discover_frd(content: DocxContent, config: FrdExtractorConfig) -> FrdLayoutProfile:
    """The synonyms' profile of a document, then (post192) its single-value fields
    stated only on a labelled line placed there."""
    profile = _place_line_fields(_discover_family(content, config), content, config)
    profile = _place_domain_cell(profile, content)
    return _place_load_type_blocks(profile, content, config)


def _place_domain_cell(profile: FrdLayoutProfile, content: DocxContent) -> FrdLayoutProfile:
    """post207 (the tester's FRD, 2026-11-19): a single-feed FRD whose domain has no row
    of its own, but ONE cell anywhere (any column - it may be a row with no label cell)
    states both labels ("Domain -<x>" / "Subdomain-<y>", :func:`split_domain_labels`):
    the domain is placed there and split as a "Domain and Subdomain" cell is. Cells that
    disagree place nothing (a note; the field stays open). Why a pass: the domain is
    the one field read by its own two-label grammar (not a ``<label>: <value>`` line
    field, post192), so the same "any cell" rule is applied with that grammar."""
    feeds = {f.feed_index for f in profile.fields.values()} | {
        u.feed_index for u in profile.unresolved}
    path = "feeds[0].domain"
    if feeds - {0} or path in profile.fields or "feeds[0].sub_domain" in profile.fields:
        return profile
    hits = []
    for t, rows in enumerate(content.tables):
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                if (t, r, c) in content.nested:
                    continue
                split = split_domain_labels(cell)
                if split and split[0] and split[1]:
                    hits.append((t, r, c, split))
    where = ", ".join(f"table {t} row {r} col {c}" for t, r, c, _s in hits)
    notes = list(profile.notes)
    if len({(normalize_label(a), normalize_label(b)) for *_x, (a, b) in hits}) != 1:
        if hits:
            notes.append(f"{path}: {len(hits)} cells state the domain labels differently "
                         f"({where}) - not placed")
            return profile.model_copy(update={"notes": notes})
        return profile
    t, r, c, _split = hits[0]
    label = _DOMAIN_LABEL_RE.search(content.tables[t][r][c]).group(1)
    fields = {**profile.fields, path: FrdFieldSource(table=t, row=r, col=c, value_col=c,
                                                     label=label, feed_index=0)}
    confidence = {**profile.confidence, path: 1.0}
    notes.append(f"{path}: placed at the one cell stating the domain labels ({where})")
    unresolved = [u for u in profile.unresolved
                  if u.field not in fields and u.field != "feeds[0].sub_domain"]
    return profile.model_copy(update={"fields": fields, "confidence": confidence,
                                      "notes": notes, "unresolved": unresolved})


def _discover_family(content: DocxContent, config: FrdExtractorConfig) -> FrdLayoutProfile:
    tables = content.tables
    digest = frd_fingerprint(tables)
    sections = label_lookup(config.section_titles)
    labels = label_lookup(config.labels)
    signals = {i: s for i in range(len(tables))
               if (s := sr_signal(i, tables[i], content, config)) is not None}
    # A table with the Solution Requirement row labels is never an F1 section
    # table (a requirement NAMED "Data quality" fits the F1 reference-column
    # variant's shape).
    f1_tables = [(i, section_title(t, sections)[1]) for i, t in enumerate(tables)
                 if section_title(t, sections) is not None
                 and not (signals.get(i) or "").startswith("header-row")]
    sr_tables = sorted(signals)
    if not tables:
        # Chunk B (cold drill): a free-form FRD (paragraphs only). Prose has
        # no label to read a value by: no field is placed, every required
        # one is an unresolved field - filled from the STTM / VDD by the
        # layout stage's gap chain, else a QUESTION the person answers.
        profile = FrdLayoutProfile(fingerprint=digest, family="prose", source="synonyms",
                                   notes=[f"no table in the document ({len(content.paragraphs)} "
                                          "paragraph(s)): a prose FRD; no field is read from "
                                          "it"])
        return _with_unresolved(profile, [], 1, reason=_PROSE_REASON)
    if f1_tables:
        return _discover_f1(tables, f1_tables, labels, digest, config)
    if sr_tables:
        profile = _discover_f2(tables, sr_tables, sections, labels, digest, config)
        by_signal: dict[str, list[int]] = {}
        for i in sr_tables:
            by_signal.setdefault(signals[i], []).append(i)
        notes = [f"{F2_SIGNAL_NOTE} {signal} \u2014 table(s) {indexes}"
                 for signal, indexes in sorted(by_signal.items())]
        return profile.model_copy(update={"notes": notes + list(profile.notes)})
    # D1 post51: never the tables' text (titles were document content) - the
    # count and each table's header-row fingerprint (header_fingerprint).
    prints = [header_fingerprint(t) for t in tables]
    raise located(FrdUnreadableError(
        "no metadata section table (F1) and no Solution Requirement table (F2) found among "
        f"{len(tables)} table(s); header-row fingerprints: {prints[:16]}"
        + (f" (+{len(prints) - 16} more)" if len(prints) > 16 else ""),
        table_count=len(tables), fingerprints=prints[:16]), Coord("FRD"), "frd.unreadable")


F2_SIGNAL_NOTE = "F2 signal:"
_LABEL_CELL_MAX = 60
_LABEL_BOUNDARY = (" ", ":", "/", "(", "-")


def header_fingerprint(rows: list[list[str]]) -> str:
    """12 hex of ``term_sha256`` over a table's row 0 (normalized cells joined
    by ``|``) - names a table shape in an error line without its text. At
    home: ``term_sha256("version|date|author|description")[:12]``."""
    from codegen.term_hash import term_sha256

    row = rows[0] if rows else []
    return term_sha256("|".join(normalize_label(c) for c in row))[:12]


def _names_label(cell: str, label: str) -> bool:
    return cell == label or label_key(cell) == label_key(label) or (cell.startswith(label)
                             and cell[len(label):len(label) + 1] in _LABEL_BOUNDARY)


def sr_signal(index: int, rows: list[list[str]], content: DocxContent,
              config: FrdExtractorConfig) -> str | None:
    """Why table ``index`` is a Solution Requirement table, or None:
    ``header-row fingerprint (k labels)`` (the row labels of SHAPES_FOR_PORT
    section F2, required ones present), ``+ caption`` when its caption also says
    so; ``caption`` alone for a captioned table the fingerprint misses (the
    short requirement tables of the documented shape)."""
    cells = {normalize_label(c) for row in rows for c in row
             if c.strip() and len(c) <= _LABEL_CELL_MAX}
    wanted = [normalize_label(label) for label in config.solution_requirement_labels]
    found = [label for label in wanted if any(_names_label(c, label) for c in cells)]
    required = [normalize_label(label) for label in config.solution_requirement_required_labels]
    fingerprint = (all(label in found for label in required)
                   and len(found) >= config.solution_requirement_min_labels)
    prefix = normalize_label(config.solution_requirement_prefix)
    before = [text for at, text in content.paragraphs if at == index]
    caption = (any(normalize_label(c).startswith(prefix) for c in (rows[0] if rows else []))
               or bool(before and normalize_label(before[-1]).startswith(prefix)))
    if fingerprint:
        return f"header-row fingerprint ({len(found)} labels)" + (" + caption" if caption
                                                                  else "")
    return "caption" if caption else None


_PATH_RE = re.compile(r"^[^\s:]+(?:/[^\s]+)+/?$")
# post208: a path with a stray space next to a separator ("a/ b") - accepted only where
# the path is compared, never written (the archive path; whitespace in a written path is
# the gate's path_whitespace call, post57)
_SPACED_PATH_RE = re.compile(r"^[^\s:]+(?:\s*/\s*[^\s/]+)+\s*/?$")


def _stated_pattern(rows, config: FrdExtractorConfig) -> tuple[str, str, list[str]] | None:
    """post189 (tracker incident 5): (pattern, label, samples) when ONE line of an
    Object Name block is labelled as the file pattern, holds a wildcard and every
    other listed name matches it (case-insensitive); else None (each name a file)."""
    labels = LabelSet(config.file_pattern_line_labels)
    stated = [(row.key, row.values.get("label") or "") for row in rows
              if normalize_label(row.values.get("label") or "") in labels]
    if len(stated) != 1 or not any(c in stated[0][0] for c in "*?"):
        return None
    pattern, label = stated[0]
    samples = [row.key for row in rows if row.key != pattern]
    if not all(fnmatch.fnmatchcase(s.upper(), pattern.upper()) for s in samples):
        return None
    return pattern, label, samples


def _labelled_paths(text: str, labels: set[str], spaced_ok: bool = False) -> list[str]:
    """post212: every path a cell states under one of ``labels`` (same line or the next),
    in document order."""
    lines = [line.strip() for line in text.split("\n")]
    paths = []
    for at, line in enumerate(lines):
        pair = _PAIR_RE.match(line)
        if pair is None or normalize_label(pair.group(1)) not in labels:
            continue
        value = re.sub(r"^\([^)]*\)$", "", pair.group(2).strip()).strip() or next(
            (n for n in lines[at + 1:] if n), "")
        if (_SPACED_PATH_RE if spaced_ok else _PATH_RE).match(value):
            paths.append(value)
    return paths


def _labelled_path(text: str, labels: set[str], spaced_ok: bool = False) -> str | None:
    """The path a cell states under one of ``labels``: ``<label> : <path>`` on
    one line, or the label line followed by the path line; None otherwise."""
    # post208: "Archive Location: (Raw Layer - ADLS Gen 2 container)" - a note in brackets
    # after the label is no value; the path is on the next line (_labelled_paths)
    paths = _labelled_paths(text, labels, spaced_ok)
    # post207 (the tester's FRDs): one landing line per environment block ("Prod:" /
    # "QA:") - read only when every labelled line states the same path (spaces
    # ignored: "a/ b" = "a/b"), the first as written; paths that differ = None, never
    # a pick
    if len({re.sub(r"\s+", "", p) for p in paths}) == 1:
        return paths[0]
    return None


_IDENT_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b")


def requirement_landings(content: DocxContent, config: FrdExtractorConfig,
                         labels: list[str] | None = None, spaced_ok: bool = False
                         ) -> list[tuple[str, str, int, int]]:
    """post84 (pair_11): ``(key, path, table, row)`` per Solution Requirement
    table whose Name row names the requirement and ONE row states one landing
    under :attr:`FrdExtractorConfig.requirement_landing_labels` (a table stating
    two different paths is skipped — never a pick). ``key`` = the Name plus the
    ``word_word`` identifiers only THIS requirement's text names (a descriptive
    Name — "Full member roster …" — still names its file / table there)."""
    labels = LabelSet(config.requirement_landing_labels if labels is None else labels)
    out = []
    for index, rows in enumerate(content.tables):
        if sr_signal(index, rows, content, config) is None:
            continue
        name = next((row[1].strip() for row in rows
                     if len(row) > 1 and normalize_label(row[0]) == "name" and row[1].strip()),
                    "")
        found = {(path, row_index) for row_index, row in enumerate(rows) for cell in row[1:]
                 if (path := _labelled_path(cell, labels, spaced_ok))}
        if name and len({path for path, _r in found}) == 1:
            path, row_index = min(found, key=lambda f: f[1])
            idents = {m.lower() for row in rows for cell in row[1:]
                      for m in _IDENT_RE.findall(cell) if "/" not in m}
            out.append((name, path, index, row_index, idents))
    common = {ident for a, b in itertools.combinations(out, 2) for ident in a[4] & b[4]}
    return [(" ".join([name, *sorted(idents - common)]), path, index, row_index)
            for name, path, index, row_index, idents in out]


def _starts_with_words(text: str, phrases: list[str]) -> bool:
    words = " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())
    for phrase in phrases:
        want = " ".join(re.sub(r"[^a-z0-9]+", " ", phrase.lower()).split())
        if want and (words == want or words.startswith(want + " ")):
            return True
    return False


def mandatory_error_codes(content: DocxContent, config: FrdExtractorConfig
                          ) -> list[tuple[str, str, str]]:
    """post214 (the first tester's MandatoryColumnCheckRule): ``(code, description, where)``
    for every row of an FRD error table - a table, top level or inside a cell, whose header
    row names an :attr:`FrdExtractorConfig.error_code_headers` column and an
    ``error_description_headers`` one - whose description opens with a
    ``mandatory_error_descriptions`` phrase and whose code cell is one line. Document
    order; the caller decides (one distinct code = the code, several = none)."""
    codes, descriptions = LabelSet(config.error_code_headers), LabelSet(
        config.error_description_headers)
    phrases = config.mandatory_error_descriptions
    if not (codes and descriptions and phrases):
        return []
    blank = {normalize_label(b) for b in config.blank_values}
    grids = [(f"table {t + 1}", rows) for t, rows in enumerate(content.tables)]
    grids += [(f"the table inside table {t + 1} row {r + 1} column {c + 1}", rows)
              for (t, r, c), rows in sorted(content.nested.items())]
    found = []
    for where, rows in grids:
        if not rows:
            continue
        header = [normalize_label(cell) for cell in rows[0]]
        code_col = next((i for i, h in enumerate(header) if h in codes), None)
        text_col = next((i for i, h in enumerate(header) if h in descriptions), None)
        if code_col is None or text_col is None:
            continue
        for index, row in enumerate(rows[1:], start=2):
            if max(code_col, text_col) >= len(row):
                continue
            code, text = row[code_col].strip(), row[text_col].strip()
            if (code and "\n" not in code and normalize_label(code) not in blank
                    and _starts_with_words(text, phrases)):
                found.append((code, text, f"{where}, row {index}"))
    return found


def _first_cell(row: list[str]) -> tuple[int, str] | None:
    return next(((col, cell) for col, cell in enumerate(row) if cell.strip()), None)


def _section_row(rows: list[list[str]], sections: dict[str, str],
                 config: FrdExtractorConfig) -> tuple[int, int] | None:
    """(row, label col) of the row naming the metadata section: the configured
    row when its first filled cell names one, else the first row that does
    (an untitled table may carry no caption row, so the label moves up)."""
    order = [config.solution_requirement_section_row] + list(range(len(rows)))
    for index in order:
        if index >= len(rows):
            continue
        first = _first_cell(rows[index])
        if first is not None and normalize_label(first[1]) in sections:
            return index, first[0]
    return None


def _section_key(title: str, sections: dict[str, str]) -> str | None:
    """The metadata section a table title names. Real FRDs suffix the title
    with a requirement ID ("Structural Metadata: MDST231070"): a synonym
    followed by ':' / ' ' / '-' / '(' still names the section."""
    key = normalize_label(title)
    if key in sections:
        return sections[key]
    for synonym, section in sections.items():
        if key.startswith(synonym) and key[len(synonym):len(synonym) + 1] in (":", " ", "-", "("):
            return section
    return None


def section_title(rows: list[list[str]], sections: dict[str, str]
                  ) -> tuple[str, str, str | None] | None:
    """(title text, section key, reference token) of an F1 section table, or
    None. The title is row 0's first cell — or, in the reference-column
    variant (``Ref | Label | Value``: ``DM | Descriptive Metadata`` over
    ``DM-1 | Name | …``), the cell after a short reference token, which every
    label row's first cell then repeats as its prefix (Chunk B cold drill)."""
    if not rows or not rows[0]:
        return None
    first = rows[0][0]
    key = _section_key(first, sections)
    if key is not None:
        return first, key, None
    token = first.strip()
    if (len(rows[0]) > 1 and token and len(token) <= _REF_TOKEN_MAX and " " not in token
            and _section_key(rows[0][1], sections) is not None):
        return rows[0][1], _section_key(rows[0][1], sections), token
    return None


_REF_TOKEN_MAX = 8


def is_prefix_cell(cell: str, title: str, ref: str | None) -> bool:
    """True for a label row's first cell that only repeats the section: the
    title itself (with or without its requirement-ID suffix) or the table's
    reference token (``DM`` -> ``DM-1``)."""
    value = normalize_label(cell)
    if not value:
        return False
    if value == normalize_label(title) or normalize_label(title).startswith(value):
        return True
    return ref is not None and value.startswith(normalize_label(ref))


def _row_label(row: list[str], labels: dict[str, str], title: str,
               fixed: dict[str, str], ref: str | None = None
               ) -> tuple[int, str, str | None] | None:
    """(label col, label text, label key) — the first cell whose text is a
    known label; the section-prefix column (repeating the title, or the
    table's reference token) is skipped."""
    for col, cell in enumerate(row):
        if col == 0 and len(row) > 1 and ref is not None and is_prefix_cell(cell, title, ref):
            continue
        # The prefix column repeats the section title — with or without the
        # requirement-ID suffix the title itself may carry.
        if col == 0 and len(row) > 1 and normalize_label(cell) and (
                normalize_label(cell) == normalize_label(title)
                or normalize_label(title).startswith(normalize_label(cell))):
            continue
        key = labels.get(normalize_label(cell)) or fixed.get(normalize_label(cell))
        if key is not None:
            return col, cell, key
        if cell.strip():
            return col, cell, None
    return None


def _discover_f1(tables, f1_tables, labels, digest, config) -> FrdLayoutProfile:
    fixed = label_lookup(config.fixed_rows)
    fields: dict[str, FrdFieldSource] = {}
    confidence: dict[str, float] = {}
    unresolved: list[FrdUnresolved] = []
    refs: list[FrdSectionRef] = []
    notes: list[str] = []
    rule_counts: dict[int, int] = {}
    groups = _f1_feed_groups(f1_tables, config.feed_identity_sections, notes)
    for (table_index, section), feed_index in zip(f1_tables, groups, strict=True):
        rows = tables[table_index]
        title, _key, ref = section_title(rows, label_lookup(config.section_titles))
        refs.append(FrdSectionRef(table=table_index, section=section, title=title,
                                  feed_index=feed_index))
        for row_index, row in enumerate(rows[1:], start=1):
            found = _row_label(row, labels, title, fixed, ref)
            if found is None:
                continue
            col, label, key = found
            value_col = col + 1 if col + 1 < len(row) else None
            source = FrdFieldSource(table=table_index, row=row_index, col=col,
                                    value_col=value_col, label=label, section=section,
                                    feed_index=feed_index)
            if section == "data_quality" and key not in ("name", "description",
                                                         "functional_requirement"):
                # Positional DQ rule rows: every row is a rule (recycle also
                # feeds recycle_rule).
                n = rule_counts.get(feed_index, 0)
                source = source.model_copy(update={"labelled_rule": True})
                fields[f"feeds[{feed_index}].validation_rules[{n}]"] = source
                rule_counts[feed_index] = n + 1
                if key == "recycle_process":
                    fields[f"feeds[{feed_index}].recycle_rule"] = source
                continue
            if (key in FALLBACK_FIELDS and FALLBACK_FIELDS[key] == "feed_name"
                    and section not in config.feed_name_sections):
                # post208: a Data Quality / Vendor / ... section's Name row names the
                # section, never the feed (extractor.frd.feed_name_sections)
                notes.append(f"table {table_index} ({title}) row {row_index}: the {section} "
                             f"section's {label!r} row names the section, not the feed")
                continue
            paths = [] if key is None else paths_for(key, feed_index, section, rule_counts)
            if not paths:
                notes.append(f"table {table_index} ({title}) row {row_index}: label "
                             f"{label!r} maps to no contract field")
                continue
            for path in paths:
                fields.setdefault(path, source)
                confidence[path] = 1.0
    profile = FrdLayoutProfile(fingerprint=digest, family="F1", source="synonyms",
                               fields=fields, confidence=confidence, sections=refs, notes=notes)
    return _with_unresolved(profile, unresolved, max(groups, default=-1) + 1)


def _f1_feed_groups(f1_tables: list[tuple[int, str]], identity: list[str],
                    notes: list[str]) -> list[int]:
    """The feed index of every F1 section table. A run of tables starts at a section
    that repeats; a run holding no ``identity`` section (post235: a document-level Data
    Quality table before the metadata block, then the block's own after it) joins the
    run before it (a leading one: the run after it) - it states no file and no table,
    so it is no feed. When no run holds one, every run stays a feed."""
    runs: list[int] = []
    seen: set[str] = set()
    for _table, section in f1_tables:
        if section in seen or not runs:
            runs.append(runs[-1] + 1 if runs else 0)
            seen = set()
        else:
            runs.append(runs[-1])
        seen.add(section)
    members: dict[int, list[tuple[int, str]]] = {}
    for item, run in zip(f1_tables, runs, strict=True):
        members.setdefault(run, []).append(item)
    has_identity = {run: any(s in identity for _t, s in items)
                    for run, items in members.items()}
    if not any(has_identity.values()) or all(has_identity.values()):
        return runs
    owner: dict[int, int] = {}
    for run in members:
        if has_identity[run]:
            owner[run] = run
            continue
        before = [r for r in members if r < run and has_identity[r]]
        owner[run] = before[-1] if before else min(r for r in members if has_identity[r])
        notes.append(f"tables {[t for t, _s in members[run]]}: a run of section tables with "
                     f"no {'/'.join(identity)} section - read with the feed of table "
                     f"{members[owner[run]][0][0]}, not a feed of its own")
    feeds = {run: index for index, run in enumerate(sorted(set(owner.values())))}
    return [feeds[owner[run]] for run in runs]


def paths_for(key: str, feed_index: int, section: str | None,
              rule_counts: dict[int, int]) -> list[str]:
    prefix = f"feeds[{feed_index}]"
    if key in _SCALAR_FIELDS:
        return [f"{prefix}.{_SCALAR_FIELDS[key]}"]
    if key in FALLBACK_FIELDS:
        return [f"{prefix}.{FALLBACK_FIELDS[key]}#fallback"]
    if key in _LIST_FIELDS:
        target = _LIST_FIELDS[key]
        if target == "tables":
            return [f"{prefix}.stage_target.tables", f"{prefix}.standard_target.tables"]
        return [f"{prefix}.{target}"]
    if key == "target_schema":
        return [f"{prefix}.stage_target.schema", f"{prefix}.standard_target.schema"]
    if key == "domain_subdomain":
        return [f"{prefix}.domain", f"{prefix}.sub_domain"]
    if key == "domain":
        return [f"{prefix}.domain"]
    if key == "sub_domain":
        return [f"{prefix}.sub_domain"]
    if key == "load_strategy_stg":
        return [f"{prefix}.stage_target.load_strategy"]
    if key == "load_strategy_std":
        return [f"{prefix}.standard_target.load_strategy"]
    if key == "inbound_folder":
        # The inbound folder path denotes the landing location too: a
        # CONFIRMING source on the same slot (ADLS Location stays primary),
        # and the value when ADLS Location is blank.
        return [f"{prefix}.landing_location#confirming"]
    if key in RULE_LABELS:
        # Only sections whose rule rows are business/functional rules feed
        # validation_rules; a section's Functional Requirement row does when
        # it is the descriptive or technical section (the others repeat it).
        if key == "functional_requirement" and section not in ("descriptive", None):
            return []
        n = rule_counts.get(feed_index, 0)
        rule_counts[feed_index] = n + 1
        return [f"{prefix}.validation_rules[{n}]"]
    if key == "description":
        return [f"{prefix}.description#{section}"]
    return []


def _discover_f2(tables, sr_tables, sections, labels, digest, config) -> FrdLayoutProfile:
    fixed = label_lookup(config.fixed_rows)
    fields: dict[str, FrdFieldSource] = {}
    confidence: dict[str, float] = {}
    refs: list[FrdSectionRef] = []
    notes: list[str] = []
    rule_counts: dict[int, int] = {}
    feed_index = 0
    for table_index in sr_tables:
        rows = tables[table_index]
        title = rows[0][0] if rows and rows[0] else ""
        located_row = _section_row(rows, sections, config)
        if located_row is None:
            notes.append(f"table {table_index}: no row names a metadata section; skipped")
            continue
        section_row, label_col = located_row
        section_label = rows[section_row][label_col]
        section = sections[normalize_label(section_label)]
        refs.append(FrdSectionRef(table=table_index, section=section, title=section_label,
                                  feed_index=feed_index))
        # Row 0 is read too: an untitled table's first row is a label row (a
        # caption row names no label, so it is passed over).
        for row_index, row in enumerate(rows):
            if row_index == section_row:
                continue
            found = _row_label(row, labels, title, fixed)
            if found is None or found[2] is None:
                continue
            col, label, key = found
            value_col = col + 1 if col + 1 < len(row) else None
            source = FrdFieldSource(table=table_index, row=row_index, col=col,
                                    value_col=value_col, label=label, section=section,
                                    feed_index=feed_index)
            if key == "functional_requirement":
                n = rule_counts.get(feed_index, 0)
                fields[f"feeds[{feed_index}].validation_rules[{n}]"] = source
                rule_counts[feed_index] = n + 1
                if section == "recycle":
                    fields[f"feeds[{feed_index}].recycle_rule"] = source
                continue
            if key in RULE_LABELS:
                # Per-requirement acceptance criteria / business rules rows
                # are requirement boilerplate in F2; only the Functional
                # Requirement row is the section's rule.
                continue
            for path in paths_for(key, feed_index, section, rule_counts):
                fields.setdefault(path, source)
                confidence[path] = 1.0
        # Label: value pairs inside the section row's text, same synonyms.
        value_col = label_col + 1
        text = rows[section_row][value_col] if len(rows[section_row]) > value_col else ""
        for inline_label, _value in _inline_pairs(text, config):
            key = labels.get(normalize_label(inline_label))
            if key is None:
                notes.append(f"table {table_index} row {section_row}: inline label "
                             f"{inline_label!r} maps to no contract field")
                continue
            source = FrdFieldSource(table=table_index, row=section_row, col=label_col,
                                    value_col=value_col, label=section_label, section=section,
                                    inline_label=inline_label, feed_index=feed_index)
            for path in paths_for(key, feed_index, section, rule_counts):
                fields.setdefault(path, source)
                confidence[path] = 1.0
    # Chunk B (cold drill): the F2 documents state Domain / Sub Domain in a
    # separate two-column label | value table (SHAPES_FOR_PORT section 4,
    # pair 10) - read through the same label synonyms, never as a value of
    # any other field.
    sr = set(sr_tables)
    for table_index, rows in enumerate(tables):
        if table_index in sr or not rows or any(len(r) != 2 for r in rows):
            continue
        keys = [labels.get(normalize_label(r[0])) for r in rows]
        if not all(k in ("domain", "sub_domain") for k in keys):
            continue
        for row_index, (row, key) in enumerate(zip(rows, keys, strict=True)):
            path = f"feeds[0].{key}"
            if path in fields:
                continue
            fields[path] = FrdFieldSource(table=table_index, row=row_index, col=0, value_col=1,
                                          label=row[0], section=None, feed_index=0)
            confidence[path] = 1.0
    profile = FrdLayoutProfile(fingerprint=digest, family="F2", source="synonyms",
                               fields=fields, confidence=confidence, sections=refs, notes=notes)
    # One feed even when no requirement names a section (pair 10's shape: the
    # metadata sits in free text) - its required fields are then unresolved
    # (gap chain / QUESTION), never a silently empty feed.
    return _with_unresolved(profile, [], 1)


def _inline_pairs(text: str, config: FrdExtractorConfig) -> list[tuple[str, str]]:
    pairs = []
    for part in re.split("|".join(re.escape(s) for s in config.inline_pair_separators), text):
        match = _PAIR_RE.match(part)
        if match:
            pairs.append((match.group(1).strip(), match.group(2).strip()))
    return pairs


def line_pairs(text: str | None) -> list[tuple[str, str]]:
    """post192: the ``(label as written, value)`` of every line of a cell that reads
    ``<label>: <value>`` - the other lines (prose) are no pair."""
    pairs = []
    for line in (text or "").splitlines():
        match = _PAIR_RE.match(line)
        if match:
            pairs.append((match.group(1).strip(), match.group(2).strip()))
    return pairs


def labelled_pairs(text: str, config: FrdExtractorConfig) -> list[tuple[str, str]]:
    """The ``Label: value`` pairs a cell states: its ``;``-separated inline pairs, then
    (post192) its labelled lines."""
    return [*_inline_pairs(text, config), *line_pairs(text)]


def line_field_labels(config: FrdExtractorConfig) -> dict[str, list[str]]:
    """post172: every FRD label synonym of a single-value field is a line label too
    (+ ``extractor.frd.cell_line_labels``) - field -> spellings."""
    return {field: [*config.cell_line_labels.get(field, []),
                    *(label for key, synonyms in config.labels.items()
                      if {**_SCALAR_FIELDS, **FALLBACK_FIELDS}.get(key) == field
                      for label in synonyms)]
            for field in _LINE_FIELDS}


def _place_line_fields(profile: FrdLayoutProfile, content: DocxContent,
                       config: FrdExtractorConfig) -> FrdLayoutProfile:
    """post192: a single-value field with no row of its own is placed at the ONE line,
    in any table cell, a label of the field states it on ("File Frequency: Weekly" in a
    requirement's prose). Single-feed documents only; a cell holding a nested table or a
    line with no value places nothing; lines that disagree place nothing (a note, the
    field stays open). The label cell to the line's left is the citation."""
    feeds = {f.feed_index for f in profile.fields.values()} | {
        u.feed_index for u in profile.unresolved}
    if feeds - {0}:
        return profile
    blank = {normalize_label(b) for b in config.blank_values}
    sections = {ref.table: ref.section for ref in profile.sections}
    fields = dict(profile.fields)
    confidence = dict(profile.confidence)
    notes = list(profile.notes)
    for field, spellings in line_field_labels(config).items():
        path = f"feeds[0].{field}"
        if path in fields or f"{path}#fallback" in fields:
            continue
        wanted = LabelSet(spellings)
        hits = []
        for t, rows in enumerate(content.tables):
            for r, row in enumerate(rows):
                for c in range(1, len(row)):
                    if not row[c - 1].strip() or (t, r, c) in content.nested:
                        continue
                    for label, value in line_pairs(row[c]):
                        if (normalize_label(label) in wanted and value
                                and normalize_label(value) not in blank):
                            hits.append((t, r, c, label, value))
        values = {normalize_label(h[4]) for h in hits}
        where = ", ".join(f"table {t} row {r} col {c}" for t, r, c, _l, _v in hits)
        if len(values) > 1:
            notes.append(f"{path}: {len(hits)} labelled lines state it differently ({where}) "
                         "- not placed")
            continue
        if not hits:
            continue
        t, r, c, label, _value = hits[0]
        fields[path] = FrdFieldSource(table=t, row=r, col=c - 1, value_col=c,
                                      label=content.tables[t][r][c - 1].strip(),
                                      section=sections.get(t), inline_label=label,
                                      feed_index=0)
        confidence[path] = 1.0
        notes.append(f"{path}: placed at a labelled line ({where}; line label {label!r})")
    unresolved = [u for u in profile.unresolved if u.field not in fields]
    return profile.model_copy(update={"fields": fields, "confidence": confidence,
                                      "notes": notes, "unresolved": unresolved})


_HEADING_TAIL_RE = re.compile(r"[\s:\-\u2013\u2014]+$")


def _layer_heading(line: str, markers: dict[str, str]) -> str | None:
    """The layer a heading line names ("STG:-", "STD:", "Stage -"), else None."""
    return markers.get(normalize_label(_HEADING_TAIL_RE.sub("", line)))


def _block_line_value(line: str) -> str:
    """A strategy line's value: after its label ("Incremental:- Truncate & load" ->
    "Truncate & load"), else the line as written."""
    pair = _PAIR_RE.match(line)
    if pair is not None:
        value = pair.group(2).strip().lstrip("-\u2013\u2014").strip()
        if value:
            return value
    return line.strip()


def load_type_block(text: str | None, labels: set[str], markers: dict[str, str]
                    ) -> dict[str, tuple[str, str]] | None:
    """post196: ``{layer: (value, next line)}`` for a cell holding ONE "<label>:" line
    (no value) followed by layer headings, each with its strategy on the next non-empty
    line; ``next line`` is the line right after that value ("" at a blank / heading /
    the end), so a caller can refuse a layer stating two strategies. None = no block, or
    the cell states the block or a layer twice."""
    lines = [line.strip() for line in (text or "").split("\n")]
    starts = [i for i, line in enumerate(lines)
              if (pair := _PAIR_RE.match(line)) is not None
              and normalize_label(pair.group(1)) in labels
              and not pair.group(2).strip().strip("-\u2013\u2014").strip()]
    if len(starts) != 1:
        return None
    out: dict[str, tuple[str, str]] = {}
    current: str | None = None
    i = starts[0] + 1
    while i < len(lines):
        line = lines[i]
        if not line:
            i += 1
            continue
        layer = _layer_heading(line, markers)
        if layer is not None:
            if layer in out or current is not None:
                return None             # a layer twice, or a heading with no line
            current = layer
            i += 1
            continue
        if current is None:
            break                       # the block ended
        following = lines[i + 1] if i + 1 < len(lines) else ""
        if following and _layer_heading(following, markers) is not None:
            following = ""
        out[current] = (_block_line_value(line), following)
        current = None
        i += 1
    return out or None


def canonical_strategy(value: str, synonyms: dict[str, str] | None,
                       leading: bool = False) -> tuple[str | None, str]:
    """``(strategy, rest)``: the cell as one of the canonical strategies or a configured
    synonym (the cell as written, or without a trailing parenthetical); with
    ``leading`` (post196, a Load Type block line) also a value that STARTS with one
    ("Upsert using keys ..." -> Upsert, rest "using keys ..."). (None, "") otherwise."""
    from codegen.resolve.gapfill import strategy_reading

    return strategy_reading(value, synonyms or {}, leading=leading)


def _place_load_type_blocks(profile: FrdLayoutProfile, content: DocxContent,
                            config: FrdExtractorConfig) -> FrdLayoutProfile:
    """post196: a single-feed FRD whose Solution Requirements state the load strategy in
    a "Load Type:" block (``load_type_block_labels``; STG / STD headings,
    ``target_schema_markers``) - the stage / standard strategy is placed at the first
    requirement stating it when EVERY requirement stating it reads the same strategy;
    disagreeing requirements, or a layer with two strategy lines, place nothing (a
    note, the field stays open). Never over a field another label placed."""
    labels = LabelSet(config.load_type_block_labels)
    feeds = {f.feed_index for f in profile.fields.values()} | {
        u.feed_index for u in profile.unresolved}
    if not labels or feeds - {0}:
        return profile
    markers = _markers(config)
    sections = {ref.table: ref.section for ref in profile.sections}
    fields = dict(profile.fields)
    confidence = dict(profile.confidence)
    notes = list(profile.notes)
    for layer in ("stage", "standard"):
        path = f"feeds[0].{layer}_target.load_strategy"
        if path in fields:
            continue
        hits = []
        refused = []
        for t, rows in enumerate(content.tables):
            if sr_signal(t, rows, content, config) is None:
                continue
            for r, row in enumerate(rows):
                for c in range(1, len(row)):
                    if not row[c - 1].strip() or (t, r, c) in content.nested:
                        continue
                    block = load_type_block(row[c], labels, markers)
                    if block is None or layer not in block:
                        continue
                    value, following = block[layer]
                    strategy, _rest = canonical_strategy(
                        value, config.load_strategy_synonyms, leading=True)
                    again, _r = canonical_strategy(
                        _block_line_value(following) if following else "",
                        config.load_strategy_synonyms, leading=True)
                    if strategy is None or again is not None:
                        refused.append((t, r, c))
                        continue
                    hits.append((t, r, c, strategy))
        where = ", ".join(f"table {t} row {r} col {c}" for t, r, c, *_x in hits + refused)
        if refused or len({h[3] for h in hits}) > 1:
            notes.append(f"{path}: {len(hits) + len(refused)} Load Type block(s) state it "
                         f"differently or unreadably ({where}) - not placed")
            continue
        if not hits:
            continue
        t, r, c, _strategy_read = hits[0]
        label = next(pair.group(1).strip() for line in content.tables[t][r][c].split("\n")
                     if (pair := _PAIR_RE.match(line.strip())) is not None
                     and normalize_label(pair.group(1)) in labels)
        fields[path] = FrdFieldSource(table=t, row=r, col=c - 1, value_col=c,
                                      label=content.tables[t][r][c - 1].strip(),
                                      section=sections.get(t), inline_label=label,
                                      block_layer=layer, feed_index=0)
        confidence[path] = 1.0
        notes.append(f"{path}: placed at a Load Type block ({where}; {len(hits)} "
                     "requirement(s) agree)")
    unresolved = [u for u in profile.unresolved if u.field not in fields]
    return profile.model_copy(update={"fields": fields, "confidence": confidence,
                                      "notes": notes, "unresolved": unresolved})


_ANGLE_NAME_RE = re.compile(r"^<\s*([^<>\n]+?)\s*>")
_EXTENSION_RE = re.compile(r"\.[A-Za-z0-9]{2,4}$")


def requirement_file_names(content: DocxContent, config: FrdExtractorConfig
                           ) -> list[tuple[str, int, int]]:
    """post196: ``(name, table, row)`` per Solution Requirement table whose
    ``requirement_file_name_labels`` row's cell OPENS with an angle-bracketed file name
    ending in an extension ("<NAME_MMDDYYYY.csv> will be received ..."); the name as
    written between the brackets. A requirement with two such rows names none."""
    wanted = LabelSet(config.requirement_file_name_labels)
    out: list[tuple[str, int, int]] = []
    if not wanted:
        return out
    for t, rows in enumerate(content.tables):
        if sr_signal(t, rows, content, config) is None:
            continue
        found = []
        for r, row in enumerate(rows):
            if len(row) < 2 or normalize_label(row[0]) not in wanted:
                continue
            first = next((line.strip() for line in row[1].split("\n") if line.strip()), "")
            match = _ANGLE_NAME_RE.match(first)
            if match and _EXTENSION_RE.search(match.group(1)):
                found.append((match.group(1), t, r))
        if len(found) == 1:
            out.append(found[0])
    return out


def requirement_load_type_keys(content: DocxContent, config: FrdExtractorConfig
                               ) -> list[tuple[str | None, str, int, int]]:
    """post197: ``(file name | None, keys, table, row)`` per Solution Requirement whose
    Load Type block line names its merge columns after a ``load_type_key_phrases``
    phrase ("Upsert using keys A, B" -> "A, B"); ``file name`` = the requirement's own
    (:func:`requirement_file_names`). A requirement whose layers name different keys
    names none."""
    labels = LabelSet(config.load_type_block_labels)
    phrases = sorted((normalize_label(p) for p in config.load_type_key_phrases),
                     key=len, reverse=True)
    if not labels or not phrases:
        return []
    markers = _markers(config)
    files = {t: name for name, t, _r in requirement_file_names(content, config)}
    out: list[tuple[str | None, str, int, int]] = []
    for t, rows in enumerate(content.tables):
        if sr_signal(t, rows, content, config) is None:
            continue
        found: dict[str, tuple[int, int]] = {}
        for r, row in enumerate(rows):
            for c in range(1, len(row)):
                block = load_type_block(row[c], labels, markers) if row[c - 1].strip() else None
                for value, _following in (block or {}).values():
                    _strategy_read, rest = canonical_strategy(
                        value, config.load_strategy_synonyms, leading=True)
                    words = rest.split()
                    for phrase in phrases:
                        count = len(phrase.split())
                        if (len(words) > count
                                and normalize_label(" ".join(words[:count])) == phrase):
                            found.setdefault(" ".join(words[count:]).strip(), (r, c))
                            break
        if len(found) == 1:
            (keys, (r, _c)), = found.items()
            out.append((files.get(t), keys, t, r))
    return out


_REQUIRED_PATHS = ("feed_name", "source_system", "file_format", "frequency", "lobs", "domain",
                   "stage_target.schema", "stage_target.tables", "stage_target.load_strategy",
                   "standard_target.load_strategy")


_PROSE_REASON = ("the FRD is prose (no table): no label places this field; another "
                 "document fills it or the person answers it")


def _with_unresolved(profile: FrdLayoutProfile, unresolved: list[FrdUnresolved],
                     feed_count: int,
                     reason: str = "no label in the document maps to this field"
                     ) -> FrdLayoutProfile:
    out = list(unresolved)
    for feed_index in range(feed_count):
        for path in _REQUIRED_PATHS:
            key = f"feeds[{feed_index}].{path}"
            if key not in profile.fields and f"{key}#fallback" not in profile.fields:
                out.append(FrdUnresolved(field=key, feed_index=feed_index, reason=reason))
    return profile.model_copy(update={"unresolved": out})


# ------------------------------------------------------------------ reading


def _value(content: DocxContent, source: FrdFieldSource, config: FrdExtractorConfig) -> str:
    rows = content.tables[source.table]
    if source.value_col is None or source.value_col >= len(rows[source.row]):
        return ""
    text = rows[source.row][source.value_col].strip()
    if source.block_layer is not None:
        markers = _markers(config)
        block = load_type_block(text, LabelSet([source.inline_label or ""]), markers)
        return (block or {}).get(source.block_layer, ("", ""))[0]
    if source.inline_label is not None:
        text = next((value for label, value in labelled_pairs(text, config)
                     if normalize_label(label) == normalize_label(source.inline_label)), "")
    # A placeholder ("None", "N/A" …) is a stated blank, not a value.
    if normalize_label(text) in {normalize_label(b) for b in config.blank_values}:
        return ""
    return text


# ---------------------------------------------------- M7: refused cell shapes

_HEADING_LINE_RE = re.compile(r"^\s*([^=:\n]{2,80}?):\s*$")
_LABEL_VALUE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 /_()-]{0,40}?)\s*[=:]\s*(.+?)\s*$")
_PREFIXED_RE = re.compile(r"^\s*([^=\n]{1,40}?)\s*=\s*(.+)$", re.S)
_FILE_LIKE_RE = re.compile(r"(\.[a-z0-9]{2,4}$|[*?]|yyyy|ccyy|mmdd)", re.IGNORECASE)


def _truncate(text: str, limit: int) -> str:
    text = text.replace("\r", "")
    return text if len(text) <= limit else text[:limit] + "…"


def _pointer_target(text: str, phrases: list[str]) -> str | None:
    """The clause a pointer sentence names ("the File Details tab of the
    mapping document"), or None when no phrase matches."""
    lowered = text.lower()
    for phrase in phrases:
        at = lowered.find(phrase.lower())
        if at < 0:
            continue
        clause = re.sub(r"\s+", " ", text[at + len(phrase):]).strip(" .:;,")
        clause = re.split(r"\battached\b|\.\s", clause, maxsplit=1)[0].strip(" .:;,")
        return clause or phrase
    return None


def _nested_rows(rows: list[list[str]], header_words: list[str]) -> tuple[list[str], list]:
    """(headers, StructuredRow list) — the first row is a header when one of
    its cells is a header word and none is file-like."""
    from codegen.contracts.frd import StructuredRow

    words = LabelSet(header_words)
    headers: list[str] = []
    body = rows
    if rows and any(normalize_label(c) in words for c in rows[0]) and not any(
            _FILE_LIKE_RE.search(c) for c in rows[0]):
        headers = [c.strip() for c in rows[0]]
        body = rows[1:]
    names: list[str] = []
    for i in range(max((len(r) for r in rows), default=0)):
        name = headers[i] if i < len(headers) and headers[i] else f"col{i + 1}"
        while name in names:                      # duplicate headers ("FileName" twice)
            name = f"{name}_{names.count(name) + 1}"
        names.append(name)
    out = []
    for row in body:
        cells = [c.strip() for c in row]
        if not any(cells):
            continue
        keyed = {names[i]: c for i, c in enumerate(cells)}
        # The row's key is its file name when a cell looks like one (the
        # Object Name table keys on the vendor otherwise), else column 1.
        key = next((c for c in cells if _FILE_LIKE_RE.search(c)), cells[0])
        out.append(StructuredRow(key=key, values=keyed))
    return headers, out


def _per_file_blocks(text: str, labels: dict[str, str]) -> list:
    """Blocks introduced by a heading line ("<File> file Ingestion from
    <Src>:") holding "Label = value" / "Label: value" lines; labels are read
    with the synonym table (unknown labels keep their own spelling)."""
    from codegen.contracts.frd import StructuredRow

    blocks: list = []
    current: StructuredRow | None = None
    for line in text.split("\n"):
        if not line.strip():
            continue
        heading = _HEADING_LINE_RE.match(line)
        if heading:
            current = StructuredRow(key=heading.group(1).strip(), values={})
            blocks.append(current)
            continue
        pair = _LABEL_VALUE_RE.match(line)
        if pair and current is not None:
            key = labels.get(normalize_label(pair.group(1))) or pair.group(1).strip()
            current = current.model_copy(update={"values": {**current.values,
                                                            key: pair.group(2).strip()}})
            blocks[-1] = current
    return [b for b in blocks if b.values]


def _block_pairs(value: str) -> list[tuple[str | None, str]]:
    """(label, value) pairs of a multi-line block. Two spellings, freely
    mixed: ``Label: value`` on one line, and the STANZA the real pair-1 cell
    uses — a ``Label:`` line, then its value(s) on the following line(s). A
    line under no label is a (None, value) pair."""
    pairs: list[tuple[str | None, str]] = []
    pending: str | None = None
    for line in value.split("\n"):
        text = line.strip()
        if not text:
            continue
        label, sep, rest = text.partition(":")
        if sep and label.strip() and not rest.strip():
            pending = label.strip()                    # "Label:" — the value follows
            continue
        if sep and label.strip() and rest.strip() and not _FILE_LIKE_RE.search(label):
            pairs.append((label.strip(), rest.strip()))
            pending = None
            continue
        pairs.append((pending, text))
    return pairs


def _table_pairs(nested: list[list[str]], names: set[str]) -> list[tuple[str | None, str]] | None:
    """(label, value) pairs of a nested label | value table: two columns, the
    first holding labels (no header row), or a header row whose columns are
    labels (each body cell a pair under its header). None for anything else
    — a several-column table with one row per FILE keeps the M7 reading."""
    rows = [[c.strip() for c in row] for row in nested if any(c.strip() for c in row)]
    if not rows:
        return None
    header = [normalize_label(c.rstrip(":")) for c in rows[0]]
    if len(rows) == 2 and all(h in names for h in header if h) and any(header):
        # A header row of labels over ONE body row.
        return [(rows[0][i].rstrip(":").strip(), cell) for i, cell in enumerate(rows[1]) if cell]
    if all(len([c for c in row if c]) <= 2 and len(row) >= 2 for row in rows) and any(
            normalize_label(row[0].rstrip(":")) in names for row in rows):
        return [(row[0].rstrip(":").strip() or None, row[1]) for row in rows if row[1]]
    return None


def parse_object_name_block(value: str, nested: list[list[str]] | None,
                            config: FrdExtractorConfig):
    """``(feed name | None, StructuredRows of files)`` for an Object Name cell
    that is a BLOCK — a nested label | value table or several lines — else
    None. The feed name is the value under a ``feed_name`` label; a file is
    the value under a ``file_name`` label, or any file-like value under
    another label (the real cell labels each file with its line of
    business). Nothing else in the block becomes a value."""
    from codegen.contracts.frd import StructuredRow

    labels = config.object_name_labels
    feed_labels = LabelSet(labels.get("feed_name", []))
    file_labels = LabelSet(labels.get("file_name", []))
    if nested:
        pairs = _table_pairs(nested, feed_labels | file_labels)
    elif "\n" in value:
        pairs = _numbered_items(value) or _block_pairs(value)
    else:
        pairs = None
    if not pairs:
        return None
    feed_name: str | None = None
    files: list = []
    for label, text in pairs:
        key = normalize_label(label) if label else ""
        single = "\n" not in text and len(text) <= _FEED_NAME_MAX
        # post235: a numbered item is one file per line - its name may hold a space
        spaced_ok = bool(label) and _NUMBERED_ITEM_RE.fullmatch(f"{label} x") is not None
        if key in feed_labels and single and not _FILE_LIKE_RE.search(text):
            feed_name = feed_name or text
        elif (label and (key in file_labels or _FILE_LIKE_RE.search(text))
              and (spaced_ok or " " not in text)):
            # Only a LABELLED value: a flattened table ("Vendor / FileName /
            # VENDOR_A / x.csv", one cell per line) has no label to read by and
            # keeps the M7 refusal.
            files.append(StructuredRow(key=text, values={"label": label}))
    if feed_name is None and not files:
        return None
    return feed_name, files


_FEED_NAME_MAX = 80

# post235 (a tester's FRD: "1) <file>.csv" / "2) <file>.csv" in one Object Name cell): a
# numbered item line - the number with ")" or "." is its label.
_NUMBERED_ITEM_RE = re.compile(r"\s*(\d{1,2}[).])\s+(\S.*?)\s*")


# post236: "[n)] <file label> - <value>" - a dash with a space on each side (an en / em dash
# too), so a hyphenated name ("z-use-pr") is never cut.
_PER_FILE_LINE_RE = re.compile(r"\s*(?:\d{1,2}[).]\s+)?(\S.{0,59}?)\s+[-\u2013\u2014]\s+(\S.*?)\s*")


def per_file_lines(value: str) -> list | None:
    """``StructuredRow``s (key = the line's label, values = {"value": ...}) when EVERY
    non-blank line of the cell is ``[n)] <label> - <value>`` with two or more different
    labels, else None (one line, or any other line, is the cell's ordinary reading)."""
    from codegen.contracts.frd import StructuredRow

    lines = [line for line in value.split("\n") if line.strip()]
    found = [_PER_FILE_LINE_RE.fullmatch(line) for line in lines]
    if len(lines) < 2 or not all(found):
        return None
    labels = [m.group(1).strip() for m in found]
    if len({label.lower() for label in labels}) != len(labels):
        return None
    return [StructuredRow(key=label, values={"value": m.group(2)})
            for label, m in zip(labels, found, strict=True)]


def _numbered_items(value: str) -> list[tuple[str, str]] | None:
    """``[(label, text)]`` when EVERY non-blank line of the cell is a numbered item
    (``1) x`` / ``2. y``, numbered 1, 2, ... in order), else None - a cell mixing items
    with other lines is read by its other grammars."""
    lines = [line for line in value.split("\n") if line.strip()]
    items = [_NUMBERED_ITEM_RE.fullmatch(line) for line in lines]
    if len(lines) < 2 or not all(items):
        return None
    if [int(m.group(1)[:-1]) for m in items] != list(range(1, len(items) + 1)):
        return None
    return [(m.group(1), m.group(2)) for m in items]


def nested_table_names(rows: list[list[str]], config: FrdExtractorConfig
                       ) -> tuple[list[str], str | None]:
    """post179: (table names, header) of a target-table cell that holds a nested
    table: the values of the column whose header row cell is a
    ``layer_block_labels.table`` spelling ("Target Table"), in row order, each
    once; ([], None) when no header cell names a table column."""
    labels = LabelSet(config.layer_block_labels.get("table", []))
    # post182: the header is the first of the top rows that names a table column
    # AND is no merged title (a title row repeats one text across its cells);
    # values split on the list separators; a second header row (another nested
    # table pooled into the cell) ends the column
    def table_column(cells: list[str]) -> int | None:
        cells = [c.strip() for c in cells]
        column = next((i for i, c in enumerate(cells) if normalize_label(c) in labels), None)
        return column if column is not None and len({c for c in cells if c}) > 1 else None

    found = next(((n, col) for n, row in enumerate(rows[:config.nested_table_header_rows])
                  if (col := table_column(row)) is not None), None)
    if found is None:
        return [], None
    start, column = found
    header = rows[start]
    names: list[str] = []
    for row in rows[start + 1:]:
        cell = row[column].strip() if column < len(row) else ""
        if normalize_label(cell) in labels:
            break
        names += _split(cell, config.list_separators)
    return list(dict.fromkeys(names)), header[column].strip()


def parse_layer_blocks(value: str, config: FrdExtractorConfig) -> dict[str, dict[str, str]] | None:
    """``{"stage": {"table": …, "schema": …}, "standard": {…}}`` for a cell
    holding inline layer blocks (module docstring of the config knob); None
    when the cell has no layer heading. Lines that are neither a heading nor
    a known "Label: value" are ignored — never taken as a table name."""
    words = {normalize_label(w) for w in config.layer_block_heading_words}
    if not value or not words:
        return None
    markers = _markers(config)
    labels = LabelTable((normalize_label(s), slot) for slot, spellings in
                        config.layer_block_labels.items() for s in spellings)
    blocks: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in value.split("\n"):
        text = line.strip()
        if not text:
            continue
        heading = normalize_label(text.rstrip(":")).split(" ")
        if len(heading) == 2 and heading[0] in markers and heading[1] in words:
            current = markers[heading[0]]
            blocks.setdefault(current, {})
            continue
        pair = _PAIR_RE.match(text)
        if pair and current is not None:
            slot = labels.get(normalize_label(pair.group(1)))
            if slot is not None and pair.group(2).strip():
                blocks[current].setdefault(slot, pair.group(2).strip())
    return blocks or None


def classify_cell(content: DocxContent, source: FrdFieldSource, field: str, value: str,
                  config: FrdExtractorConfig, labels: dict[str, str],
                  own_keys: set[str]):
    """The StructuredValue a single-line field's cell amounts to, or None
    when the cell is an ordinary scalar. Order: nested table → pointer →
    label-prefixed → per-file blocks → remaining line break."""
    from codegen.contracts.frd import StructuredValue

    if field not in config.single_line_fields:
        return None
    base = {"table": source.table, "row": source.row, "col": source.value_col or source.col,
            "label": source.label,
            "text": _truncate(value, config.structured_text_max_chars)}
    nested = content.nested.get((source.table, source.row, source.value_col or source.col))
    if field == "feed_name" and (nested or value):
        # M9.1b: a BLOCK Object Name cell is read per line / row.
        block = parse_object_name_block(value, nested, config)
        if block is not None:
            feed_name, files = block
            return StructuredValue(kind="labelled_files", rows=files, feed_name=feed_name,
                                   **base)
    if nested:
        headers, rows = _nested_rows(nested, config.nested_table_header_words)
        return StructuredValue(kind="nested_table", headers=headers, rows=rows, **base)
    if not value:
        return None
    if field.endswith("_target.schema") and parse_layer_blocks(value, config):
        return None          # an inline layer block: parsed per layer by read_frd
    target = _pointer_target(value, config.pointer_phrases)
    if target is not None:
        return StructuredValue(kind="pointer", target=target, **base)
    prefixed = _PREFIXED_RE.match(value)
    if prefixed and labels.get(normalize_label(prefixed.group(1))) not in own_keys:
        return StructuredValue(kind="label_prefixed", prefix_label=prefixed.group(1).strip(),
                               **base)
    blocks = _per_file_blocks(value, labels)
    if blocks:
        return StructuredValue(kind="per_file_blocks", rows=blocks, **base)
    if "\n" in value:
        return StructuredValue(kind="multiline", **base)
    return None


# 2026-10-13 (pair_12, CAQH): one cell states BOTH labels, on two lines —
# "Domain: Member\nSub Domain: Third Party Liability". "Sub Domain" is tried
# first at each position, and a bare "domain" never matches inside "subdomain".
# post207 (the tester's FRD): a hyphen / en dash after the label separates too -
# "Domain -<value>" / "Subdomain-<value>".
_DOMAIN_LABEL_RE = re.compile(r"(?i)(?<![a-z])(sub[\s_-]*domain|domain)\s*[:=\-\u2013]")


def split_domain_labels(text: str | None) -> tuple[str | None, str | None] | None:
    """``(domain, sub domain)`` when the cell carries a ``Domain:`` AND a
    ``Sub Domain:`` label (any case; ``Sub-Domain`` / ``Subdomain`` /
    ``Sub_Domain``; ``:``, ``=``, ``-`` or an en dash (post207); any separator between
    them, either order);
    None for any other cell — a plain value reads as before."""
    if not text:
        return None
    marks = list(_DOMAIN_LABEL_RE.finditer(text))
    kinds = ["domain" if m.group(1).lower() == "domain" else "sub_domain" for m in marks]
    if sorted(kinds) != ["domain", "sub_domain"]:
        return None
    values: dict[str, str | None] = {}
    for index, (mark, kind) in enumerate(zip(marks, kinds, strict=True)):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        values[kind] = text[mark.end():end].strip(" \t\r\n;,|/") or None
    return values["domain"], values["sub_domain"]


def split_labelled_lines(text: str | None, line_labels: dict[str, list[str]]
                         ) -> tuple[list[tuple[str, str, str]], list[str]] | None:
    """``(found, ignored)`` for a multi-line cell that is NOTHING but ``<label>: <value>``
    lines: ``found`` = ``[(field, label as written, value), …]`` for the lines whose
    labels are ``line_labels`` spellings (field -> labels), ``ignored`` = the labels as
    written of the other lines (post175, Soham: option B - a known line is read, an
    unknown one is skipped and flagged, never guessed). None for any other cell - a line
    without a label (prose), a known field twice, a single line, no known line - it
    reads as before."""
    lines = [line for line in (text or "").splitlines() if line.strip()]
    if len(lines) < 2:
        return None
    lookup = LabelTable((normalize_label(label), field)
                        for field, labels in line_labels.items() for label in labels)
    found: list[tuple[str, str, str]] = []
    ignored: list[str] = []
    for line in lines:
        match = _PAIR_RE.match(line)
        if match is None:
            return None                      # an unlabelled line: prose, never split
        field = lookup.get(normalize_label(match.group(1)))
        if field is None:
            ignored.append(match.group(1).strip())
            continue
        if any(f == field for f, _l, _v in found):
            return None
        found.append((field, match.group(1).strip(), match.group(2).strip()))
    return (found, ignored) if found else None


def labelled_cell_lines(text: str | None, line_labels: dict[str, list[str]]
                        ) -> list[tuple[str, str, str]] | None:
    """post168: the known ``(field, label as written, value)`` lines of a cell of
    ``<label>: <value>`` lines (``split_labelled_lines``), else None."""
    split = split_labelled_lines(text, line_labels)
    return split[0] if split else None


def _lobs_and_table(content: DocxContent, profile: FrdLayoutProfile, prefix: str, text: str,
                    frd_config, flags: list[str], cell_of) -> tuple[list[str], list[dict]]:
    """The feed's LOBs. 2026-10-14 (D1 pair_12): a LOB cell holding a Region /
    LOB table (a nested table, or flattened one cell per line under its header
    row) is read as rows — ``lobs`` = its LOB column's distinct codes, the rows
    kept for the resolver to key each file to ONE LOB. Else the cell's list."""
    from codegen.resolve.files import lob_column, lob_table_from_lines, lob_table_from_rows

    source = profile.fields.get(f"{prefix}.lobs")
    nested = (content.nested.get((source.table, source.row, source.col))
              if source is not None else None)
    table = lob_table_from_rows(nested, frd_config.lob_table_lob_headers) if nested else []
    if not table:
        table = lob_table_from_lines(_split(text, ["\n"]), frd_config.lob_table_lob_headers,
                                     [*frd_config.lob_table_plan_headers,
                                      *frd_config.lob_table_region_headers])
    column = lob_column(table, frd_config.lob_table_lob_headers)
    if column is None:
        return _split(text, frd_config.list_separators), []
    lobs = list(dict.fromkeys(row[column] for row in table if row.get(column)))
    flags.append(f"frd_lob_table:{prefix}.lobs — the {cell_of(f'{prefix}.lobs')} cell is a "
                 f"table ({', '.join(table[0])}; {len(table)} row(s)): the LOBs are its "
                 f"{column} column ({len(lobs)} distinct); each file takes ONE row's LOB, "
                 "keyed by the file name at resolve time — the table is never a cell value")
    return lobs, table


def _split(text: str, separators: list[str]) -> list[str]:
    if not text:
        return []
    parts = re.split("|".join(re.escape(s) for s in separators), text)
    return [p.strip() for p in parts if p.strip()]


def _parse_target_schema(text: str, config: FrdExtractorConfig) -> tuple[
        tuple[str | None, str | None], tuple[str | None, str | None]]:
    """"STG: a.b; STD: c.d" → ((a, b), (c, d)); "a.b (stage), c.d (standard)"
    the same (Chunk B: the layer marker in parentheses AFTER the value);
    "x / y" → stage x, standard y; a single value → stage only. Each part
    splits on its last '.' into catalog.schema; a part without '.' is a
    schema."""
    def _part(value: str | None) -> tuple[str | None, str | None]:
        if not value:
            return None, None
        value = value.strip().rstrip(";,")
        if "." in value:
            catalog, _, schema = value.rpartition(".")
            return catalog.strip() or None, schema.strip() or None
        return None, value
    stage = standard = None
    for marker in config.target_schema_markers.get("stage", []):
        match = re.search(rf"(?i)\b{re.escape(marker)}\s*:\s*([^\s;,]+)", text)
        if match:
            stage = match.group(1)
            break
    for marker in config.target_schema_markers.get("standard", []):
        match = re.search(rf"(?i)\b{re.escape(marker)}\s*:\s*([^\s;,]+)", text)
        if match:
            standard = match.group(1)
            break
    if stage is None and standard is None:
        for layer in ("stage", "standard"):
            for marker in config.target_schema_markers.get(layer, []):
                match = re.search(rf"(?i)([^\s;,()]+)\s*\(\s*{re.escape(marker)}\s*\)", text)
                if match:
                    if layer == "stage":
                        stage = match.group(1)
                    else:
                        standard = match.group(1)
                    break
    if stage is None and standard is None:
        parts = _split(text, config.target_schema_separators)
        stage = parts[0] if parts else None
        standard = parts[1] if len(parts) > 1 else None
    return _part(stage), _part(standard)


CADENCE_RE = re.compile(r"\b(daily|weekly|monthly|quarterly|yearly|annual(?:ly)?)\b",
                        re.IGNORECASE)
_MENTION_LIMIT = 12
_MENTION_CHARS = 120


def frequency_mentions(content: DocxContent) -> list[str]:
    """Every sentence of the document that names a cadence, with where it
    sits ("'Frequency of data refresh – Monthly Run' (FRD paragraph 229)"):
    body paragraphs first, then table cells; distinct texts, bounded. The
    FREQUENCY normaliser compares their tokens with the delivery statement."""
    found: list[str] = []
    seen: set[str] = set()
    sources = [(f"FRD paragraph {i}", text) for i, (_t, text) in enumerate(content.paragraphs)]
    sources += [(f"FRD table {t} row {r}", cell) for t, table in enumerate(content.tables)
                for r, row in enumerate(table) for cell in row]
    for where, text in sources:
        for sentence in re.split(r"(?<=[.;])\s+|\n+", text or ""):
            sentence = " ".join(sentence.split())
            key = sentence.lower()
            if not sentence or key in seen or not CADENCE_RE.search(sentence):
                continue
            seen.add(key)
            shown = (sentence if len(sentence) <= _MENTION_CHARS
                     else sentence[:_MENTION_CHARS] + "…")
            found.append(f"{shown!r} ({where})")
            if len(found) >= _MENTION_LIMIT:
                return found
    return found


def read_frd(content: DocxContent, profile: FrdLayoutProfile, config: Config, *,
             document_name: str, generated_date: str, contract_name: str | None = None
             ) -> FrdContract:
    frd_config = config.extractor.frd
    evidence: dict[str, FieldEvidence] = {}
    ambiguities: list[str] = []
    structured: dict = {}
    labels = label_lookup(frd_config.labels)
    mentions = frequency_mentions(content)
    # post168: values another field's cell states on its own labelled line
    # (path -> (value, evidence)), and the flags saying which cell was read so
    cell_lines: dict[str, tuple[str, FieldEvidence]] = {}
    line_flags: list[str] = []
    line_labels = line_field_labels(frd_config)
    blank_words = {normalize_label(b) for b in frd_config.blank_values}

    def scan_cell_lines(prefix: str) -> None:
        """post172: before a feed's fields are read, every single-value cell that is
        nothing but labelled lines lends its OTHER lines to their fields (read only
        where a field's own row is absent or blank - see get)."""
        for field in _LINE_FIELDS:
            for path in (f"{prefix}.{field}", f"{prefix}.{field}#fallback"):
                source = profile.fields.get(path)
                if source is None:
                    continue
                lines = labelled_cell_lines(_value(content, source, frd_config), line_labels)
                for line_field, label, text in lines or []:
                    if line_field == field:
                        continue
                    cited = FieldEvidence(
                        table=source.table, row=source.row, col=source.col,
                        label=source.label, section=source.section, inline_label=label,
                        source=profile.source)
                    if cell_lines.setdefault(f"{prefix}.{line_field}", (text, cited)) == (
                            text, cited):
                        line_flags.append(
                            f"frd_labelled_lines:{prefix}.{line_field} — the table "
                            f"{source.table} row {source.row} ({source.label!r}) cell states "
                            f"it on its {label!r} line (read where the field's own row is "
                            "absent or blank)")

    def from_cell_line(path: str) -> str | None:
        """The value a labelled line of ANOTHER field's cell states for ``path``."""
        hit = cell_lines.get(path)
        if hit is None:
            return None
        evidence[path] = hit[1]
        blank = {normalize_label(b) for b in frd_config.blank_values}
        return None if normalize_label(hit[0]) in blank else hit[0]

    def get(path: str) -> str:
        value = _get(path)
        if path in cell_lines and not path.endswith("#fallback"):
            line = cell_lines[path][0]
            if not value:
                # post172: the field's own row is absent or blank - another cell's line
                return from_cell_line(path) or ""
            if normalize_label(line) != normalize_label(value) and \
                    normalize_label(line) not in blank_words:
                line_flags.append(f"frd_cell_line_conflict:{path} — the field's own row "
                                  f"states {value!r}, a labelled line of another cell "
                                  f"{line!r}; the row is kept")
        return value

    def _get(path: str) -> str:
        source = profile.fields.get(path)
        if source is None:
            return ""
        value = _value(content, source, frd_config)
        evidence[path] = FieldEvidence(
            table=source.table, row=source.row, col=source.col, label=source.label,
            section=source.section, inline_label=source.inline_label, source=profile.source)
        clean = path.split("#", 1)[0]
        field = clean.split(".", 1)[1] if "." in clean else clean
        if source.inline_label is not None and value:
            cell = content.tables[source.table][source.row][source.value_col or source.col]
            if normalize_label(source.inline_label) not in {
                    normalize_label(label) for label, _v in _inline_pairs(cell, frd_config)}:
                # post192: one labelled line of a longer cell (placed, or answered)
                line_flags.append(f"frd_line_located:{clean} — read from the table "
                                  f"{source.table} row {source.row} ({source.label!r}) cell's "
                                  f"{source.inline_label!r} line; the rest of the cell is "
                                  "not read for it")
        own = {k for k, v in {**_SCALAR_FIELDS, **FALLBACK_FIELDS}.items() if v == field}
        if field == "domain":
            own |= {"domain_subdomain", "domain"}
        if field in ("domain", "sub_domain") and split_domain_labels(value):
            return value            # two labelled lines: split where the feed is built
        split = split_labelled_lines(value, line_labels) if field in _LINE_FIELDS else None
        lines = split[0] if split else None
        if split and split[1]:
            # post175 (option B): a line no field knows is skipped - the reviewer sees it
            line_flags.append(
                f"frd_cell_line_ignored:{clean} — the table {source.table} row {source.row} "
                f"({source.label!r}) cell's line(s) " + ", ".join(repr(x) for x in split[1])
                + " not read: no field knows that label (learned labels: the App's card)")
        if lines and any(f == field for f, _l, _v in lines):
            # post168: each labelled line to its own field, the label as written cited
            # (post172: the other lines were lent to their fields by scan_cell_lines)
            for line_field, label, text in lines:
                if line_field == field:
                    evidence[path] = evidence[path].model_copy(update={"inline_label": label})
                    value = text
            line_flags.append(
                f"frd_labelled_lines:{clean} — the table {source.table} row {source.row} "
                f"({source.label!r}) cell states {len(lines)} '<label>: <value>' lines, read "
                "one per field: " + ", ".join(f"{f} ({label!r})" for f, label, _v in lines))
            blank = {normalize_label(b) for b in frd_config.blank_values}
            return "" if normalize_label(value) in blank else value
        refused = classify_cell(content, source, field, value, frd_config, labels, own)
        if refused is not None:
            structured[clean] = refused
            detail = {"pointer": f" → {refused.target}",
                      "label_prefixed": f" (label {refused.prefix_label!r} is not the field)",
                      "nested_table": f" ({len(refused.rows)} nested row(s))",
                      "per_file_blocks": f" ({len(refused.rows)} block(s))",
                      "labelled_files": f" ({len(refused.rows)} '<label>: <file>' line(s))",
                      "multiline": ""}[refused.kind]
            ambiguities.append(f"frd_{refused.kind}:{clean}{detail} — table {source.table} "
                               f"row {source.row}; unstated, resolved from the other documents")
            return ""
        if not value:
            ambiguities.append(f"{path}: label {source.label!r} present, value blank "
                               f"(table {source.table} row {source.row})")
        return value

    landing_labels = {normalize_label(x) for x in frd_config.landing_line_labels}

    def _blank_note(text: str) -> bool:
        # post189 (incident 7): "N/A- The file will land in the ADLS path directly" -
        # a blank word FOLLOWED BY a note states nothing (its '/' is no path).
        t = text.strip()
        for word in frd_config.blank_values:
            if (len(t) > len(word) and t[:len(word)].lower() == word.lower()
                    and not (t[len(word)].isalnum() or t[len(word)] in "/\\_.")):
                return True
        return False

    def _landing_line(path: str, text: str) -> str | None:
        # post189 (incident 6): the cell's "Raw Path:" line (path on the same or the
        # next line), read where the cell is refused whole or carries the label.
        value = _labelled_path(text, landing_labels) if landing_labels else None
        if value is None:
            return None
        others = [m.group(1).strip() for line in text.split("\n")
                  if (m := _PAIR_RE.match(line.strip()))
                  and normalize_label(m.group(1)) not in landing_labels]
        flags.append(f"frd_landing_from_labelled_line:{path} — the {cell_of(path)} cell's "
                     f"labelled landing line states {value!r}"
                     + (f"; its other labelled line(s) {others} not read" if others else ""))
        ambiguities[:] = [a for a in ambiguities if not a.startswith(f"frd_multiline:{path}")]
        return value

    def _folder(path: str, value: str) -> str:
        # post189: a trailing file segment ("<File.extn>") is no folder of the landing.
        pattern = frd_config.landing_file_segment_pattern
        head, sep, last = value.replace("\\", "/").rstrip("/").rpartition("/")
        if pattern and sep and head and re.search(pattern, last.strip()):
            flags.append(f"frd_landing_file_segment:{path} — the landing's last segment "
                         f"{last.strip()!r} names a file, not a folder; dropped")
            return head + "/"
        return value

    def _landing(prefix: str) -> str:
        path = f"{prefix}.landing_location"
        value = _landing_value(prefix)
        return _folder(path, value) if value else value

    archive_labels = LabelSet(frd_config.archive_line_labels)

    def _archive(prefix: str) -> str | None:
        """post212 (tracker #7 / #20): the ADLS Location cell's "Archive Path:" line(s)
        (the path on the same or the next line); several = the FIRST, the main one
        (Soham, 2026-11-19), the others named in a flag."""
        source = profile.fields.get(f"{prefix}.landing_location")
        if not archive_labels or source is None:
            return None
        row = content.tables[source.table][source.row]
        col = source.value_col if source.value_col is not None else source.col + 1
        if col >= len(row):
            return None
        paths = _labelled_paths(row[col], archive_labels, spaced_ok=True)
        if not paths:
            return None
        path = f"{prefix}.archive_location"
        if len({re.sub(r"\s+", "", p).lower() for p in paths}) > 1:
            flags.append(f"frd_archive_main:{path} — the {cell_of(f'{prefix}.landing_location')} "
                         f"cell states {len(paths)} archive paths; the first (the main one) is "
                         f"used: {paths[0]!r}")
        return _folder(path, paths[0])

    def _landing_value(prefix: str) -> str:
        path = f"{prefix}.landing_location"
        primary = get(path)
        source = profile.fields.get(path)
        if source is not None and (primary or path in structured):
            raw = primary or _value(content, source, frd_config)
            labelled = _landing_line(path, raw)
            if labelled:
                primary = labelled
        if primary and _blank_note(primary):
            ambiguities.append(f"{path}: the cell holds {primary!r}, a note that states "
                               "no path; ignored")
            primary = ""
        confirming_key = f"{path}#confirming"
        if confirming_key not in profile.fields:
            return primary
        confirming = get(confirming_key)
        if primary:
            evidence[f"{path} (confirming)"] = evidence.pop(confirming_key)
            return primary
        if confirming and _blank_note(confirming):
            ambiguities.append(f"{path}: the folder-path label holds {confirming!r}, a "
                               "note that states no path; ignored")
            return ""
        if confirming and not re.search(r"[\\/]", confirming):
            # "Inbound" alone is a direction word, not a folder path.
            ambiguities.append(f"{path}: the folder-path label holds {confirming!r}, which "
                               "names no path; ignored")
            return ""
        if confirming:
            evidence[path] = evidence.pop(confirming_key)
        return confirming

    def get_with_fallback(path: str) -> str:
        value = get(path)
        if not value and path in structured and path.endswith(".feed_name"):
            # A nested Object Name table names SEVERAL files: the section's
            # own "Name" row is a section title, not this feed's name — the
            # layout stage names the derived feeds after the STTM stage band.
            return ""
        if not value and f"{path}#fallback" in profile.fields:
            value = get(f"{path}#fallback")
            if value:
                evidence[path] = evidence.pop(f"{path}#fallback")
        return value

    def cell_of(path: str) -> str:
        source = profile.fields.get(path)
        return (f"table {source.table} row {source.row} ({source.label!r})" if source
                else "no label cell")

    def _domain_fields(prefix: str, domain_text: str, domain_parts: list[str]) -> dict:
        labelled, path = split_domain_labels(domain_text), f"{prefix}.domain"
        sub_text = ""
        if labelled is None and len(domain_parts) <= 1:
            sub_text = get(f"{prefix}.sub_domain")
            labelled, path = split_domain_labels(sub_text), f"{prefix}.sub_domain"
        if labelled is None:
            return {"domain": domain_parts[0] if domain_parts else None,
                    "sub_domain": domain_parts[1] if len(domain_parts) > 1 else sub_text or None}
        flags.append(f"frd_domain_labels_split:{prefix} — the {cell_of(path)} cell states "
                     f"'Domain:' and 'Sub Domain:' on one cell: domain {labelled[0]!r}, "
                     f"sub domain {labelled[1]!r}")
        return {"domain": labelled[0], "sub_domain": labelled[1]}

    def _requirement_keys(prefix: str) -> str:
        """post197: the feed's key statement - its own row, else (single-feed FRD) the
        merge columns its Solution Requirements' Load Type lines name: ONE set for all
        -> the statement; sets that differ -> per-file blocks (by each requirement's
        file name) the layout stage gives each derived feed (resolve_structured_fields)."""
        own = get(f"{prefix}.key_statement")
        if own or max(profile.feed_count, 1) != 1:
            return own
        from codegen.contracts.frd import StructuredRow, StructuredValue

        stated = requirement_load_type_keys(content, frd_config)
        keys = list(dict.fromkeys(k for _f, k, _t, _r in stated))
        cells = ", ".join(f"table {t} row {r}" for _f, _k, t, r in stated)
        label = (frd_config.load_type_block_labels or ["Load Type"])[0]
        if len(keys) == 1:
            flags.append(f"frd_load_type_keys:{prefix}.key_statement — {len(stated)} Solution "
                         f"Requirement(s) ({cells}) name the merge columns {keys[0]!r} on "
                         f"their {label!r} line")
            return keys[0]
        if len(keys) > 1 and all(f for f, _k, _t, _r in stated):
            _f, _k, t, r = stated[0]
            structured[f"{prefix}.key_statement"] = StructuredValue(
                kind="per_file_blocks", table=t, row=r, col=1, label=label,
                rows=[StructuredRow(key=f, values={"key": k}) for f, k, _t, _r in stated])
            flags.append(f"frd_load_type_keys:{prefix}.key_statement — {len(stated)} Solution "
                         f"Requirement(s) ({cells}) name {len(keys)} different merge column "
                         "sets; given per derived feed by the requirement's file name")
        return ""

    flags: list[str] = []
    # post214: the error table's "mandatory field missing" code - one per document (every
    # feed's MandatoryColumnCheckRule); several different codes = none, never a pick
    error_rows = mandatory_error_codes(content, frd_config)
    error_code = error_rows[0] if len({c for c, _t, _w in error_rows}) == 1 else None
    if error_rows and error_code is None:
        flags.append(f"frd_mandatory_error_code:feeds[*].mandatory_error_code — the FRD's "
                     f"error table states {len({c for c, _t, _w in error_rows})} different "
                     "codes for a missing mandatory field "
                     f"({'; '.join(w for _c, _t, w in error_rows)}); none is used")
    feeds: list[FrdFeed] = []
    for feed_index in range(max(profile.feed_count, 1)):
        prefix = f"feeds[{feed_index}]"
        scan_cell_lines(prefix)
        feed_name = get_with_fallback(f"{prefix}.feed_name")
        if (profile.family == "F2" and feed_name and f"{prefix}.feed_name" not in profile.fields
                and not _plain_name(feed_name)):
            # Chunk B (cold drill): an F2 "Name" row names the Solution
            # Requirement ("Receive monthly eligibility file"), not the feed:
            # a sentence there leaves the feed unnamed (the layout stage names
            # it after the STTM stage band), flagged below.
            evidence.pop(f"{prefix}.feed_name", None)
            feed_name = ""
        source_system = get_with_fallback(f"{prefix}.source_system")
        domain_text = get(f"{prefix}.domain")
        domain_parts = _split(domain_text, frd_config.domain_separators)
        schema_text = get(f"{prefix}.stage_target.schema")
        tables_text = get(f"{prefix}.stage_target.tables")
        get(f"{prefix}.standard_target.tables")   # same cell; records its evidence
        # M9.3: inline layer blocks ("Staging Layer:" / "Table: …") in either
        # target cell are parsed per layer; no line of one is a table name.
        blocks: dict[str, dict[str, str]] = {}
        for path, cell_text in ((f"{prefix}.stage_target.schema", schema_text),
                                (f"{prefix}.stage_target.tables", tables_text)):
            parsed = parse_layer_blocks(cell_text, frd_config)
            if not parsed:
                continue
            for layer, slots in parsed.items():
                for slot, slot_value in slots.items():
                    blocks.setdefault(layer, {}).setdefault(slot, slot_value)
            stated = "; ".join(f"{layer} {slot}={v!r}" for layer, slots in parsed.items()
                               for slot, v in slots.items())
            flags.append(f"frd_layer_block:{path} — inline layer block in {cell_of(path)}: "
                         f"{stated or 'no labelled value'}; read per layer, never as a table "
                         "name")
        if parse_layer_blocks(schema_text, frd_config):
            schema_text = ""
        (stage_catalog, stage_schema), (std_catalog, std_schema) = _parse_target_schema(
            schema_text, frd_config)
        tables_source = profile.fields.get(f"{prefix}.stage_target.tables")
        nested_tables = (content.nested.get((tables_source.table, tables_source.row,
                                             tables_source.value_col or tables_source.col))
                         if tables_source is not None else None)
        if parse_layer_blocks(tables_text, frd_config):
            tables = [blocks["stage"]["table"]] if blocks.get("stage", {}).get("table") else []
            standard_tables = ([blocks["standard"]["table"]]
                               if blocks.get("standard", {}).get("table") else [])
        elif nested_tables:
            # post179 (a staging run): a "Vendor | Target Table" table inside the
            # cell - the names are its table column's values; a nested table
            # whose header names no table column states none (blank + flagged,
            # the STTM fills them), never its header words or vendor cells.
            tables, header = nested_table_names(nested_tables, frd_config)
            stated = (f"its {header!r} column names {tables}" if tables else
                      f"no column header names a table ({[c.strip() for c in nested_tables[0]]}"
                      "); the tables are unstated")
            flags.append(f"frd_nested_tables:{prefix}.stage_target.tables — the "
                         f"{cell_of(f'{prefix}.stage_target.tables')} cell is a nested "
                         f"table; {stated}")
            standard_tables = list(tables) if std_schema or std_catalog else []
        else:
            tables = _split(tables_text, frd_config.list_separators)
            standard_tables = list(tables) if std_schema or std_catalog else []
        stage_schema = stage_schema or blocks.get("stage", {}).get("schema")
        stage_catalog = stage_catalog or blocks.get("stage", {}).get("catalog")
        std_schema = std_schema or blocks.get("standard", {}).get("schema")
        std_catalog = std_catalog or blocks.get("standard", {}).get("catalog")
        # M9.3: an Object Name cell that lists "<label>: <file>" lines names
        # the feed's FILES, not the feed.
        listed = structured.get(f"{prefix}.feed_name")
        file_name_patterns: list[str] = []
        if listed is not None and listed.kind == "labelled_files":
            file_name_patterns = [row.key for row in listed.rows]
            stated = _stated_pattern(listed.rows, frd_config)
            if stated is not None:
                pattern, label, samples = stated
                flags.append(f"frd_file_pattern_stated:{prefix} — the FRD "
                             f"{cell_of(f'{prefix}.feed_name')} cell's {label!r} line states "
                             f"the file pattern {pattern!r}; the {len(samples)} other file "
                             "name(s) it lists match it - expected file names, not "
                             "separate files")
                file_name_patterns = [pattern]
            if file_name_patterns:
                flags.append(f"file_pattern_from_object_name:{prefix} — the FRD "
                             f"{cell_of(f'{prefix}.feed_name')} cell is a block listing "
                             f"{len(listed.rows)} file(s) under "
                             f"{[row.values.get('label') for row in listed.rows]}; taken as "
                             f"the file name patterns {file_name_patterns}")
            if listed.feed_name and not feed_name:
                # The block's own "Object Name: …" / "Name | …" value — a
                # parsed label value, never the raw block text.
                feed_name = listed.feed_name
                flags.append(f"frd_object_name_block:{prefix} — feed name {feed_name!r} read "
                             f"from a labelled line / row of the "
                             f"{cell_of(f'{prefix}.feed_name')} block")
        elif feed_name and _names_one_file(feed_name):
            # Chunk B (cold drill): a one-line Object Name that IS a file name
            # pattern ("CH_CLAIMS_DAILY_YYYYMMDD.psv") names the feed's FILE,
            # not the feed: taken as its pattern; the feed is named by the
            # section's Name row when that is a plain name, else left unnamed
            # (the layout stage names it after the STTM stage band).
            file_name_patterns = [feed_name]
            object_cell = cell_of(f"{prefix}.feed_name")
            name_row = (get(f"{prefix}.feed_name#fallback")
                        if f"{prefix}.feed_name#fallback" in profile.fields else "")
            flags.append(f"file_pattern_from_object_name:{prefix} — the FRD {object_cell} cell "
                         f"{feed_name!r} is a file name pattern; taken as the file name "
                         "pattern, not the feed name")
            feed_name = name_row if _plain_name(name_row) else ""
            if feed_name:
                evidence[f"{prefix}.feed_name"] = evidence.pop(f"{prefix}.feed_name#fallback")
                flags.append(f"frd_feed_name_from_name_row:{prefix} — feed name {feed_name!r} "
                             f"from the {cell_of(f'{prefix}.feed_name#fallback')} cell")
        # Multi-file FRD: a refused nested table (or multiline / per-file
        # blocks) in the Object Name cell may hold file-like patterns that
        # belong in file_name_patterns.  Split on ';' and newlines; treat
        # CCYY_MM and YYYY_MM as the same pattern.
        if not file_name_patterns and listed is not None:
            file_name_patterns = _extract_patterns_from_structured(listed)
            if file_name_patterns:
                flags.append(
                    f"file_pattern_from_{listed.kind}:{prefix} — the "
                    f"{cell_of(f'{prefix}.feed_name')} cell contains "
                    f"{len(file_name_patterns)} file pattern(s): "
                    f"{file_name_patterns}")
        if not file_name_patterns and max(profile.feed_count, 1) == 1:
            # post196: a single-feed FRD whose Solution Requirements each open their
            # Functional Requirement cell with "<file name.ext>" - those are its files
            named_files = requirement_file_names(content, frd_config)
            names = list(dict.fromkeys(name for name, _t, _r in named_files))
            if names:
                file_name_patterns = names
                cells = ", ".join(f"table {t} row {r}" for _n, t, r in named_files)
                flags.append(f"frd_requirement_file_names:{prefix} — {len(named_files)} "
                             f"Solution Requirement cell(s) ({cells}) open with a file name "
                             f"in angle brackets; taken as the file name patterns {names}")
                if any(any(ch.isspace() for ch in name) for name in names):
                    flags.append(f"frd_file_name_whitespace:{prefix} — a file name as the FRD "
                                 "writes it holds a space; kept as written (check the real "
                                 "file name)")
        rules = []
        n = 0
        while f"{prefix}.validation_rules[{n}]" in profile.fields:
            source = profile.fields[f"{prefix}.validation_rules[{n}]"]
            value = get(f"{prefix}.validation_rules[{n}]")
            if value:
                rules.append(f"{source.label}: {value}" if source.labelled_rule else value)
            n += 1
        strategies = {}
        for layer in ("stage", "standard"):
            path = f"{prefix}.{layer}_target.load_strategy"
            source = profile.fields.get(path)
            value = get(path)
            if source is not None and source.block_layer is not None and value:
                # post196: the strategy line of a requirement's Load Type block
                strategy, rest = canonical_strategy(
                    value, frd_config.load_strategy_synonyms, leading=True)
                flags.append(f"frd_load_type_block:{path} — the table {source.table} row "
                             f"{source.row} ({source.label!r}) cell's {source.inline_label!r} "
                             f"block, {layer} line {value!r}: read as {strategy!r}"
                             + (f"; the rest ({rest!r}) is not read" if rest else ""))
                if strategy is None:
                    ambiguities.append(f"{path}: load strategy {value!r} is not one of "
                                       f"{list(_LOAD_STRATEGIES)}; left null")
                strategies[layer] = strategy
            else:
                strategies[layer] = _strategy(value, path, ambiguities,
                                              frd_config.load_strategy_synonyms)
        stage_strategy, std_strategy = strategies["stage"], strategies["standard"]
        if std_strategy is not None and tables and not standard_tables:
            # post118 (codeflow audit #1): layer scope comes from Load Strategy
            # (CLAUDE.md) — an STD load strategy makes the feed two-layer even when
            # the Target Schema block names no standard schema (it used to be
            # read as stage-only)
            standard_tables = list(tables)
            flags.append(f"frd_standard_from_load_strategy:{prefix} — the FRD "
                         f"{cell_of(f'{prefix}.standard_target.load_strategy')} states the "
                         f"standard load strategy {std_strategy!r} while the Target Schema "
                         "block names no standard schema; the standard layer carries the "
                         "stage table names")
        lobs, lob_table = _lobs_and_table(content, profile, prefix, get(f"{prefix}.lobs"),
                                          frd_config, flags, cell_of)
        named = feed_name or unnamed_feed_name(document_name, feed_index)
        system = source_system or UNSTATED_SOURCE
        for field, value in (("feed_name", named), ("source_system", system)):
            path = f"{prefix}.{field}"
            _require_one_line(path, value, evidence.get(path) or profile.fields.get(path))
        file_format = get(f"{prefix}.file_format") or None    # before its cell's lines
        feeds.append(FrdFeed(
            feed_name=named,
            source_system=system,
            file_name_patterns=file_name_patterns,
            file_format=file_format,
            delimiter=from_cell_line(f"{prefix}.delimiter"),
            record_segments=[],
            frequency=get(f"{prefix}.frequency") or None,
            load_windows_sla=[],
            lobs=lobs,
            lob_table=lob_table,
            **_domain_fields(prefix, domain_text, domain_parts),
            landing_location=_landing(prefix) or None,
            archive_location=_archive(prefix),
            # post212 (tracker #19): the Descriptive section's Description row
            description=get(f"{prefix}.description#descriptive") or None,
            # post214: the error table's code for a missing mandatory field, with the
            # description cell as written and where it is (the IIG cell cites both)
            mandatory_error_code=error_code[0] if error_code else None,
            mandatory_error_source=(f"{error_code[2]}: {error_code[1]!r}"
                                    if error_code else None),
            stage_target=TargetSpec(catalog=stage_catalog, schema=stage_schema, tables=tables,
                                    load_strategy=stage_strategy),
            standard_target=TargetSpec(catalog=std_catalog, schema=std_schema,
                                       tables=standard_tables, load_strategy=std_strategy),
            validation_rules=rules,
            recycle_rule=get(f"{prefix}.recycle_rule") or None,
            history_backfill=None,
            archive_retention=get(f"{prefix}.archive_retention") or None,
            phi_pii_notes=get(f"{prefix}.phi_pii_notes") or None,
            key_statement=_requirement_keys(prefix) or None,
            sttm_reference=get(f"{prefix}.sttm_reference") or None,
            requirement_ids=_split(get(f"{prefix}.requirement_ids"), frd_config.list_separators),
            frequency_mentions=mentions,
        ))
        if not feed_name:
            ambiguities.append(f"{prefix}.feed_name: unsourced (no Object Name / Name label)")
            # Never a silent default (M9.3): the placeholder name is flagged,
            # with the cell that failed to name the feed.
            why = (f"the {cell_of(f'{prefix}.feed_name')} cell is a {listed.kind} value, not a "
                   "name" if listed is not None else
                   f"no Object Name value ({cell_of(f'{prefix}.feed_name')}) and no usable "
                   "Name row")
            flags.append(f"frd_feed_name_unstated:{prefix} — {why}; placeholder "
                         f"{unnamed_feed_name(document_name, feed_index)!r} until the layout "
                         "stage names the feed after the STTM stage band")
        if not source_system:
            ambiguities.append(f"{prefix}.source_system: unsourced (no Data Source / Vendor "
                               "Name label)")
    for item in profile.unresolved:
        ambiguities.append(f"{item.field}: {item.reason}")

    project_name = next((text for index, text in content.paragraphs if index == 0),
                        Path(document_name).stem)
    acd = _acd_items(content, frd_config)
    status = "PASS_WITH_FLAGS" if ambiguities else "PASS"
    sourced = len([k for k in evidence if "#" not in k])
    contract_name = contract_name or f"FRD feed contract extracted from {document_name}"
    _require_one_line("contract_name", contract_name, None)
    return FrdContract(
        contract_name=contract_name,
        generated_from_frd=document_name,
        generated_date=datetime.fromisoformat(generated_date),
        generator=f"codegen extract-frd (docx family {profile.family}, layout "
                  f"source {profile.source})",
        status=status,
        project=ProjectInfo(project_id=None, project_name=project_name,
                            business_context_summary=None),
        in_scope=[],
        out_of_scope=[],
        assumptions_constraints_dependencies=acd,
        feeds=feeds,
        system_interfaces=[],
        open_items=[],
        provenance=Provenance(
            enrichments=[],
            ambiguities=ambiguities,
            grounding=GroundingSummary(strict_checked=sourced, strict_failed=[],
                                       advisory_checked=len(profile.unresolved),
                                       advisory_flagged=[u.field for u in profile.unresolved]),
        ),
        field_provenance={k: v for k, v in evidence.items()
                          if "#" not in k or k.endswith("(confirming)")},
        naming=_naming(content, config),
        layout=FrdLayoutSummary(family=profile.family, source=profile.source,
                                fingerprint=profile.fingerprint,
                                unresolved=[f"{u.field}: {u.reason}" for u in profile.unresolved]),
        structured=_requirement_landing_blocks(content, frd_config, structured, feeds,
                                               ambiguities),
        extraction_flags=[*flags, *dict.fromkeys(line_flags)],
    )


def _requirement_landing_blocks(content: DocxContent, config: FrdExtractorConfig,
                                structured: dict, feeds: list, ambiguities: list) -> dict:
    """post84 (pair_11): ONE feed whose landing is unstated (its ADLS Location
    cell lists several paths, or none) gets the Solution Requirements' own
    landing lines as per-file blocks — the layout stage then gives every
    derived feed the block whose requirement Name names it
    (``layout.resolve.resolve_structured_fields``); nothing is picked here."""
    structured = _requirement_path_blocks(
        content, config, structured, feeds, ambiguities, "landing_location",
        config.requirement_landing_labels, "landing")
    # post208 (the tester's FRDs): each requirement's "Archive Location" line - the
    # stated archive path, compared with the IIG's template shape (never written over it)
    return _requirement_path_blocks(
        content, config, structured, feeds, ambiguities, "archive_location",
        config.requirement_archive_labels, "archive")


def _requirement_path_blocks(content, config, structured: dict, feeds: list,
                             ambiguities: list, field: str, labels: list[str],
                             word: str) -> dict:
    key = f"feeds[0].{field}"
    current = structured.get(key)
    if not labels or len(feeds) != 1 or getattr(feeds[0], field, None) or (
            current is not None and current.kind != "multiline"):
        return structured
    found = requirement_landings(content, config, labels, spaced_ok=field == "archive_location")
    if not found:
        return structured
    from codegen.contracts.frd import StructuredRow, StructuredValue

    _name, _path, table, row = found[0]
    ambiguities.append(f"frd_requirement_{word}:{key} — {len(found)} Solution Requirement(s) "
                       f"state their own {word}; given per derived feed by requirement name")
    return {**structured, key: StructuredValue(
        kind="per_file_blocks", table=table, row=row, col=1, label=labels[0],
        rows=[StructuredRow(key=name, values={"path": path}) for name, path, _t, _r in found])}


def _names_one_file(value: str) -> bool:
    """A single token that reads as a file name pattern (an extension, a
    wildcard or a date placeholder), never a sentence."""
    text = value.strip()
    return bool(text) and not any(c.isspace() for c in text) and bool(_FILE_LIKE_RE.search(text))


def _extract_patterns_from_structured(sv) -> list[str]:
    """File-like patterns from a StructuredValue the reader refused as a scalar.

    Only ``nested_table`` and ``per_file_blocks`` are handled — their rows are
    structured data keyed on the file-like cell (the SD FRD's ``Vendor |
    INB/OUB | FileName`` table).  ``multiline`` text is NOT split: its flat
    dump may contain a single incidental file name among non-file content,
    and extracting it would steal a pattern from the real source (e.g.  the
    FRD's labelled-files block or the layout stage's per-file derivation).

    A pattern is a token ``_FILE_LIKE_RE`` matches (an extension, a wildcard,
    or a date placeholder like YYYY / CCYY).  At least two file-like rows must
    be present — a single file was already handled by the ``_names_one_file``
    branch."""
    if sv.kind not in ("nested_table", "per_file_blocks"):
        return []
    patterns = [row.key for row in sv.rows if _FILE_LIKE_RE.search(row.key)]
    return patterns if len(patterns) >= 2 else []


def _canonical_pattern(name: str) -> str:
    """Normalise date placeholders so CCYY_MM and YYYY_MM compare equal."""
    return re.sub(r"(?i)ccyy", "yyyy", name.strip().lower())


def name_similarity(a: str, b: str) -> float:
    """Token-overlap similarity (Jaccard on underscore-split stems)."""
    tokens_a = set(re.split(r"[_\-.]+", _canonical_pattern(re.sub(r"\.[a-z0-9]{2,4}$", "", a))))
    tokens_b = set(re.split(r"[_\-.]+", _canonical_pattern(re.sub(r"\.[a-z0-9]{2,4}$", "", b))))
    tokens_a.discard("")
    tokens_b.discard("")
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / max(len(tokens_a), len(tokens_b))


def _split_multi_file_feeds(
    feeds: list[FrdFeed],
    flags: list[str],
    ambiguities: list[str],
    document_name: str,
) -> list[FrdFeed]:
    """When a single feed lists >1 file family AND >1 target table, split into
    one feed per target table and propose the file→table pairing by name
    similarity as a QUESTION the person confirms."""
    if len(feeds) != 1:
        return feeds
    feed = feeds[0]
    tables = feed.stage_target.tables
    patterns = feed.file_name_patterns
    if len(tables) <= 1 or len(patterns) <= 1:
        return feeds

    # Greedy best-match assignment: for each table pick the most-similar
    # unassigned pattern; any leftover patterns go to the last feed.
    remaining = list(patterns)
    assignments: list[tuple[str, str | None]] = []
    for table in tables:
        if not remaining:
            assignments.append((table, None))
            continue
        best = max(remaining, key=lambda p: name_similarity(p, table))
        assignments.append((table, best))
        remaining.remove(best)

    split: list[FrdFeed] = []
    for idx, (table, pattern) in enumerate(assignments):
        extra_patterns = remaining if idx == len(assignments) - 1 else []
        pats = ([pattern] if pattern else []) + extra_patterns
        split.append(feed.model_copy(update={
            "feed_name": unnamed_feed_name(document_name, idx),
            "file_name_patterns": pats,
            "stage_target": feed.stage_target.model_copy(update={"tables": [table]}),
            "standard_target": feed.standard_target.model_copy(
                update={"tables": [table] if feed.standard_target.tables else []}),
        }))
        sim = name_similarity(pattern, table) if pattern else 0.0
        flags.append(
            f"QUESTION multi_file_split:feeds[{idx}] — proposed pairing: "
            f"file {pattern!r} → table {table!r} (similarity {sim:.2f}); "
            "confirm or override in the answers file")

    ambiguities.append(
        f"multi_file_frd:feeds[0] → split 1 feed into {len(split)} feeds "
        f"(one per target table); file→table pairings are PROPOSED by name "
        "similarity — confirm each")
    return split


def _require_one_line(path: str, value: str,
                      source: FieldEvidence | FrdFieldSource | None) -> None:
    """post159 (P1-4, CS-2): a value that reaches the generated banners must be
    one printable line (``contracts.frd.banner_text_problem``). A cell holding
    a line break / control character the block readers did not take apart is
    a located error naming the cell by position (0-based in the message like
    every reader line, 1-based in the coordinates) - never stripped, never
    guessed. ``source`` None = the value is no cell (the document's name, the
    --contract-name argument)."""
    position = banner_text_problem(value)
    if position is None:
        return
    where = (f"table {source.table} row {source.row}" if source is not None
             else "the document name / --contract-name")
    coord = (Coord("FRD", table=source.table + 1, row=source.row + 1) if source is not None
             else Coord("FRD"))
    raise located(FrdDocxError(
        f"{path}: {where} holds a line break or control character at character "
        f"{position}; the value reaches the generated files' banners and must be one "
        "printable line - fix the cell"), coord, BANNER_TEXT_REASON)


def _plain_name(value: str) -> bool:
    """A Name-row value usable as a feed name: one token, not a file name."""
    text = (value or "").strip()
    return (bool(text) and len(text) <= _FEED_NAME_MAX and not any(c.isspace() for c in text)
            and not _FILE_LIKE_RE.search(text))


_UNNAMED_SUFFIX = "(unnamed)"


def unnamed_feed_name(document_name: str, feed_index: int) -> str:
    return f"{document_name} feed {feed_index + 1} {_UNNAMED_SUFFIX}"


def is_unnamed_feed(feed_name: str) -> bool:
    """True for the placeholder ``read_frd`` gives a feed no cell names."""
    return feed_name.endswith(_UNNAMED_SUFFIX)




def _strategy(value: str, path: str, ambiguities: list[str],
              synonyms: dict[str, str] | None = None):
    """The cell's load strategy: one of the canonical three or a configured
    synonym (post94), the cell as written or without a trailing parenthetical
    explanation ('Truncate & Load (Delete existing records ...)')."""
    if not value:
        return None
    strategy, _rest = canonical_strategy(value, synonyms)
    if strategy is not None:
        return strategy
    ambiguities.append(f"{path}: load strategy {value!r} is not one of {list(_LOAD_STRATEGIES)}; "
                       "left null")
    return None


def _acd_items(content: DocxContent, config: FrdExtractorConfig) -> list[AcdItem]:
    wanted = [normalize_label(h) for h in config.acd_headers]
    for rows in content.tables:
        if not rows or [normalize_label(c) for c in rows[0]][: len(wanted)] != wanted:
            continue
        items = []
        for row in rows[1:]:
            if len(row) < 3 or row[0].strip() not in _ACD_TYPES:
                continue
            items.append(AcdItem(name=row[1].strip(), description=row[2].strip(),
                                 acd_type=row[0].strip()))  # type: ignore[arg-type]
        return items
    return []


# --------------------------------------------------------------- entry points


def extract_frd_contract(path: Path, config: Config, *, contract_name: str | None = None,
                         generated_date: str | None = None
                         ) -> tuple[FrdContract, FrdLayoutProfile]:
    content = read_docx(path, prose_ok=True)
    profile = discover_frd(content, config.extractor.frd)
    contract = read_frd(content, profile, config, document_name=path.name,
                        generated_date=generated_date or datetime.now().date().isoformat(),
                        contract_name=contract_name)
    return contract, profile


def _naming(content: DocxContent, config: Config) -> dict:
    """post186: what the FRD states of the Naming Standards' product / sub-product
    tables - every body paragraph and table cell, each cited by its place."""
    from codegen.naming_codes import find_naming

    lines: list[tuple[str, str]] = [(f"paragraph {n}", text)
                                    for n, (_t, text) in enumerate(content.paragraphs, 1)]
    for t, table in enumerate(content.tables, 1):
        for r, row in enumerate(table, 1):
            for c, cell in enumerate(row, 1):
                if c > 1 and cell == row[c - 2]:
                    continue                # a merged cell repeats its text
                for line in cell.splitlines():
                    if line.strip():
                        lines.append((f"table {t} row {r} cell {c}", line))
    return find_naming(lines, config.engineering_standards)


def contract_to_json(contract: FrdContract) -> str:
    import json

    payload = contract.model_dump(mode="json", by_alias=True, exclude_defaults=True)
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


__all__ = [
    "DocxContent",
    "FrdDocxError",
    "classify_cell",
    "contract_to_json",
    "discover_frd",
    "extract_frd_contract",
    "is_unnamed_feed",
    "normalize_label",
    "parse_layer_blocks",
    "parse_object_name_block",
    "read_docx",
    "read_frd",
]

"""Parse a client-authored STTM workbook (.xlsx) into an intermediate form.

Layout knowledge lives in ``config.extractor`` (sheet names, band labels,
header synonyms, audit markers) — nothing here is positional. Every mapping
sheet is a merged three-band table (Source File Layout | Stage Layer |
Standard Layer): row 1 carries the band labels, row 2 the real headers, data
starts at row 3. Header resolution is fuzzy (lowercased, whitespace
collapsed) because one golden workbook already ships three source-block
header dialects — see docs/EXTRACTOR_RECON.md §3a.

Trailing rows whose source-side cell is an audit marker ("NA") are peeled
into audit columns, never returned as mapping rows. Flat dialect only: a
sheet mapping to more than one stage table (or naming a segment column) is
the segmented Header/Detail/Trailer dialect, which is out of scope — it
raises :class:`SegmentedWorkbookError` (decision D4).

M1 (2026-09-18): this path is the FIRST discovery strategy
(``codegen.layout.discover``: ``mapping_prefix``). Header resolution below
produces a :class:`~codegen.layout.profile.LayoutProfile`, and
:func:`_parse_mapping_sheet` reads the cells through that profile — the
same column indexes as before, so the output is byte-identical; every
mapping row now also records the cell it came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from codegen.config import ExtractorConfig
from codegen.extract.audit_types import audit_datatype
from codegen.extract.audit_types import expectation as audit_expectation
from codegen.layout.profile import Role
from codegen.run_errors import Coord, located, sheet_number

if TYPE_CHECKING:
    from codegen.layout.discover import Discovery
    from codegen.layout.profile import LayoutProfile, SheetProfile

# Legacy logical column names (the keys the parsing code below indexes by)
# <-> layout-profile roles. The mapping_prefix discovery strategy emits the
# profile with these roles; _parse_mapping_sheet reads back through them.
LEGACY_SOURCE_ROLES = {
    "source_column": Role.FIELD_NAME,
    "description": Role.DESCRIPTION,
    "sample_value": Role.SAMPLE_VALUE,
    "source_datatype": Role.SOURCE_TYPE,
    "null_check": Role.NULL_CHECK,
    "phi": Role.PII,
    "mandatory": Role.MANDATORY,
    "value_spec": Role.COMMENTS,
}
# The source columns the legacy MAPPING- extractor cannot read a row without.
LEGACY_REQUIRED_SOURCE = ("source_column", "description", "sample_value", "source_datatype",
                          "null_check", "phi", "mandatory")
LEGACY_TABLE_ROLES = {
    "schema": Role.SCHEMA,
    "tablename": Role.TABLE,
    "columnname": Role.COLUMN,
    "datatype": Role.TARGET_TYPE,
}

# Row-2 headers whose normalized text names a segment column mark the
# segmented dialect even before stage tables are compared.
_SEGMENT_HEADERS = {"segment", "record segment"}

_WINDOW_DAYS_RE = re.compile(r"(\d+)\s*days?", re.IGNORECASE)
_RECYCLE_FLAG_RE = re.compile(r"\bY\s*\(")


class WorkbookParseError(ValueError):
    """The workbook layout/content cannot be parsed; message names the spot."""


class SegmentedWorkbookError(WorkbookParseError):
    """Segmented (Header/Detail/Trailer) dialect detected — v1 is flat-only."""


class ContentLayoutDetected(WorkbookParseError):
    """The workbook is neither MAPPING- nor segmented-family shaped; the
    content-driven discovery strategy claimed it. ``parse_workbook`` (the
    flat legacy API) cannot return it — use ``extract_contract``."""


def norm_text(value: object) -> str:
    """Lowercase, collapse whitespace runs, strip — the comparison form for
    every header/label/marker in this module."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip().lower()


def cell_text(value: object) -> str | None:
    """Cell value as stripped text; None when empty."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


@dataclass(frozen=True)
class MappingRow:
    row_number: int
    source_column: str
    description: str | None
    sample_value: str | None
    source_datatype: str
    nullable: bool
    phi: bool
    mandatory: bool
    stage_column: str
    stage_datatype: str
    standard_column: str | None
    standard_datatype: str | None
    value_spec: str | None
    recycle_text: str | None
    # M1 provenance: the source-column cell's 1-based column.
    source_col: int = 0


@dataclass(frozen=True)
class AuditRow:
    column: str
    datatype: str  # normalized: "String" | "Timestamp"
    # post104: the row's source Description (the DDL COMMENT); None when it
    # states none or only the audit marker ("NA")
    description: str | None = None


@dataclass(frozen=True)
class SheetIR:
    sheet_name: str
    # None = every mapping row leaves the cell blank (first ACFC run): the
    # extractor's chain (File Details / FRD / layer convention) fills it or
    # holds the feed back as NEEDS_ANSWERS. ``blank_targets`` cites the
    # column for each blank one ("stage.schema" -> "<sheet>!<col> ...").
    stage_schema: str | None
    stage_table: str | None
    standard_schema: str | None
    standard_table: str | None
    rows: tuple[MappingRow, ...]
    audit: tuple[AuditRow, ...]
    has_standard: bool = False
    blank_targets: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class FileDetailsRow:
    vendor: str
    file_name: str
    frequency: str | None
    # The row's target table and its cell, when the sheet has such a column
    # (extractor.file_details_headers.target_table).
    target_table: str | None = None
    target_cell: str | None = None


@dataclass(frozen=True)
class RecycleText:
    """One flagged row's verbatim recycle cell, pre-digested."""

    applies_to: str
    validation: str  # verbatim inner text after the Y(...) flag
    window_days: int | None


@dataclass(frozen=True)
class WorkbookIR:
    workbook_name: str
    version: str
    file_details: tuple[FileDetailsRow, ...]
    sheets: tuple[SheetIR, ...]
    # M1: the layout profile the sheets were read through.
    profile: LayoutProfile | None = None
    # FILE_DETAILS rows that do not fit the row schema (codegen.extract.
    # annotations) — skipped, one extraction-report line each.
    file_details_skipped: tuple[str, ...] = ()


def parse_workbook(path: Path, config: ExtractorConfig) -> WorkbookIR:
    """The flat (MAPPING-) IR. Discovery runs every strategy; a workbook the
    flat path cannot represent raises a diagnostic naming the path that can:
    :class:`SegmentedWorkbookError` for the segmented family signature,
    :class:`ContentLayoutDetected` otherwise (both via ``extract_contract``)."""
    from codegen.layout.discover import SEGMENTED_FAMILY_NOTE, NoLayoutError, discover

    try:
        # The flat API is the legacy MAPPING- reader: its own errors stand.
        found = discover(path, config, legacy_mapping=True)
    except NoLayoutError as exc:
        raise located(WorkbookParseError(str(exc)), Coord("STTM"), "sttm.layout") from exc
    profile = found.profile
    if profile.strategy == "mapping_prefix":
        return workbook_ir(found, path.name, config)
    if found.refused is not None:
        # The flat parser is the MAPPING- reader: its own refusal is the
        # answer here (extract_contract reads the workbook by content).
        raise found.refused
    family = [d for d in found.diagnostics if SEGMENTED_FAMILY_NOTE in d]
    if profile.strategy == "segmented_family" or family:
        routed = ("" if profile.strategy == "segmented_family"
                  else " — the segmented extractor could not resolve it, so content-driven "
                       "discovery took it (extract_contract routes there)")
        raise located(SegmentedWorkbookError(
            f"{path.name}: {family[0] if family else profile.notes[0]}. This layout family "
            "is recognized but unsupported by the flat parser (flat dialect only)" + routed
        ), Coord("STTM"), "sttm.segment")
    raise located(ContentLayoutDetected(
        f"{path.name}: no MAPPING- sheets; content-driven discovery found mapping sheet(s) "
        f"{[s.name for s in profile.mapping_sheets]} — use extract_contract"
    ), Coord("STTM"), "sttm.layout")


def workbook_ir(found: Discovery, name: str, config: ExtractorConfig) -> WorkbookIR:
    """The flat IR read through a ``mapping_prefix`` profile."""
    workbook = found.workbook
    profile = found.profile
    skipped: list[str] = []
    return WorkbookIR(
        workbook_name=name,
        version=_parse_version_history(workbook, config, name),
        file_details=_parse_file_details(workbook, config, name, skipped),
        sheets=tuple(_parse_mapping_sheet(workbook[s.name], config, s)
                     for s in profile.mapping_sheets),
        profile=profile,
        file_details_skipped=tuple(skipped),
    )


# How many leading rows to scan for a band-label row when checking whether a
# prefix-less workbook belongs to the segmented layout family (its bands sit
# below a key:value metadata block, row 9 in the observed real workbook).
_FAMILY_SCAN_ROWS = 30

# The segmented family's band vocabulary includes a shorter source label.
_SOURCE_BAND_VARIANTS = {"source layout"}


def _reject_segmented_family(workbook, config: ExtractorConfig, name: str) -> None:
    """Content-based recognition of the segmented (CAQH-style) layout
    family, so it gets an accurate diagnostic instead of the misleading
    'no mapping sheets found'. Signature: some row's cells resolve to >= 2
    band labels (including the 'Source Layout' variant), with a key:value
    metadata block above it and/or a Segment column in the header row
    beneath it."""
    labels = config.band_labels
    band_vocabulary = {
        norm_text(labels.source),
        norm_text(labels.stage),
        norm_text(labels.standard),
    } | _SOURCE_BAND_VARIANTS

    for sheet_name in workbook.sheetnames:
        ws = workbook[sheet_name]
        rows = [
            row
            for _, row in zip(
                range(_FAMILY_SCAN_ROWS), ws.iter_rows(values_only=True), strict=False
            )
        ]
        for index, row in enumerate(rows):
            found = {v for v in (norm_text(c) for c in row) if v in band_vocabulary}
            if len(found) < 2:
                continue
            metadata_above = any(
                r[0] is not None and len(r) > 1 and r[1] is not None for r in rows[:index]
            )
            header_row = rows[index + 1] if index + 1 < len(rows) else ()
            segment_header = any(norm_text(c).startswith("segment") for c in header_row)
            if metadata_above or segment_header:
                raise located(SegmentedWorkbookError(
                    f"{name}: sheet {sheet_name!r} matches the segmented (metadata-block"
                    f" + band-row) layout family — band labels {sorted(found)} on row "
                    f"{index + 1}"
                    + (", key:value metadata block above" if metadata_above else "")
                    + (", per-row Segment column in the header" if segment_header else "")
                    + ". This layout family is recognized but unsupported in v1 "
                    "(flat dialect only) — see docs/SEGMENTED_MODE_DESIGN.md"
                ),
                    Coord("STTM", sheet=sheet_number(workbook, sheet_name), row=index + 1),
                    "sttm.segment")


# ------------------------------------------------------------- metadata sheets


def _parse_file_details(workbook, config: ExtractorConfig, name: str,
                        skipped: list[str] | None = None) -> tuple[FileDetailsRow, ...]:
    from codegen.extract.annotations import annotation_reason, describe

    sheet_name = config.file_details_sheet
    if sheet_name not in workbook.sheetnames:
        raise located(
            WorkbookParseError(f"{name}: required sheet {sheet_name!r} is missing"),
            Coord("STTM"), "sttm.missing", role="file_details_sheet")
    ws = workbook[sheet_name]
    from codegen.layout.discover import header_key

    fd_headers = config.file_details_headers
    required = {"vendor": fd_headers.vendor, "file_name": fd_headers.file_name,
                "frequency": fd_headers.frequency}
    # post225 (the 2026-11-30 robustness check): the header row is the first row - within
    # discovery.scan_rows - that names every required header, matched by header_key
    # (case, spaces and punctuation ignored: "FILE_NAME:" = "File Name"); a title or blank
    # rows above it no longer stop the run. Row 1 is still the first row looked at.
    header_row = 1
    for number, cells in enumerate(
            ws.iter_rows(min_row=1, max_row=config.discovery.scan_rows, values_only=True),
            start=1):
        keys = {header_key(c) for c in cells if c is not None}
        if all(keys & {header_key(s) for s in names} for names in required.values()):
            header_row = number
            break
    header = [header_key(c) for c in next(ws.iter_rows(min_row=header_row, max_row=header_row,
                                                        values_only=True))]

    def _find(logical: str, synonyms: list[str]) -> int:
        normalized = {header_key(s) for s in synonyms}
        hits = [i for i, h in enumerate(header) if h and h in normalized]
        if len(hits) != 1:
            raise located(WorkbookParseError(
                f"{sheet_name}: expected exactly one {logical!r} header among {synonyms} "
                f"in row {header_row}, found {len(hits)} (headers: {header})"
            ), Coord.in_sheet("STTM", ws, row=header_row), "sttm.header")
        return hits[0]

    vendor_col = _find("vendor", fd_headers.vendor)
    file_col = _find("file_name", fd_headers.file_name)
    freq_col = _find("frequency", fd_headers.frequency)
    target_hits = [i for i, h in enumerate(header)
                   if h and h in {header_key(s) for s in fd_headers.target_table}]
    target_col = target_hits[0] if len(target_hits) == 1 else None

    rows: list[FileDetailsRow] = []
    for row_number, cells in enumerate(ws.iter_rows(min_row=header_row + 1),
                                       start=header_row + 1):
        row = [c.value for c in cells]
        texts = [cell_text(v) for v in row]
        reason = annotation_reason(texts, file_col, cells)
        if reason is not None:
            # Guidance written into the table is not a file (never an error).
            if skipped is not None:
                skipped.append(describe(sheet_name, row_number, reason, texts))
            continue
        vendor, file_name = cell_text(row[vendor_col]), cell_text(row[file_col])
        if vendor is None and file_name is None:
            continue
        if vendor is None or file_name is None:
            raise located(WorkbookParseError(
                f"{sheet_name} row {row_number}: Vendor and FileName must both be present "
                f"(got vendor={vendor!r}, file_name={file_name!r})"
            ), Coord.in_sheet("STTM", ws, row=row_number), "sttm.value")
        target = cell_text(row[target_col]) if target_col is not None else None
        rows.append(
            FileDetailsRow(vendor=vendor, file_name=file_name, frequency=cell_text(row[freq_col]),
                           target_table=target,
                           target_cell=(f"{sheet_name}!{get_column_letter(target_col + 1)}"
                                        f"{row_number}" if target else None))
        )
    if not rows:
        raise located(
            WorkbookParseError(f"{sheet_name}: no data rows"),
            Coord.in_sheet("STTM", ws), "sttm.missing", role="field_row")
    return tuple(rows)


def _parse_version_history(workbook, config: ExtractorConfig, name: str) -> str:
    """The sheet's content block floats (the golden workbook anchors it at
    E6), so locate the header row by content, then take the LAST stated
    version."""
    sheet_name = config.version_history_sheet
    if sheet_name not in workbook.sheetnames:
        raise located(
            WorkbookParseError(f"{name}: required sheet {sheet_name!r} is missing"),
            Coord("STTM"), "sttm.missing", role="version_sheet")
    ws = workbook[sheet_name]

    from codegen.layout.discover import header_key

    version_col: int | None = None
    header_row: int | None = None
    for row_number, row in enumerate(ws.iter_rows(values_only=True), start=1):
        # post225: matched by header_key ("VERSION:" / "Version #" = "Version")
        normalized = [header_key(c) for c in row]
        if "version" in normalized and "date" in normalized:
            version_col = normalized.index("version")
            header_row = row_number
            break
    if version_col is None or header_row is None:
        raise located(WorkbookParseError(
            f"{sheet_name}: no header row containing both 'Version' and 'Date' found"
        ), Coord.in_sheet("STTM", ws), "sttm.header")

    versions = [
        cell_text(row[version_col])
        for row in ws.iter_rows(min_row=header_row + 1, values_only=True)
        if cell_text(row[version_col]) is not None
    ]
    if not versions:
        raise located(
            WorkbookParseError(f"{sheet_name}: header found but no version rows below it"),
            Coord.in_sheet("STTM", ws, row=header_row), "sttm.missing", role="version")
    return versions[-1]  # type: ignore[return-value]  # None filtered above


# ------------------------------------------------------------- mapping sheets


@dataclass(frozen=True)
class _Bands:
    """Column index ranges (0-based, inclusive start / exclusive end)."""

    source: tuple[int, int]
    stage: tuple[int, int]
    standard: tuple[int, int] | None


def _find_bands(ws: Worksheet, config: ExtractorConfig) -> _Bands:
    labels = config.band_labels
    row1 = [norm_text(c) for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]

    def _start(label: str) -> int | None:
        hits = [i for i, v in enumerate(row1) if v == norm_text(label)]
        if len(hits) > 1:
            raise located(WorkbookParseError(
                f"{ws.title}: band label {label!r} appears {len(hits)} times in row 1"
            ), Coord.in_sheet("STTM", ws, row=1), "sttm.band")
        return hits[0] if hits else None

    source = _start(labels.source)
    stage = _start(labels.stage)
    standard = _start(labels.standard)
    if source is None or stage is None:
        raise located(WorkbookParseError(
            f"{ws.title}: row 1 must carry the {labels.source!r} and {labels.stage!r} "
            f"band labels; found {[v for v in row1 if v]}"
        ), Coord.in_sheet("STTM", ws, row=1), "sttm.band")
    if not source < stage or (standard is not None and not stage < standard):
        raise located(WorkbookParseError(
            f"{ws.title}: band labels out of order (source at {source}, stage at {stage}, "
            f"standard at {standard})"
        ), Coord.in_sheet("STTM", ws, row=1), "sttm.band")
    stage_end = standard if standard is not None else ws.max_column
    return _Bands(
        source=(source, stage),
        stage=(stage, stage_end),
        standard=(standard, ws.max_column) if standard is not None else None,
    )


def _find_recycle_column(
    ws: Worksheet, headers: list[str | None], config: ExtractorConfig
) -> int | None:
    """The per-row Recycle Flag column can sit anywhere — the golden
    workbook parks it beyond the standard band (col R) — so scan the whole
    header row."""
    prefix = norm_text(config.recycle_header_prefix)
    hits = [i for i, h in enumerate(headers) if norm_text(h).startswith(prefix)]
    if len(hits) > 1:
        raise located(WorkbookParseError(
            f"{ws.title}: {len(hits)} row-2 headers start with "
            f"{config.recycle_header_prefix!r} (columns {[i + 1 for i in hits]}); "
            "expected at most one"
        ), Coord.in_sheet("STTM", ws, row=2), "sttm.header")
    return hits[0] if hits else None


def _resolve_source_headers(
    ws: Worksheet,
    headers: list[str | None],
    band: tuple[int, int],
    config: ExtractorConfig,
    recycle_col: int | None,
) -> dict[str, int]:
    """Map logical column names -> column index within the source band."""
    synonyms = {
        logical: [norm_text(s) for s in names] for logical, names in config.header_synonyms.items()
    }
    resolved: dict[str, int] = {}
    for index in range(*band):
        if index == recycle_col:
            continue
        header = norm_text(headers[index])
        if not header:
            continue
        if header in _SEGMENT_HEADERS:
            raise located(SegmentedWorkbookError(
                f"{ws.title}: header {headers[index]!r} names a record segment column — "
                "segmented (Header/Detail/Trailer) STTM workbooks are not supported by "
                "this extractor (flat dialect only; see CLAUDE.md)"
            ), Coord.in_sheet("STTM", ws, row=2, col=index + 1), "sttm.segment")
        matches = [logical for logical, names in synonyms.items() if header in names]
        if not matches:
            raise located(WorkbookParseError(
                f"{ws.title}: unrecognized source-block header {headers[index]!r} "
                f"(column {index + 1}, row 2); known synonyms: {config.header_synonyms}"
            ), Coord.in_sheet("STTM", ws, row=2, col=index + 1), "sttm.header")
        logical = matches[0]
        if logical in resolved:
            raise located(WorkbookParseError(
                f"{ws.title}: source-block header for {logical!r} appears twice "
                f"(columns {resolved[logical] + 1} and {index + 1})"
            ), Coord.in_sheet("STTM", ws, row=2, col=index + 1), "sttm.duplicate")
        resolved[logical] = index

    missing = set(LEGACY_REQUIRED_SOURCE) - set(resolved)
    if missing:
        raise located(WorkbookParseError(
            f"{ws.title}: source block is missing required column(s) {sorted(missing)}; "
            f"row-2 headers seen: {[headers[i] for i in range(*band)]}"
        ), Coord.in_sheet("STTM", ws, row=2), "sttm.missing", role=sorted(missing)[0])
    return resolved


def _resolve_table_headers(
    ws: Worksheet,
    headers: list[str | None],
    band: tuple[int, int],
    band_name: str,
    config: ExtractorConfig,
    recycle_col: int | None,
) -> dict[str, int]:
    """Map the Schema/TableName/ColumnName/DataType headers of a stage or
    standard band -> column index. Blank spacer columns are skipped; the
    per-row recycle column may sit inside the band's range."""
    known = [norm_text(h) for h in config.table_block_headers]
    resolved: dict[str, int] = {}
    for index in range(*band):
        if index == recycle_col:
            continue
        header = norm_text(headers[index])
        if not header:
            continue
        if header.startswith(norm_text(config.recycle_header_prefix)):
            continue
        if header not in known:
            raise located(WorkbookParseError(
                f"{ws.title}: unrecognized {band_name}-block header {headers[index]!r} "
                f"(column {index + 1}, row 2); expected one of {config.table_block_headers}"
            ), Coord.in_sheet("STTM", ws, row=2, col=index + 1), "sttm.header")
        if header in resolved:
            raise located(WorkbookParseError(
                f"{ws.title}: {band_name}-block header {headers[index]!r} appears twice"
            ), Coord.in_sheet("STTM", ws, row=2, col=index + 1), "sttm.duplicate")
        resolved[header] = index
    missing = set(known) - set(resolved)
    if missing:
        raise located(WorkbookParseError(
            f"{ws.title}: {band_name} block is missing column(s) {sorted(missing)}"
        ), Coord.in_sheet("STTM", ws, row=2), "sttm.missing",
            role=f"{band_name} {sorted(missing)[0]}")
    return resolved


def _parse_bool(
    ws: Worksheet, row_number: int, value: object, kind: str, true_values: tuple[str, ...],
    false_values: tuple[str, ...],
) -> bool:
    normalized = norm_text(value)
    if normalized in true_values:
        return True
    if normalized in false_values:
        return False
    raise located(WorkbookParseError(
        f"{ws.title} row {row_number}: unparseable {kind} value {value!r} "
        f"(expected one of {true_values + false_values})"
    ), Coord.in_sheet("STTM", ws, row=row_number), "sttm.value")


def _required_text(ws: Worksheet, row_number: int, value: object, column_name: str) -> str:
    text = cell_text(value)
    if text is None:
        raise located(
            WorkbookParseError(f"{ws.title} row {row_number}: {column_name} is empty"),
            Coord.in_sheet("STTM", ws, row=row_number), "sttm.missing", role=column_name)
    return text


def _legacy_columns(band, roles: dict[str, Role]) -> dict[str, int]:
    """Profile roles (1-based) -> the legacy 0-based logical-name dict."""
    return {legacy: band.roles[role.value] - 1 for legacy, role in roles.items()
            if role.value in band.roles}


def _parse_mapping_sheet(ws: Worksheet, config: ExtractorConfig,
                         sheet_profile: SheetProfile) -> SheetIR:
    # Column positions come from the layout profile (built by the
    # mapping_prefix strategy with the legacy resolution functions above);
    # the cell values are read here, verbatim, exactly as before.
    source_band = sheet_profile.band("source")
    stage_band = sheet_profile.band("stage")
    standard_band = sheet_profile.band("standard")
    assert source_band is not None and stage_band is not None
    source_cols = _legacy_columns(source_band, LEGACY_SOURCE_ROLES)
    stage_cols = _legacy_columns(stage_band, LEGACY_TABLE_ROLES)
    standard_cols = (
        _legacy_columns(standard_band, LEGACY_TABLE_ROLES) if standard_band is not None else None
    )
    recycle_col = next(
        (band.roles[Role.RECYCLE_FLAG.value] - 1 for band in sheet_profile.bands
         if Role.RECYCLE_FLAG.value in band.roles),
        None,
    )

    audit_markers = tuple(norm_text(m) for m in config.audit_source_markers)
    rows: list[MappingRow] = []
    audit: list[AuditRow] = []
    stage_refs: set[tuple[str, str]] = set()
    standard_refs: set[tuple[str, str]] = set()

    # Data starts below the profile's header row (row 3 on every sheet the
    # legacy reader itself reads; the general reader may find it lower).
    first = (sheet_profile.header_row or 2) + 1
    for row_number, row in enumerate(ws.iter_rows(min_row=first, values_only=True), start=first):
        if all(cell_text(cell) is None for cell in row):
            continue
        source_column = row[source_cols["source_column"]]

        if norm_text(source_column) in audit_markers:
            description = cell_text(row[source_cols["description"]])
            audit.append(_parse_audit_row(
                ws, row_number, row, stage_cols,
                None if norm_text(description) in audit_markers else description))
            continue

        source_text = _required_text(ws, row_number, source_column, "source column")
        # Schema / TableName may be blank (first ACFC run): a sheet-wide blank
        # is the extractor's chain to fill, never a mid-parse stop.
        stage_refs.add((cell_text(row[stage_cols["schema"]]),
                        cell_text(row[stage_cols["tablename"]])))
        standard_column = standard_datatype = None
        if standard_cols is not None:
            standard_refs.add((cell_text(row[standard_cols["schema"]]),
                               cell_text(row[standard_cols["tablename"]])))
            standard_column = _required_text(
                ws, row_number, row[standard_cols["columnname"]], "standard ColumnName"
            )
            standard_datatype = _required_text(
                ws, row_number, row[standard_cols["datatype"]], "standard DataType"
            )

        null_check = norm_text(row[source_cols["null_check"]])
        if not null_check:
            raise located(
                WorkbookParseError(f"{ws.title} row {row_number}: NULL-check cell is empty"),
                Coord.in_sheet("STTM", ws, row=row_number, col=source_cols["null_check"] + 1),
                "sttm.missing", role="null_check")
        nullable = not null_check.startswith("not null")

        rows.append(
            MappingRow(
                row_number=row_number,
                source_column=source_text,
                description=cell_text(row[source_cols["description"]]),
                sample_value=cell_text(row[source_cols["sample_value"]]),
                source_datatype=_required_text(
                    ws, row_number, row[source_cols["source_datatype"]], "source DataType"
                ),
                nullable=nullable,
                phi=_parse_bool(ws, row_number, row[source_cols["phi"]], "PHI", ("yes",), ("no",)),
                mandatory=_parse_bool(
                    ws, row_number, row[source_cols["mandatory"]], "Mandatory", ("yes",), ("no",)
                ),
                stage_column=_required_text(
                    ws, row_number, row[stage_cols["columnname"]], "stage ColumnName"
                ),
                stage_datatype=_required_text(
                    ws, row_number, row[stage_cols["datatype"]], "stage DataType"
                ),
                standard_column=standard_column,
                standard_datatype=standard_datatype,
                value_spec=(
                    cell_text(row[source_cols["value_spec"]])
                    if "value_spec" in source_cols else None
                ),
                recycle_text=cell_text(row[recycle_col]) if recycle_col is not None else None,
                source_col=source_cols["source_column"] + 1,
            )
        )

    if not rows:
        raise located(
            WorkbookParseError(f"{ws.title}: no mapping rows found"),
            Coord.in_sheet("STTM", ws), "sttm.missing", role="field_row")
    stated_stage = {(s, t) for s, t in stage_refs if s is not None or t is not None}
    stage_schemas = {s for s, _t in stage_refs if s is not None}
    stage_tables = {t for _s, t in stage_refs if t is not None}
    if len(stage_schemas) > 1 or len(stage_tables) > 1:
        raise located(SegmentedWorkbookError(
            f"{ws.title}: mapping rows land in {len(stated_stage)} stage tables "
            f"{sorted(str(t) for _, t in stated_stage)} — this is the segmented "
            "(Header/Detail/Trailer) STTM dialect, which is not supported by this "
            "extractor (flat dialect only; see CLAUDE.md)"
        ), Coord.in_sheet("STTM", ws), "sttm.segment")
    standard_schemas = {s for s, _t in standard_refs if s is not None}
    standard_tables = {t for _s, t in standard_refs if t is not None}
    if len(standard_schemas) > 1 or len(standard_tables) > 1:
        stated_standard = {(s, t) for s, t in standard_refs if s is not None or t is not None}
        raise located(WorkbookParseError(
            f"{ws.title}: mapping rows name {len(stated_standard)} standard tables "
            f"{sorted(str(t) for _, t in stated_standard)}; expected exactly one"
        ), Coord.in_sheet("STTM", ws), "sttm.conflict")

    def only(values: set[str]) -> str | None:
        return next(iter(values)) if values else None

    blank: list[tuple[str, str]] = []
    for key, values, cols, label in (
            ("stage.schema", stage_schemas, stage_cols, "schema"),
            ("stage.table", stage_tables, stage_cols, "tablename"),
            ("standard.schema", standard_schemas, standard_cols, "schema"),
            ("standard.table", standard_tables, standard_cols, "tablename")):
        if cols is not None and not values:
            layer, _dot, role = key.partition(".")
            blank.append((key, f"{ws.title}!{get_column_letter(cols[label] + 1)}: every mapping "
                               f"row's {layer} {role} cell is empty"))
    return SheetIR(
        sheet_name=ws.title,
        stage_schema=only(stage_schemas),
        stage_table=only(stage_tables),
        standard_schema=only(standard_schemas),
        standard_table=only(standard_tables),
        rows=tuple(rows),
        audit=tuple(audit),
        has_standard=standard_cols is not None,
        blank_targets=tuple(blank),
    )


def _parse_audit_row(
    ws: Worksheet, row_number: int, row: tuple, stage_cols: dict[str, int],
    description: str | None = None,
) -> AuditRow:
    column = cell_text(row[stage_cols["columnname"]])
    if column is None or norm_text(column) == "na":
        raise located(WorkbookParseError(
            f"{ws.title} row {row_number}: audit row carries no stage ColumnName "
            f"(got {column!r}) — audit column identities are unrecoverable"
        ),
            Coord.in_sheet("STTM", ws, row=row_number, col=stage_cols["columnname"] + 1),
            "sttm.audit", role="audit_column")
    raw_datatype = cell_text(row[stage_cols["datatype"]]) or ""
    # The legacy MAPPING- reader holds no Config: the profile model's defaults.
    datatype = audit_datatype(column, raw_datatype, None)
    if datatype is None:
        raise located(WorkbookParseError(
            f"{ws.title} row {row_number}: audit column {column!r} has datatype "
            f"{raw_datatype!r}; {audit_expectation(column, None)}"
        ), Coord.in_sheet("STTM", ws, row=row_number, col=stage_cols["datatype"] + 1), "sttm.audit",
            role="audit_column", type_text=raw_datatype)
    return AuditRow(column=column, datatype=datatype, description=description)


# ------------------------------------------------------------------- recycle


def parse_recycle_text(sheet: SheetIR) -> RecycleText | None:
    """Digest the per-row Recycle Flag cells of one sheet. The flagged row's
    cell looks like:

        Recycle Flag ( Enabled for 7 Days)
        Y ( Check with SUBS_ID from ... FOR GRP_CK = 47, if available ... )

    The text inside the ``Y ( ... )`` wrapper is kept VERBATIM as the
    validation text (decision D3 — the resolver accepts the client phrasing;
    no canonical rewriting here)."""
    flagged = [row for row in sheet.rows if row.recycle_text is not None]
    if not flagged:
        return None
    if len(flagged) > 1:
        raise located(WorkbookParseError(
            f"{sheet.sheet_name}: {len(flagged)} rows carry recycle text "
            f"({[r.source_column for r in flagged]}); expected at most one"
        ), Coord("STTM"), "sttm.conflict")
    row = flagged[0]
    text = row.recycle_text
    assert text is not None
    match = _RECYCLE_FLAG_RE.search(text)
    if match is None:
        raise located(WorkbookParseError(
            f"{sheet.sheet_name} row {row.row_number}: recycle cell has no 'Y (...)' "
            f"flag marker: {text!r}"
        ), Coord("STTM", row=row.row_number), "sttm.value")
    validation = text[match.end() :].strip()
    if validation.endswith(")"):
        validation = validation[:-1].rstrip()
    if not validation:
        raise located(WorkbookParseError(
            f"{sheet.sheet_name} row {row.row_number}: recycle flag carries no validation text"
        ), Coord("STTM", row=row.row_number), "sttm.missing", role="recycle_validation")
    window_match = _WINDOW_DAYS_RE.search(text)
    return RecycleText(
        applies_to=row.source_column,
        validation=validation,
        window_days=int(window_match.group(1)) if window_match else None,
    )

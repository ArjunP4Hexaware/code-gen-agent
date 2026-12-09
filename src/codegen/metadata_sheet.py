"""Metadata-sheet preview for ACFC's metadata-driven framework — DISPLAY ONLY.

ACFC's position (Nikshit, 2026-08-25) is that the agent's real output for
their framework is a reviewable metadata Excel — approved by a human, then
inserted through their existing metadata path — not per-feed notebooks.
This module renders that preview: the same facts the generator already
resolves, laid out as the sheet a reviewer would approve. Nothing here is
consumed by generation; ``resolve → rules → reasoning → emit → gate`` is
untouched and the live run stays byte-identical.

Every cell carries exactly one provenance badge, in this priority:

- ``from_sttm`` (light green)  — read from the mapping contract
- ``from_frd`` (light blue)    — read from the FRD feed contract
- ``synthetic`` (amber)        — Part A stand-in values, same tooltip
                                 convention as the source-files panel
- ``needs_template`` (grey)    — unknowable until the client's metadata
                                 template / IG sheet arrives, or assigned
                                 by the client's framework by design

The tab names and column headers are OUR guess at the client's template
(``demo.metadata_sheet`` in config); the payload's ``layout_note`` says so.
The agent refuses to guess: anything the documents don't state is left
blank and flagged, never filled in.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from codegen.config import Config
from codegen.contracts.frd import FrdContract, FrdFeed, stated_source
from codegen.contracts.resolved import ResolvedFeedSpec
from codegen.demo_sources import feed_source_files
from codegen.resolve.resolver import normalize_feed_name

LAYOUT_NOTE = (
    "Layout is the client IIG template (anonymized reference — "
    "fixtures/reference/SFMC_IIG.xlsx). Values carry over."
)
NO_RUN_STATE = "choose an STTM and generate"

BADGE_LABELS = {
    "from_sttm": "from STTM",
    "from_sttm_unmapped": "from STTM (unmapped)",
    "from_frd": "from FRD",
    # The load-pattern FAQ is an INPUT (three-input model), not a guess:
    # an engineer-answered value fills cells the FRD cannot.
    "from_faq": "from FAQ",
    # Engineering standards (three-input model, input #2) — e.g. the EDO
    # WF_/NB_ naming patterns and the prod-support alert DL.
    "from_standards": "from standards",
    # M10.2: the FRD's ADLS Location carried a storage scheme — a location
    # URI, validated as one, never re-rooted as a folder path.
    "location_uri": "from FRD (location URI)",
    "synthetic": "SYNTHETIC",
    "needs_template": "NEEDS CLIENT TEMPLATE",
}

# Badges that count as "derived" in coverage (everything traceable to an
# input document/answer, as opposed to synthetic stand-ins or blanks).
DERIVED_BADGES = ("from_sttm", "from_sttm_unmapped", "from_frd", "from_faq",
                  "from_standards", "location_uri")

_ALWAYS_BLANK_TOOLTIP = (
    "assigned by the ACFC framework / manual by client instruction — "
    "the agent leaves it blank and flags it."
)
_LOAD_STRATEGY_TOOLTIP = (
    "the real FRD states this under Structural Metadata → Load Strategy; "
    "this build carries a config stand-in."
)
_LANDING_TOOLTIP = (
    "The real FRD states this under Structural Metadata → ADLS Location; "
    "this build carries an anonymized stand-in."
)


def sheet_cell(value, badge: str, tooltip: str | None = None) -> dict:
    entry: dict = {"badge": badge}
    if tooltip:
        entry["tooltip"] = tooltip
    return {"value": "" if value is None else value, "badge_entry": entry}


def unstated_source_cell() -> dict:
    """post125 (audit #5): a source cell when no input states the source —
    blank and flagged (``iig_blank:``), never the docx reader's placeholder."""
    return sheet_cell("", "needs_template",
                      "the FRD states no source (no Data Source / Vendor label) - to be "
                      "filled by the data engineer")


def _source_system_cell(feed: FrdFeed) -> dict:
    """The FRD's source system as a cell; blank and flagged when unstated."""
    source = stated_source(feed.source_system)
    return sheet_cell(source, "from_frd") if source is not None else unstated_source_cell()


def feed_lob_cell(lobs: list[str], why: str | None = None, tab: str | None = None) -> dict:
    """A feed-level LOB cell (2026-10-14, D1 pair_12): a LOB cell holds ONE
    code. One LOB -> written; several (and no file naming one) -> OPEN with a
    NOTE, never the comma-joined list (the gate's iig_single_value check fails
    a multi-value cell)."""
    if len(lobs) <= 1:
        return sheet_cell(lobs[0] if lobs else "", "from_frd", why)
    where = f"{tab}." if tab else ""
    cell = sheet_cell("", "needs_template",
                      f"open — the feed lists {len(lobs)} LOBs ({', '.join(lobs)}) and nothing "
                      "names this row's one: a LOB cell holds ONE code")
    cell["badge_entry"]["note"] = (
        f"lob_multi_value_open:{where}LOB — the feed lists {len(lobs)} LOBs "
        f"({', '.join(lobs)}); no single LOB for the row, left open (never a list in the cell)")
    return cell


def _row(headers: list[str], always_blank: set[str], cells: dict[str, dict],
         **extra) -> dict:
    """Assemble one row: every configured header gets a value + one badge."""
    values: dict = {}
    badges: dict = {}
    for header in headers:
        given = cells.get(header)
        if header in always_blank and not (given and given["badge_entry"].get("convention")):
            # A builder fills an always-blank column only by a CITED framework
            # convention (multi-table: OBJECT_ID = the object's position in its
            # group); everything else stays blank, never invented.
            cell = sheet_cell("", "needs_template", _ALWAYS_BLANK_TOOLTIP)
        else:
            cell = given or sheet_cell("", "needs_template", None)
        values[header] = cell["value"]
        badges[header] = cell["badge_entry"]
    return {"values": values, "badges": badges, **extra}


# -- per-tab row builders ------------------------------------------------------ #


def faq_cell(answer, tooltip_prefix: str):
    """A from-FAQ cell when the engineer (or a prefill) answered; else None."""
    if answer is None or answer.source == "unknown":
        return None
    tooltip = f"{tooltip_prefix} (source: {answer.source}"
    if answer.evidence:
        tooltip += f'; evidence: "{answer.evidence}"'
    return sheet_cell(answer.value, "from_faq", tooltip + ")")


_AUDIT_BY_HEADERS = ("CREATED_BY", "UPDATED_BY", "CRETAED_BY")   # the iig_v1 typo is real
_AUDIT_BY_TOOLTIP = ("the RFC number stamps CREATED_BY / UPDATED_BY (framework walkthrough, "
                     "docs/acfc/METADATA_DB_SEMANTICS.md §1) — load-pattern FAQ rfc_number")


def audit_by_cells(headers: list[str], faq) -> dict[str, dict]:
    """M7 §5: CREATED_BY / UPDATED_BY = the RFC number when the FAQ answers
    rfc_number (badged from_faq); otherwise nothing — the cell stays blank
    and flagged, never invented."""
    answer = getattr(faq, "rfc_number", None) if faq is not None else None
    if answer is None or answer.source == "unknown":
        return {}
    value = f"RFC{answer.value}"
    return {h: sheet_cell(value, "from_faq", f"{_AUDIT_BY_TOOLTIP} (source: {answer.source})")
            for h in headers if h in _AUDIT_BY_HEADERS}


def claim_type_cell(config: Config) -> dict | None:
    default = config.metadata.claim_type_id_default
    if default is None:
        return None
    return sheet_cell(default, "synthetic", "CLAIM_TYPE_ID default (config metadata."
                      "claim_type_id_default; framework walkthrough §7: 'null only or even NA')")


def _file_layout_row(feed: FrdFeed, config: Config,
                     spec: ResolvedFeedSpec | None, faq=None) -> dict[str, dict]:
    source = feed_source_files(feed, config)  # Part A's synthesis rules, reused
    landing = source["landing_root"]
    cells = {
        "feed_name": sheet_cell(feed.feed_name, "from_frd"),
        "source_system": _source_system_cell(feed),
        "landing_path": sheet_cell(
            landing["value"],
            "synthetic" if landing["synthetic"] else "from_frd",
            _LANDING_TOOLTIP if landing["synthetic"] else None,
        ),
        "file_pattern": sheet_cell("; ".join(feed.file_name_patterns), "from_frd"),
        "file_format": sheet_cell(feed.file_format, "from_frd"),
        # The FRD template has no column-header-row indicator; record
        # segments DO state whether a Trailer record exists. The load-pattern
        # FAQ (an input, not a guess) fills what the FRD lacks.
        "has_header": faq_cell(getattr(faq, "has_header", None),
                               "load-pattern FAQ answer")
        or sheet_cell(
            "", "needs_template",
            "no column-header-row indicator exists in the FRD contract",
        ),
        "has_trailer": (
            sheet_cell("yes", "from_frd")
            if "Trailer" in feed.record_segments
            else faq_cell(getattr(faq, "has_trailer", None),
                          "load-pattern FAQ answer")
            or sheet_cell("no", "from_frd")
        ),
    }
    if feed.delimiter:
        cells["delimiter"] = sheet_cell(feed.delimiter, "from_frd")
    elif spec is not None:
        # Not stated in the FRD; the resolver reconciled it from the STTM.
        cells["delimiter"] = sheet_cell(spec.delimiter, "from_sttm")
    else:
        cells["delimiter"] = sheet_cell(
            "", "needs_template",
            "not stated in the FRD; reconciled from the STTM at generation time",
        )
    if feed.frequency:
        cells["frequency"] = sheet_cell(feed.frequency, "from_frd")
    else:
        cells["frequency"] = (
            faq_cell(getattr(faq, "load_frequency", None),
                     "load-pattern FAQ answer")
            or sheet_cell("", "needs_template", "not stated in the FRD")
        )
    return cells


def _load_config_rows(feed: FrdFeed, config: Config,
                      spec: ResolvedFeedSpec | None,
                      faq=None) -> list[dict[str, dict]]:
    strategy = config.demo.source_files.load_strategy
    rows: list[dict[str, dict]] = []
    for layer, target, strategy_value in (
        ("stage", feed.stage_target, strategy.stage),
        ("standard", feed.standard_target, strategy.standard),
    ):
        if not target.tables:
            continue  # stage-only feeds declare no standard target
        faq_keys = ", ".join(getattr(faq, "dedup_keys", []) or [])
        # post70: iig_v1 (the SFMC 7-tab, byte for byte) keys on the not-null
        # list as it always did — docs/acfc/OPEN_QUESTIONS.md; iig_v2 proposes a
        # key only from an explicit signal (codegen.primary_key).
        if layer == "standard" and spec is not None:
            dedup = sheet_cell(
                ", ".join(spec.not_null_columns), "from_sttm",
                "the mapping contract's natural key columns",
            )
        elif layer == "standard" and faq_keys:
            dedup = sheet_cell(faq_keys, "from_faq", "load-pattern FAQ dedup_keys")
        elif layer == "standard":
            dedup = sheet_cell("", "needs_template",
                               "key columns come from the mapping contract — no run yet")
        else:
            dedup = (
                faq_cell(getattr(faq, "dedup_within_file", None),
                         "load-pattern FAQ answer")
                or sheet_cell("", "needs_template",
                              "load-pattern FAQ: dedup_within_file is unanswered")
            )
        rows.append({
            "layer": sheet_cell(layer, "from_frd"),
            "target_schema": sheet_cell(target.schema_name, "from_frd"),
            "target_table": sheet_cell(", ".join(target.tables), "from_frd"),
            "load_strategy": sheet_cell(strategy_value, "synthetic", _LOAD_STRATEGY_TOOLTIP),
            "dedup_keys": dedup,
        })
    return rows


def _columns_rows(spec: ResolvedFeedSpec,
                  unmapped_rule_texts: set[str]) -> list[tuple[dict[str, dict], str]]:
    """(cells, feed_slug) per mapped column, workbook ordinal preserved."""
    rows: list[tuple[dict[str, dict], str]] = []
    ordinal = 0
    for segment in spec.segments:
        for field in segment.fields:
            ordinal += 1
            if field.value_spec and field.value_spec in unmapped_rule_texts:
                # Routed to Layer 2: badge says so; the model's candidate
                # text is NEVER used to fill the cell.
                transformation = sheet_cell(field.value_spec, "from_sttm_unmapped",
                                            "routed to Layer-2 review; shown verbatim "
                                            "from the STTM, never from the model")
            else:
                transformation = sheet_cell(field.value_spec or "", "from_sttm")
            rows.append((
                {
                    "ordinal": sheet_cell(ordinal, "from_sttm"),
                    "column_name": sheet_cell(field.stage_column, "from_sttm"),
                    "data_type": sheet_cell(field.stage_datatype, "from_sttm"),
                    "nullable": sheet_cell("yes" if field.nullable else "no", "from_sttm"),
                    "source_column": sheet_cell(field.source_column, "from_sttm"),
                    "transformation": transformation,
                },
                spec.feed_slug,
            ))
    return rows


# -- IIG-layout row builders --------------------------------------------------- #
# The real client layout (demo.metadata_sheet sourced from the anonymized
# fixtures/reference/SFMC_IIG.xlsx). Existing derivations map onto the real
# columns; anything the inputs don't state stays blank + needs_template, and
# framework-assigned IDs stay always_blank — honest coverage by design.

_SYNTHETIC_PATH_TOOLTIP = (
    "synthetic path shape (from the anonymized reference workbook); the real "
    "container/path are assigned at deployment"
)
_FRAMEWORK_VOCAB_TOOLTIP = (
    "framework vocabulary from the anonymized reference workbook — confirm "
    "with the framework team"
)


def frequency_cell(feed: FrdFeed, faq):
    if feed.frequency:
        return sheet_cell(feed.frequency, "from_frd")
    return (faq_cell(getattr(faq, "load_frequency", None),
                     "load-pattern FAQ answer")
            or sheet_cell("", "needs_template", "not stated in the FRD"))


def _standards_name_cell(config: Config, feed: FrdFeed, slug: str, faq,
                         kind: str, spec=None):
    """WF_/NB_ name from the engineering-standards patterns (input #2). post186: the
    product / sub-product codes the FRD states (``spec``; codegen.naming_codes)."""
    if faq is None:
        return None
    from codegen.emit.context import resolve_job_name, resolve_notebook_name
    from codegen.naming_codes import spec_codes

    builder = resolve_job_name if kind == "job" else resolve_notebook_name
    name = builder(config.engineering_standards, faq, slug,
                   source=feed.source_system, domain=feed.domain,
                   sub_domain=feed.sub_domain, lobs=feed.lobs,
                   codes=spec_codes(spec, config.engineering_standards))
    if not name:
        return None
    return sheet_cell(name, "from_standards",
                      "EDO naming standard pattern applied to FRD facts")


def _landing_cells(feed: FrdFeed, config: Config) -> tuple[dict, dict]:
    """(SRC_CONTAINER_NAME, SRC_ADLS_PATH) from the FRD landing convention."""
    from codegen.gate.derivations import location_scheme, split_location

    landing = feed_source_files(feed, config)["landing_root"]
    raw = str(landing["value"])
    scheme = location_scheme(raw)
    if scheme and not landing["synthetic"]:
        # M10.2: a location URI — the container is the authority's user part
        # (abfss://<container>@<account>…) or the authority itself; the path
        # is the URI's own path. Badge location_uri, nothing re-spelt.
        _s, authority, path = split_location(raw)
        container = authority.split("@", 1)[0] if "@" in authority else authority
        tooltip = f"location URI ({scheme}://) from the FRD ADLS Location"
        return (sheet_cell(container, "location_uri", tooltip),
                sheet_cell(path or "/", "location_uri", tooltip))
    value = raw.replace("\\", "/").strip("/")
    container, _, rest = value.partition("/")
    badge = "synthetic" if landing["synthetic"] else "from_frd"
    tooltip = _LANDING_TOOLTIP if landing["synthetic"] else None
    path = "/" + rest if rest else "/"
    # First ACFC run: the FRD's own punctuation never reaches the path cell —
    # normalised, with a path_normalised note (before / after) for the gate.
    from codegen.gate.derivations import normalise_path, path_normalised_flag

    normalised, changes = normalise_path(path)
    path_cell = sheet_cell(normalised, badge, tooltip)
    if changes:
        path_cell["badge_entry"]["path_note"] = path_normalised_flag(
            "SRC_ADLS_PATH", path, normalised, changes)
    return (sheet_cell(container, badge, tooltip), path_cell)


def _stage_names(feed: FrdFeed, spec: ResolvedFeedSpec | None):
    """(schema, table) of the stage target — resolved spec preferred."""
    if spec is not None:
        table = spec.detail_segment.stage_table
        return table.schema_name, table.table
    target = feed.stage_target
    return target.schema_name, ", ".join(target.tables or [])


def _adls_delta_row(feed: FrdFeed, config: Config, spec, faq,
                    unmapped: set[str], segment=None) -> dict[str, dict]:
    container, src_path = _landing_cells(feed, config)
    if segment is not None:
        stage_schema = segment.stage_table.schema_name
        stage_table = segment.stage_table.table
    else:
        stage_schema, stage_table = _stage_names(feed, spec)
    is_detail = segment is None or segment.segment == "Detail"
    cells = {
        "OBJECT_NAME": sheet_cell(feed.feed_name, "from_frd"),
        "DOMAIN": sheet_cell(feed.domain or "", "from_frd"),
        "SUBDOMAIN": sheet_cell(feed.sub_domain or "", "from_frd"),
        "SOURCE": _source_system_cell(feed),
        "FREQUENCY": frequency_cell(feed, faq),
        "LOB": feed_lob_cell(list(feed.lobs)),
        "SRC_CONTAINER_NAME": container,
        "SRC_ADLS_PATH": src_path,
        "SRC_FILE_NAME": sheet_cell("; ".join(feed.file_name_patterns), "from_frd"),
        "SRC_FORMAT": sheet_cell(feed.file_format, "from_frd"),
        "TGT_DATABASE_NAME": sheet_cell(stage_schema, "from_frd"),
        "TGT_TABLE_NAME": sheet_cell(stage_table, "from_frd"),
        "TGT_FORMAT": sheet_cell("delta", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
        "TGT_LOAD_OPTION": sheet_cell(
            config.demo.source_files.load_strategy.stage, "synthetic",
            _LOAD_STRATEGY_TOOLTIP),
        "HEADER_FLAG": (faq_cell(getattr(faq, "has_header", None),
                                 "load-pattern FAQ answer")
                        or sheet_cell("", "needs_template",
                                      "no header indicator in the FRD contract")),
    }
    claim_type = claim_type_cell(config)
    if claim_type is not None:
        cells["CLAIM_TYPE_ID"] = claim_type
    if feed.delimiter:
        cells["SRC_FILE_DELIMITER"] = sheet_cell(feed.delimiter, "from_frd")
    elif spec is not None:
        cells["SRC_FILE_DELIMITER"] = sheet_cell(spec.delimiter, "from_sttm")
    if spec is not None:
        fields = (list(segment.fields) if segment is not None
                  else [f for seg in spec.segments for f in seg.fields])
        cells["SRC_COLUMNS"] = sheet_cell(
            ",".join(f"{f.source_column}:{f.stage_column}" for f in fields),
            "from_sttm")
        cells["SRC_DATA_TYPE"] = sheet_cell(
            ",".join(f"{f.source_datatype}:{f.stage_datatype}" for f in fields),
            "from_sttm")
        cells["TGT_COLUMN_NAMES"] = sheet_cell(
            ",".join(f.stage_column for f in fields), "from_sttm")
        cells["TGT_DATA_TYPE"] = sheet_cell(
            ",".join(f.stage_datatype for f in fields), "from_sttm")
        cells["MANDATORY_FIELD_LIST"] = sheet_cell(
            ",".join(spec.not_null_columns), "from_sttm")
        if spec.not_null_columns:
            cells["TGT_PRIMARY_KEY"] = sheet_cell(
                ",".join(spec.not_null_columns), "from_sttm",
                "the mapping contract's natural key columns")
        if is_detail:
            cells["TGT_RJT_TABLE_NAME"] = sheet_cell(
                spec.errors_table.table, "from_sttm",
                "stage table + configured errors suffix")
            cells["RECYCL_ENBL_FLG"] = sheet_cell(
                "Y" if spec.recycle else "N", "from_frd")
            if spec.recycle:
                cells["RECYCL_TBL_NM"] = sheet_cell(
                    spec.recycle.recycle_table.table, "from_frd")
                cells["RECYCL_RETN_DAYS"] = sheet_cell(
                    spec.recycle.spec.recycle_window_days, "from_sttm")
            mapped_rules = [r for r in spec.validation_rules
                            if "mapped to" in r.lower()]
            if mapped_rules:
                cells["MAPPING_EXPRESSION"] = sheet_cell(
                    "; ".join(mapped_rules), "from_frd",
                    "FRD business rule(s), verbatim")
        if config.metadata.synthetic_path_slug:
            # M7.1: segments slugified like the names (no whitespace in a path).
            from codegen.emit.context import sanitize_name_part
            from codegen.gate.derivations import join_path

            tgt_path = "/" + join_path(sanitize_name_part(feed.domain),
                                       sanitize_name_part(feed.sub_domain),
                                       "Processed", stage_table)
        else:
            tgt_path = (f"/{feed.domain or ''}/{feed.sub_domain or ''}/Processed/{stage_table}"
                        ).replace("//", "/")
        cells["TGT_ADLS_PATH"] = sheet_cell(tgt_path, "synthetic", _SYNTHETIC_PATH_TOOLTIP)
    return cells


def _stg_std_row(feed: FrdFeed, config: Config, spec, faq,
                 unmapped: set[str]) -> list[dict[str, dict]]:
    if spec is None or spec.standard_table is None:
        return []
    # One STG→STD row per segment table when segments carry their own
    # standard tables (H/D/T are TABLES in both layers); flat feeds keep the
    # single feed-level row unchanged.
    legs = [
        (seg.stage_table, seg.standard_table, list(seg.fields))
        for seg in spec.segments if seg.standard_table is not None
    ] or [(
        spec.detail_segment.stage_table,
        spec.standard_table,
        [f for seg in spec.segments for f in seg.fields if f.standard_column],
    )]
    return [
        _stg_std_leg_row(feed, config, spec, faq, stage, standard, fields)
        for stage, standard, fields in legs
    ]


def _catalog_tooltip(table) -> str | None:
    """The catalog_map citation of a mapped catalog (multi-table rule 7), else
    no tooltip — unmapped cells render exactly as before."""
    from codegen.metadata_template import catalog_mapping_note

    note = catalog_mapping_note(table)
    return f"catalog{note}" if note else None


def _stg_std_leg_row(feed: FrdFeed, config: Config, spec, faq,
                     stage, standard, fields) -> dict[str, dict]:
    stage_schema = stage.schema_name
    stage_table = stage.table
    fields = [f for f in fields if f.standard_column]
    cells = {
        "OBJECT_NAME": sheet_cell(feed.feed_name, "from_frd"),
        "DOMAIN": sheet_cell(feed.domain or "", "from_frd"),
        "SUBDOMAIN": sheet_cell(feed.sub_domain or "", "from_frd"),
        "SOURCE": _source_system_cell(feed),
        "FREQUENCY": frequency_cell(feed, faq),
        "LOB": feed_lob_cell(list(feed.lobs)),
        "SRC_CATALOG_NAME": sheet_cell(stage.catalog or "", "from_frd",
                                       _catalog_tooltip(stage)),
        "SRC_SCHEMA_NAME": sheet_cell(stage_schema, "from_frd"),
        "SRC_TABLE_NAME": sheet_cell(stage_table, "from_frd"),
        "SRC_FORMAT": sheet_cell("delta", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
        "SRC_COLUMNS": sheet_cell(
            ",".join(f"{f.stage_column}:{f.standard_column}" for f in fields),
            "from_sttm"),
        "SRC_DATA_TYPE": sheet_cell(
            ",".join(f"{f.stage_datatype}:{f.standard_datatype}" for f in fields),
            "from_sttm"),
        "TGT_CATALOG_NAME": sheet_cell(standard.catalog or "", "from_frd",
                                       _catalog_tooltip(standard)),
        "TGT_SCHEMA_NAME": sheet_cell(standard.schema_name, "from_frd"),
        "TGT_TABLE_NAME": sheet_cell(standard.table, "from_frd"),
        "TGT_FORMAT": sheet_cell("delta", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
        "TGT_COLUMN_NAMES": sheet_cell(
            ",".join(f.standard_column for f in fields), "from_sttm"),
        "TGT_DATA_TYPE": sheet_cell(
            ",".join(f.standard_datatype or "" for f in fields), "from_sttm"),
        "TGT_LOAD_OPTION": sheet_cell(
            spec.standard_load_strategy or
            config.demo.source_files.load_strategy.standard,
            "from_frd" if spec.standard_load_strategy else "synthetic",
            None if spec.standard_load_strategy else _LOAD_STRATEGY_TOOLTIP),
    }
    if spec.not_null_columns:
        cells["TGT_PRIMARY_KEY"] = sheet_cell(
            ",".join(spec.not_null_columns), "from_sttm",
            "the mapping contract's natural key columns")
    return cells


_FREQUENCY_WORD_RE = __import__("re").compile(
    r"^\s*(daily|weekly|monthly|yearly|annual(?:ly)?|ad[-_ ]?hoc)",
    __import__("re").IGNORECASE)
_DAY_RE = __import__("re").compile(
    r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)",
    __import__("re").IGNORECASE)


def _frequency_parts(frequency: str | None) -> tuple[str | None, str | None]:
    """(leading frequency word, stated day) from FRD text like
    "Weekly Monday 8 PM" — parsed, never guessed; None when unstated."""
    if not frequency:
        return None, None
    word = _FREQUENCY_WORD_RE.match(frequency)
    day = _DAY_RE.search(frequency)
    return (word.group(1).upper() if word else None,
            day.group(1).capitalize() if day else None)


def _pipeline_schedule_rows(feed: FrdFeed, config: Config, spec, faq,
                            unmapped: set[str]) -> list[dict[str, dict]]:
    slug = normalize_feed_name(feed.feed_name)
    name_cell = _standards_name_cell(config, feed, slug, faq, "job", spec)
    rows = []
    layers = ["STAGE"]
    if (spec is not None and spec.standard_table is not None) or (
            spec is None and feed.standard_target.tables):
        layers.append("STANDARD")
    for layer in layers:
        frequency_word, day_of_schedule = _frequency_parts(feed.frequency)
        cells = {
            "PIPELINE_DESCRIPTION": sheet_cell(
                f"{feed.feed_name} ingestion ({layer.lower()})", "from_frd"),
            "PIPELINE_FREQUENCY": (
                sheet_cell(frequency_word, "from_frd",
                           f"FRD frequency: {feed.frequency!r}")
                if frequency_word else frequency_cell(feed, faq)),
            "APPLICATION_NAME": _source_system_cell(feed),
            "PROCESS_NAME": sheet_cell(feed.feed_name, "from_frd"),
            "LAYER_NAME": sheet_cell(layer, "from_frd"),
            **({"DAY_OF_SCHEDULE": sheet_cell(day_of_schedule, "from_frd",
                                              f"FRD frequency: {feed.frequency!r}")}
               if day_of_schedule else {}),
            "ACTIVE_FLAG": sheet_cell("Y", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "ACTIVE_END_DATE": sheet_cell("9999-12-31", "synthetic",
                                          _FRAMEWORK_VOCAB_TOOLTIP),
        }
        if name_cell:
            cells["PIPELINE_NAME"] = name_cell
        rows.append(cells)
    return rows


def _dq_rules_rows(feed: FrdFeed, config: Config, spec, faq,
                   unmapped: set[str]) -> list[dict[str, dict]]:
    if spec is None:
        return []
    rows = []
    if spec.recycle is not None:
        key_stage = {f.source_column: f.stage_column
                     for seg in spec.segments for f in seg.fields}.get(
            spec.recycle.spec.applies_to, spec.recycle.spec.applies_to)
        rows.append({
            "SEQUENCE_NO": sheet_cell(1, "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "RULE_TYPE": sheet_cell("Custom", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "RULE_CLASS": sheet_cell("ReferentialCheckRule", "synthetic",
                                     _FRAMEWORK_VOCAB_TOOLTIP),
            "ACTIVE_RULE_FLG": sheet_cell("Y", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "SOURCE_COLUMN": sheet_cell(key_stage, "from_frd",
                                        "FRD DQ: existence check driving the "
                                        "recycle table"),
            "INPUT_PARAM": sheet_cell(spec.recycle.reference_table, "from_frd",
                                      "reference table from the FRD DQ "
                                      "Functional Requirement"),
            "TARGET_COLUMN": sheet_cell(spec.recycle.reference_id_column, "from_frd"),
        })
    if spec.not_null_columns:
        joined = ",".join(spec.not_null_columns)
        rows.append({
            "SEQUENCE_NO": sheet_cell(len(rows) + 1, "synthetic",
                                      _FRAMEWORK_VOCAB_TOOLTIP),
            "RULE_TYPE": sheet_cell("Predefined", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "RULE_CLASS": sheet_cell("CheckRule", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "ACTIVE_RULE_FLG": sheet_cell("Y", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "SOURCE_COLUMN": sheet_cell(joined, "from_sttm",
                                        "the mapping contract's not-null columns"),
            "TARGET_COLUMN": sheet_cell(joined, "from_sttm",
                                        "the mapping contract's not-null columns"),
        })
    if spec.standard_table is not None:
        fields = [f.standard_column for seg in spec.segments
                  for f in seg.fields if f.standard_column]
        joined = ",".join(fields)
        rows.append({
            "SEQUENCE_NO": sheet_cell(len(rows) + 1, "synthetic",
                                      _FRAMEWORK_VOCAB_TOOLTIP),
            "RULE_TYPE": sheet_cell("STDDelta", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "RULE_CLASS": sheet_cell("LRTrimRule", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "ACTIVE_RULE_FLG": sheet_cell("Y", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "SOURCE_COLUMN": sheet_cell(joined, "from_sttm",
                                        "the mapping contract's standard columns"),
            "TARGET_COLUMN": sheet_cell(joined, "from_sttm",
                                        "the mapping contract's standard columns"),
        })
    return rows


# FRD Load Strategy phrase → the framework's TGT_REFRESH_TYPE vocabulary,
# per the reference IIG's DATABRICKS_NOTEBOOK_DETAILS rows (stage leg
# 'Overwrite', standard leg 'Append'). Truncate-and-load IS the overwrite
# refresh; the other LoadStrategy literals already speak the framework's
# vocabulary and pass through unchanged.
REFRESH_TYPE_BY_STRATEGY = {
    "Truncate and Load": "Overwrite",
}


def refresh_type_cell(frd_strategy, layer_label: str, fallback: str) -> dict:
    """TGT_REFRESH_TYPE for one notebook-details leg.

    Derived from the FRD's Load Strategy when the resolved spec carries it
    (badged from_frd with the citation); config stand-in otherwise.
    """
    if frd_strategy:
        refresh = REFRESH_TYPE_BY_STRATEGY.get(frd_strategy, frd_strategy)
        return sheet_cell(
            refresh, "from_frd",
            f"FRD Structural Metadata → Load Strategy ({layer_label}): "
            f"'{frd_strategy}' → framework refresh type '{refresh}' "
            "(reference IIG vocabulary)")
    refresh = REFRESH_TYPE_BY_STRATEGY.get(fallback, fallback)
    return sheet_cell(refresh, "synthetic", _LOAD_STRATEGY_TOOLTIP)


def _notebook_details_rows(feed: FrdFeed, config: Config, spec, faq,
                           unmapped: set[str]) -> list[dict[str, dict]]:
    slug = normalize_feed_name(feed.feed_name)
    job_cell = _standards_name_cell(config, feed, slug, faq, "job", spec)
    notebook_cell = _standards_name_cell(config, feed, slug, faq, "notebook", spec)
    strategy = config.demo.source_files.load_strategy
    rows = []
    layers = [("STAGE", "STG",
               spec.stage_load_strategy if spec else None, strategy.stage)]
    if (spec is not None and spec.standard_table is not None) or (
            spec is None and feed.standard_target.tables):
        layers.append(("STANDARD", "STD",
                       spec.standard_load_strategy if spec else None,
                       strategy.standard))
    for index, (layer, layer_label, frd_strategy, fallback) in enumerate(
            layers, start=1):
        cells = {
            "SEQ_NM": sheet_cell(index, "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "PROCESS_NAME": sheet_cell(
                f"{layer.capitalize()} Load for {feed.feed_name}", "from_frd"),
            "TGT_REFRESH_TYPE": refresh_type_cell(frd_strategy, layer_label,
                                                  fallback),
            "ACTIVE_FLAG": sheet_cell("Y", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
        }
        if job_cell:
            cells["PIPELINE_NAME"] = job_cell
        if notebook_cell:
            cells["DATABRICKS_NOTEBOOK_NAME"] = notebook_cell
        rows.append(cells)
    return rows


def _email_template_rows(feed: FrdFeed, config: Config, spec, faq,
                         unmapped: set[str]) -> list[dict[str, dict]]:
    recipients = ";".join(config.job.notification_emails)
    rows = []
    for status in ("Success", "Failed"):
        rows.append({
            "TEMPLATE_NAME": sheet_cell(feed.feed_name, "from_frd"),
            "PROCESS_NAME": sheet_cell(feed.feed_name, "from_frd"),
            "STATUS": sheet_cell(status, "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "ACTIVE_FLAG": sheet_cell("Y", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
            "SUBJECT": sheet_cell(f"{feed.feed_name} Load {status}", "synthetic",
                                  _FRAMEWORK_VOCAB_TOOLTIP),
            "EMAIL_TO": sheet_cell(
                recipients, "from_standards",
                "EDO coding standard: success AND failure alerts to the "
                "prod-support DL (synthetic stand-in address)"),
        })
    return rows


def _static_information_rows(feed: FrdFeed, config: Config, spec, faq,
                             unmapped: set[str]) -> list[dict[str, dict]]:
    return [{
        "FILE_NAME": sheet_cell("; ".join(feed.file_name_patterns), "from_frd"),
        "DESCRIPTION": sheet_cell(feed.feed_name, "from_frd"),
        "LOB": feed_lob_cell(list(feed.lobs)),
        "FILE_TYPE": sheet_cell(feed.file_format, "from_frd"),
        "SUPPLIER": _source_system_cell(feed),
        "vendor_name": _source_system_cell(feed),
        "FREQUENCY": frequency_cell(feed, faq),
        "ACTIVE_TERM_STATUS": sheet_cell("Y", "synthetic", _FRAMEWORK_VOCAB_TOOLTIP),
        "PROCESS_NAME": sheet_cell(feed.feed_name, "from_frd"),
        "domain": sheet_cell(feed.domain or "", "from_frd"),
        "subdomain": sheet_cell(feed.sub_domain or "", "from_frd"),
    }]


def _adls_delta_rows(feed, config, spec, faq, unmapped):
    if spec is not None and spec.is_segmented:
        # One file→stage row per segment table (H/D/T are TABLES).
        return [_adls_delta_row(feed, config, spec, faq, unmapped, segment=seg)
                for seg in spec.segments]
    return [_adls_delta_row(feed, config, spec, faq, unmapped)]


# tab name (verbatim from the client IIG workbook) -> row builder
_IIG_TAB_BUILDERS = {
    "DATA_FACTORY_PIPELINE_SCHEDULE": _pipeline_schedule_rows,
    "ADLS_DELTA_INGESTION_DETAILS": _adls_delta_rows,
    "STGDELTA_STDDELTA_INGESTION_DET": _stg_std_row,
    "DATA_QUALITY_RULES": _dq_rules_rows,
    "DATABRICKS_NOTEBOOK_DETAILS": _notebook_details_rows,
    "EMAIL_TEMPLATE_CONFIG": _email_template_rows,
    "ALL_FILES_STATIC_INFORMATION": _static_information_rows,
}


def feed_from_spec(spec: ResolvedFeedSpec) -> FrdFeed:
    """Feed-level facts reconstructed from a resolved spec, for runs whose FRD
    is not the demo contract — every value is the run's own reconciled fact."""
    from codegen.contracts.frd import TargetSpec

    stage_tables = [s.stage_table.table for s in spec.segments]
    if spec.recycle is not None:
        stage_tables.append(spec.recycle.recycle_table.table)
    standard_tables = sorted({
        s.standard_table.table for s in spec.segments if s.standard_table
    } | ({spec.standard_table.table} if spec.standard_table else set()))
    return FrdFeed(
        feed_name=spec.feed_name,
        source_system=spec.source_system,
        file_name_patterns=spec.file_name_patterns,
        file_format=spec.file_format,
        delimiter=spec.delimiter,
        record_segments=(
            [s.segment for s in spec.segments] if spec.is_segmented else []),
        frequency=spec.frequency,
        load_windows_sla=spec.load_windows_sla,
        lobs=spec.lobs,
        domain=spec.domain,
        sub_domain=spec.sub_domain,
        landing_location=spec.landing_location,
        archive_location=spec.archive_location,
        # post214: the MandatoryColumnCheckRule's error code (the FRD's error table)
        mandatory_error_code=spec.frd_mandatory_error_code,
        mandatory_error_source=spec.frd_mandatory_error_source,
        stage_target=TargetSpec(
            catalog=spec.segments[0].stage_table.catalog,
            schema=spec.segments[0].stage_table.schema_name,
            tables=stage_tables,
            load_strategy=spec.stage_load_strategy,
        ),
        standard_target=TargetSpec(
            catalog=(spec.standard_table.catalog if spec.standard_table else None),
            schema=(spec.standard_table.schema_name if spec.standard_table else None),
            tables=standard_tables,
            load_strategy=spec.standard_load_strategy or "Append",
        ),
        validation_rules=spec.validation_rules,
        recycle_rule=(spec.recycle.frd_rule_text if spec.recycle else None),
        history_backfill=None,
        archive_retention=spec.archive_retention,
        phi_pii_notes=None,
        sttm_reference=None,
        requirement_ids=[],
        frequency_mentions=list(spec.frequency_mentions),
    )


# -- payload ------------------------------------------------------------------- #


def metadata_sheet_payload(
    config: Config,
    base_dir: Path,
    specs: list[ResolvedFeedSpec] | None = None,
    unmapped_by_slug: dict[str, set[str]] | None = None,
    run_label: str | None = None,
    faq_by_slug: dict | None = None,
    frd_path: Path | None = None,
    template: str | None = None,
    conventions_profile: str | None = None,
) -> dict:
    """The whole preview. ``specs`` (a run's resolved feeds) populate the
    STTM-derived cells; without them the ``columns`` tab is empty with an
    explicit state and STTM-derived cells fall back to needs_template.
    ``template`` (M4) picks an IIG template version; the default
    ``iig_v1`` is ``demo.metadata_sheet`` rendered exactly as before."""
    demo_fallback = frd_path is None
    if demo_fallback:
        frd_path = base_dir / config.contracts.dir / config.demo.frd
    if frd_path.is_file():
        contract_feeds = FrdContract.model_validate(
            json.loads(frd_path.read_text(encoding="utf-8"))).feeds
    elif demo_fallback and specs:
        # post247: a RUN whose FRD contract is not in contracts.dir falls back to the
        # demo contract, which covers none of a real run's feeds (its rows are filtered
        # away per feed). An install without the demo fixture (the unified agent's copy)
        # is that same case: the specs' own feeds, never a crash.
        contract_feeds = []
    else:
        raise FileNotFoundError(f"demo FRD contract not found: {frd_path}")

    template_name, template_cfg = config.metadata.resolve(template)
    if template_cfg is not None:
        # 2026-10-14: the run's environment fills the template's environment_cells
        from codegen.environments import apply_environment

        template_cfg = apply_environment(template_cfg, config)
    profile = config.conventions.get(conventions_profile)
    sheet = template_cfg if template_cfg is not None else config.demo.metadata_sheet
    always_blank = set(sheet.always_blank)
    spec_by_id = {s.feed_id: s for s in (specs or [])}
    unmapped_by_slug = unmapped_by_slug or {}
    faq_by_slug = faq_by_slug or {}

    # Feeds to render rows for: the contract's feeds (the pre-run preview),
    # plus any resolved spec the contract does NOT cover (a run on a pair
    # outside the demo contract, e.g. CAQH) — its feed-level facts come from
    # the run's own ResolvedFeedSpec, so the rows reflect the actual run.
    feed_rows: list[FrdFeed] = list(contract_feeds)
    covered = {normalize_feed_name(f.feed_name) for f in contract_feeds}
    for spec in specs or []:
        if spec.feed_id not in covered:
            feed_rows.append(feed_from_spec(spec))
    if template_cfg is not None:
        # post177: a `frequency: run` pipeline role takes the frequency every feed
        # of the run states (the contract's feeds), else it stays blank + flagged.
        # A contract that covers none of the run's specs is not this run's (the demo
        # fallback): then the specs' own feeds are the run.
        from codegen.metadata_template import with_run_frequency

        run_feeds = (list(contract_feeds)
                     if not specs or any(s.feed_id in covered for s in specs)
                     else [f for f in feed_rows if normalize_feed_name(f.feed_name)
                           in {s.feed_id for s in specs}])
        template_cfg = with_run_frequency(
            template_cfg, run_feeds,
            lambda f: faq_by_slug.get(normalize_feed_name(f.feed_name)))

    tabs: dict[str, dict] = {}
    for name, tab in sheet.tabs.items():
        rows: list[dict] = []
        if name == "file_layout":
            for feed in feed_rows:
                slug = normalize_feed_name(feed.feed_name)
                spec = spec_by_id.get(slug)
                rows.append(_row(tab.headers, always_blank,
                                 _file_layout_row(feed, config, spec,
                                                  faq=faq_by_slug.get(slug)),
                                 feed_slug=slug))
        elif name == "load_config":
            for feed in feed_rows:
                slug = normalize_feed_name(feed.feed_name)
                spec = spec_by_id.get(slug)
                for cells in _load_config_rows(feed, config, spec,
                                               faq=faq_by_slug.get(slug)):
                    rows.append(_row(tab.headers, always_blank, cells,
                                     feed_slug=slug))
        elif name == "columns":
            for spec in specs or []:
                unmapped = unmapped_by_slug.get(spec.feed_slug, set())
                for cells, slug in _columns_rows(spec, unmapped):
                    rows.append(_row(tab.headers, always_blank, cells, feed_slug=slug))
        elif template_cfg is not None:
            from codegen.metadata_template import template_tab_rows

            for feed in feed_rows:
                slug = normalize_feed_name(feed.feed_name)
                spec = spec_by_id.get(slug)
                for cells in template_tab_rows(name, feed, config, spec,
                                               faq_by_slug.get(slug), template_cfg,
                                               profile=profile):
                    cells = {**cells, **audit_by_cells(tab.headers, faq_by_slug.get(slug))}
                    rows.append(_row(tab.headers, always_blank, cells, feed_slug=slug))
        elif name in _IIG_TAB_BUILDERS:
            builder = _IIG_TAB_BUILDERS[name]
            for feed in feed_rows:
                slug = normalize_feed_name(feed.feed_name)
                spec = spec_by_id.get(slug)
                unmapped = unmapped_by_slug.get(slug, set())
                for cells in builder(feed, config, spec,
                                     faq_by_slug.get(slug), unmapped):
                    cells = {**cells, **audit_by_cells(tab.headers, faq_by_slug.get(slug))}
                    rows.append(_row(tab.headers, always_blank, cells,
                                     feed_slug=slug))
        entry: dict = {"headers": list(tab.headers), "rows": rows}
        if name == "columns" and not specs:
            entry["state"] = NO_RUN_STATE
        tabs[name] = entry

    derived = synthetic = needs_template = total = 0
    for tab in tabs.values():
        for row in tab["rows"]:
            for entry in row["badges"].values():
                total += 1
                badge = entry["badge"]
                if badge in DERIVED_BADGES:
                    derived += 1
                elif badge == "synthetic":
                    synthetic += 1
                else:
                    needs_template += 1

    payload = {
        "layout_note": LAYOUT_NOTE,
        "run_label": run_label,
        "tabs": tabs,
        "coverage": {
            "derived": derived,
            "synthetic": synthetic,
            "needs_template": needs_template,
            "total": total,
        },
    }
    if template_cfg is not None:
        # M4: non-default templates name themselves and their blank list;
        # the iig_v1 payload is unchanged (byte-identical artefacts).
        payload["template"] = template_name
        payload["always_blank"] = list(sheet.always_blank)
    return payload


# -- xlsx export --------------------------------------------------------------- #

_BADGE_FILLS = {
    "from_sttm": "C6EFCE",           # light green
    "from_sttm_unmapped": "C6EFCE",  # light green (same family)
    "from_frd": "DDEBF7",            # light blue
    "from_faq": "E4DFEC",            # light purple — engineer-answered input
    "from_standards": "CCECE6",      # light teal — EDO standards input
    "location_uri": "DDEBF7",        # light blue — from the FRD, as a location URI (M10.2)
    "synthetic": "FFE699",           # amber
    "needs_template": "D9D9D9",      # grey
}


def pin_workbook_properties(workbook: Workbook) -> None:
    """Byte-stable output doctrine: no wall-clock timestamps in artefacts."""
    from datetime import datetime

    fixed = datetime(2026, 1, 1)
    workbook.properties.created = fixed
    workbook.properties.modified = fixed


def build_workbook(payload: dict) -> Workbook:
    """One worksheet per tab + a ``_provenance`` sheet, cells filled by badge."""
    workbook = Workbook()
    pin_workbook_properties(workbook)
    workbook.remove(workbook.active)
    provenance_rows: list[tuple] = []

    for tab_name, tab in payload["tabs"].items():
        sheet = workbook.create_sheet(title=tab_name)
        headers = tab["headers"]
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row_index, row in enumerate(tab["rows"], start=2):
            sheet.append([row["values"][h] for h in headers])
            for col_index, header in enumerate(headers, start=1):
                entry = row["badges"][header]
                badge = entry["badge"]
                sheet.cell(row=row_index, column=col_index).fill = PatternFill(
                    start_color=_BADGE_FILLS[badge],
                    end_color=_BADGE_FILLS[badge],
                    fill_type="solid",
                )
                provenance_rows.append((
                    tab_name, row_index, header,
                    BADGE_LABELS[badge], entry.get("tooltip", ""),
                ))

    provenance = workbook.create_sheet(title="_provenance")
    provenance.append(["tab", "row", "header", "badge", "tooltip"])
    for cell in provenance[1]:
        cell.font = Font(bold=True)
    for entry in provenance_rows:
        provenance.append(list(entry))
    return workbook


def stable_workbook_bytes(workbook: Workbook) -> bytes:
    """Byte-stable .xlsx serialization (repo doctrine: no wall-clock in
    artefacts). openpyxl stamps ``modified`` and the zip member headers with
    now() at save time; this rewrites both to a fixed instant so the same
    workbook always serializes to the same bytes."""
    import re
    import zipfile

    from codegen.xlsx_safe import neutralize_formulas

    # P0-5: document text is data - a cell starting '=' is never a formula
    neutralize_formulas(workbook)
    buffer = io.BytesIO()
    workbook.save(buffer)
    source = zipfile.ZipFile(io.BytesIO(buffer.getvalue()))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as destination:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == "docProps/core.xml":
                # Only the timestamp text is replaced: the element keeps its
                # attributes, incl. the xmlns:xsi openpyxl declares on it
                # (dropping it made the part unreadable under lxml).
                data = re.sub(
                    rb"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)",
                    rb"\g<1>2026-01-01T00:00:00Z\g<2>",
                    data,
                )
            pinned = zipfile.ZipInfo(info.filename, date_time=(2026, 1, 1, 0, 0, 0))
            pinned.compress_type = zipfile.ZIP_DEFLATED
            pinned.external_attr = info.external_attr
            destination.writestr(pinned, data)
    return out.getvalue()


def workbook_bytes(payload: dict) -> bytes:
    """In-memory .xlsx — nothing is written to disk on the serving path."""
    return stable_workbook_bytes(build_workbook(payload))


def workbook_filename(payload: dict) -> str:
    return f"metadata_sheet_preview_{payload.get('run_label') or 'pre-run'}.xlsx"

"""The shape corpus - READER_GENERALIZATION Phase 0 (D3, Soham 2026-12-04).

One synthetic replica (no client values) per document shape the reader was taught
(READER_GENERALIZATION.md §1's catalogue), each with the contract values today's reader
must extract from it. It is the ORACLE for the generic reader (Phase 1's statement
extractor reports coverage against it; Phase 2's shadow resolver diffs against it).

A replica reuses the builder of the test that introduced its shape (no second copy of
any document), and its `expect` is copied from that test's assertions:

- reader "frd"       : layout.resolve.resolve_frd + extract.frd_docx.read_frd (the run path);
                       keys are contract paths, e.g. "feeds[0].stage_target.load_strategy"
- reader "frd_direct": extract.frd_docx.extract_frd_contract (the reader without layout)
- reader "sttm"      : layout.discover.discover; keys are answer keys
                       "sheets[<i>]/<layer>/<role>" (layer "*" = any band) -> column number

MISSING lists catalogue shapes with no replica yet, each with its reason. A new reader
shape (a BUG_FIX_LOG entry that adds parser code) adds a replica here.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent


@dataclass(frozen=True)
class Replica:
    id: str
    version: str                 # the version that taught the reader this shape
    shape: str                   # generic words only
    reader: str                  # frd | frd_direct | sttm
    build: Callable[[Path], Path]
    expect: dict[str, Any]
    source_test: str             # tests/<file>::<test> the expectation is copied from
    tags: tuple[str, ...] = field(default=())


# ---------------------------------------------------------------- builders


def _post168(tmp: Path) -> Path:
    from acfc_shapes import family_e_multi as fm
    from test_frd_labelled_lines import CELL

    path = tmp / "FRD.docx"
    path.write_bytes(fm.build_frd(format_cell=CELL))
    return path


def _post192(tmp: Path) -> Path:
    from test_frd_line_fields_post192 import PROSE, _frd

    return _frd(tmp, frequency=None, requirement_cell=PROSE)


def _post196(tmp: Path) -> Path:
    from test_frd_requirement_blocks_post196 import FILES, _cell, _frd

    return _frd(tmp, [_cell(f) for f in FILES])


def _post233(tmp: Path) -> Path:
    from acfc_shapes.common import xlsx_bytes
    from test_band_gap_post233 import _workbook

    path = tmp / "STTM.xlsx"
    path.write_bytes(xlsx_bytes(_workbook(notes_title=True, notes_header=True)))
    return path


def _post172(tmp: Path) -> Path:
    from acfc_shapes import family_e_multi as fm
    from test_frd_labelled_lines import WEEKLY

    path = tmp / "FRD.docx"
    path.write_bytes(fm.build_frd(format_cell=WEEKLY, frequency=""))
    return path


def _post175(tmp: Path) -> Path:
    from acfc_shapes import family_e_multi as fm

    path = tmp / "FRD.docx"
    path.write_bytes(fm.build_frd(format_cell="File Format: .txt\nEncoding: UTF-8"))
    return path


def _post179(tmp: Path) -> Path:
    from test_frd_nested_tables import _frd

    return _frd(tmp, [["Vendor", "Target Table"], ["VENDOR_A", "syn_claims_hist"]])


def _post207(tmp: Path) -> Path:
    from test_landing_domain_post207 import _frd

    return _frd(tmp, [["Domain -Care\nSubdomain-Programs", "Stage-stg_x\nStandard-x", ""]])


def _files_post196() -> list[str]:
    from test_frd_requirement_blocks_post196 import FILES

    return list(FILES)


REPLICAS: list[Replica] = [
    Replica("labelled_lines_format_delimiter", "post168",
            "a cell of label: value lines, one field per line", "frd_direct", _post168,
            {"feeds[0].file_format": ".txt", "feeds[0].delimiter": "Pipe Delimited"},
            "tests/test_frd_labelled_lines.py::"
            "test_the_reader_takes_the_format_and_the_delimiter_from_their_lines",
            ("label_value_line",)),
    Replica("labelled_line_with_no_row", "post192",
            "a field with no row, stated on one labelled line", "frd", _post192,
            {"feeds[0].frequency": "Weekly"},
            "tests/test_frd_line_fields_post192.py::"
            "test_a_field_with_no_row_is_placed_at_its_one_labelled_line",
            ("label_value_line",)),
    Replica("requirement_load_type_blocks", "post196",
            "per-requirement Load Type blocks and file names", "frd", _post196,
            {"feeds[0].stage_target.load_strategy": "Truncate and Load",
             "feeds[0].standard_target.load_strategy": "Upsert",
             "feeds[0].file_name_patterns": _files_post196},
            "tests/test_frd_requirement_blocks_post196.py::"
            "test_requirement_load_type_blocks_and_file_names_are_read",
            ("heading_block", "scope_requirement")),
    Replica("labelled_line_fills_a_blank_row", "post172",
            "a label: value line fills another field's blank row", "frd_direct", _post172,
            {"feeds[0].file_format": ".csv", "feeds[0].frequency": "Weekly"},
            "tests/test_frd_labelled_lines.py::"
            "test_a_line_fills_another_field_whose_own_row_is_blank",
            ("label_value_line",)),
    Replica("labelled_line_unknown_skipped", "post175",
            "a label: value cell with a line no field knows", "frd_direct", _post175,
            {"feeds[0].file_format": ".txt", "feeds[0].delimiter": None},
            "tests/test_frd_labelled_lines.py::test_an_unknown_line_is_skipped_and_flagged",
            ("label_value_line",)),
    Replica("nested_table_in_a_cell", "post179",
            "a target-table cell holding a nested table", "frd_direct", _post179,
            {"feeds[0].stage_target.tables": ["syn_claims_hist"]},
            "tests/test_frd_nested_tables.py::"
            "test_a_nested_target_table_cell_names_its_table_column",
            ("nested_table",)),
    Replica("requirement_key_sets", "post197",
            "keys stated after a phrase in each requirement", "frd", _post196,
            {"feeds[0].key_statement": "LOB, MEMBER_ID"},
            "tests/test_frd_requirement_keys_post197.py::"
            "test_one_key_set_for_every_requirement_is_the_feeds",
            ("heading_block", "scope_requirement")),
    Replica("domain_cell_label_less_row", "post207",
            "Domain / Subdomain lines in a label-less row", "frd", _post207,
            {"feeds[0].domain": "Care", "feeds[0].sub_domain": "Programs"},
            "tests/test_landing_domain_post207.py::"
            "test_a_domain_cell_in_a_label_less_row_is_placed_and_split",
            ("label_value_line",)),
    Replica("column_between_band_titles", "post233",
            "a titled column between two band titles", "sttm", _post233,
            {"sheets[0]/*/recycle_flag": 18},
            "tests/test_band_gap_post233.py::test_recycle_flag_stays_placed"),
]

# catalogue shapes with no replica yet: version -> why
MISSING: dict[str, str] = {
    "post174": "a vocabulary approval (an answer proposes a label) - no document shape",
    "post227": "its test reads the pair-1 contracts, no built document - a replica to add",
    # to add with an STTM-contract / pair reader (Phase 0 continued):
    "post156": "one sheet, several tables -> a feed per table (reader: pair)",
    "post160": "FRD-only stage tables set aside (reader: pair)",
    "post161": "a mapping sheet per feed (reader: sttm contract)",
    "post180": "a record-type column makes the sheet segmented (reader: sttm contract)",
    "post183": "a marker-word table cell names no table (reader: pair facts)",
    "post189": "a stated file pattern + labelled landing paths (reader: pair)",
    "post209": "a label | value sheet states format and delimiter (reader: pair gap fill)",
    "post225": "helper-sheet headers found by content (reader: parse_workbook)",
    "post228": "side-sheet rows at their headers' columns (reader: auxiliary sheet)",
    "post229": "the segmented block at any start column (reader: sttm contract, vs base)",
    "post118": "a stated STD load strategy makes the feed two-layer (reader: discover_frd)",
    "post57": "a landing label stripped only when it names the field (strip_labels)",
    "post84": "a label line and the next line state the landing (in-memory content)",
    "post176": "the layout model points at a refused cell's line (reader: pair, mock model)",
}


# ---------------------------------------------------------------- reading

_STEP = re.compile(r"([A-Za-z_]\w*)(?:\[(\d+)\])?")


def contract_value(obj: Any, path: str) -> Any:
    """`feeds[0].stage_target.load_strategy` on a contract (pydantic models / lists)."""
    for part in path.split("."):
        m = _STEP.fullmatch(part)
        if m is None:
            raise KeyError(path)
        obj = getattr(obj, m.group(1))
        if m.group(2) is not None:
            obj = obj[int(m.group(2))]
    return obj


def sttm_value(profile: Any, key: str) -> Any:
    """`sheets[<i>]/<layer>/<role>` -> the column the role sits in (None = not placed)."""
    m = re.fullmatch(r"sheets\[(\d+)\]/([^/]+)/([^/]+)", key)
    if m is None:
        raise KeyError(key)
    sheet = profile.sheets[int(m.group(1))]
    columns = [b.roles[m.group(3)] for b in sheet.bands
               if (m.group(2) == "*" or b.layer == m.group(2)) and m.group(3) in b.roles]
    return columns[0] if len(columns) == 1 else (columns or None)


def read(replica: Replica, tmp: Path, config) -> Callable[[str], Any]:
    """Run today's reader on the replica; returns key -> extracted value."""
    path = replica.build(tmp)
    if replica.reader == "sttm":
        from codegen.layout.discover import discover

        profile = discover(path, config.extractor).profile
        return lambda key: sttm_value(profile, key)
    if replica.reader == "frd_direct":
        from codegen.extract.frd_docx import extract_frd_contract

        contract, _ = extract_frd_contract(path, config, generated_date="2026-12-04")
    elif replica.reader == "frd":
        from codegen.extract.frd_docx import read_frd
        from codegen.layout.resolve import resolve_frd

        doc, content = resolve_frd(path, config, use_cache=False,
                                   runtime_cache_dir=tmp / "rt")
        contract = read_frd(content, doc.profile, config, document_name=path.name,
                            generated_date="2026-12-04")
        contract = contract[0] if isinstance(contract, tuple) else contract
    else:
        raise ValueError(replica.reader)
    return lambda key: contract_value(contract, key)


def expected(value: Any) -> Any:
    return value() if callable(value) else value

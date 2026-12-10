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
- reader "pair"      : layout.resolve.resolve_pair on (STTM workbook, FRD .docx or contract
                       JSON) - the build returns both; keys are paths on the pair's
                       resolved FRD contract (the STTM's gap fills applied)
- reader "chain"     : the harness chain on (STTM workbook, FRD .docx), mock, offline:
                       `codegen layout --frd-contract-out` then `codegen extract-sttm`;
                       keys "frd:<path>" / "sttm:<path>" on the two contracts
- reader "workbook"  : extract.workbook.parse_workbook (the MAPPING- workbook's flat IR);
                       keys are paths on the IR, e.g. "file_details[*].frequency"
- reader "sttm_ir"   : layout.discover.discover + extract.generic.read_workbook; keys are
                       paths on the generic reader's IR, e.g. "auxiliary[kind=dq_rules].rows"
- reader "sttm_contract": extract.extract_contract on (STTM workbook, FRD contract JSON);
                       keys are paths on the STTM contract
- reader "stated"    : resolve.stated.strip_labels on each feed of an FRD contract JSON;
                       keys are paths on the contract with the labels stripped
- reader "frd_content": extract.frd_docx on an in-memory DocxContent (the build returns
                       it); the one key "requirement_landings" = [(path, table), ...]
- reader "resolved"  : resolve.resolver.resolve_pair on (STTM workbook, FRD) - an FRD
                       .docx goes through the chain, an FRD contract JSON through
                       extract_contract; keys "specs[<i>].<path>" on the resolved specs, and
                       "starts_check[<i>]" = check_fixed_width_starts' reason code (None = passes)
- reader "hedis"     : layouts.hedis_consumption.read_workbook; keys are paths on the
                       gold contract
A replica's `overlays` (repo-relative) are loaded on top of the suite's config (and given
to the chain); its `patches` ((module, attribute path, value), e.g. the mock layout model's
line answers) are applied while it is read and restored after.
A path step `name[*]` maps the rest of the path over a list, `name[attr=value]` picks the
one item whose `attr` (dotted: `target.table`) reads `value`; a key ending "|set"
compares the sorted distinct values (flattened one level).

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
    reader: str                  # see the module docstring
    build: Callable[[Path], Any]  # a path; (sttm, frd) for "pair" / "chain" / "sttm_contract"
    expect: dict[str, Any]
    source_test: str             # tests/<file>::<test> the expectation is copied from
    tags: tuple[str, ...] = field(default=())
    overlays: tuple[str, ...] = field(default=())
    patches: tuple[tuple[str, str, Any], ...] = field(default=())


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


def _post189_pattern(tmp: Path) -> Path:
    from acfc_shapes import family_e_multi as fm
    from test_tracker_incidents_post189 import PATTERN_LINE, SAMPLES

    path = tmp / "FRD.docx"
    path.write_bytes(fm.build_frd(files=[*SAMPLES, PATTERN_LINE]))
    return path


def _post189_landing(tmp: Path) -> Path:
    from acfc_shapes import family_e_multi as fm
    from test_tracker_incidents_post189 import NOTE, RAW

    cell = f"Raw Path:\n{RAW}/<File.extn>\nDaily File :\n{RAW}/daily/<File.extn>"
    path = tmp / "FRD.docx"
    path.write_bytes(fm.build_frd(adls_location=cell, inbound_path=NOTE))
    return path


def _raw_post189() -> str:
    from test_tracker_incidents_post189 import RAW

    return RAW + "/"


def _post209(tmp: Path) -> tuple[Path, Path]:
    from post73_pairs import frd
    from test_detail_sheet_meta_post209 import DETAILS, _workbook

    sttm = _workbook(tmp / "STTM.xlsx", DETAILS)
    return sttm, frd(tmp / "frd.contract.json", file_format=None, delimiter=None)


def _post183(tmp: Path) -> tuple[Path, Path]:
    """Pair 1's FRD with no stage table named, against an STTM whose unmapped row's
    table cells read the marker word (the test's second pass, the gap fill)."""
    import json

    from codegen.config import load_config
    from codegen.extract.frd_docx import contract_to_json
    from codegen.layout.resolve import resolve_pair
    from test_sttm_marker_tables import CONFIG, DATE, PAIR_1_FRD, _marked_workbook

    sttm = _marked_workbook(tmp / "STTM.xlsx")
    first = resolve_pair(sttm, PAIR_1_FRD, load_config(CONFIG), provider=None,
                         cache_dirs=[], generated_date=DATE)
    data = json.loads(contract_to_json(first.frd_contract))
    data["feeds"][0]["stage_target"]["tables"] = []
    frd_in = tmp / "frd_in.json"
    frd_in.write_text(json.dumps(data), encoding="utf-8")
    return sttm, frd_in


def _table_post183() -> list[str]:
    from acfc_shapes import pair1

    return [pair1.TABLE]


def _post156(tmp: Path) -> tuple[Path, Path]:
    from acfc_shapes import one_sheet_tables as ost

    sttm, frd = tmp / "STTM_nb_provider.xlsx", tmp / "FRD_nb_provider.docx"
    ost.build_sttm().save(sttm)
    frd.write_bytes(ost.build_frd())
    return sttm, frd


def _stages_post156() -> list[str]:
    from acfc_shapes import one_sheet_tables as ost

    return [stage for stage, _std, _cols in ost.TABLES.values()]


def _stage_lists_post156() -> list[list[str]]:
    return [[t] for t in _stages_post156()]


def _post180(tmp: Path) -> tuple[Path, Path]:
    from acfc_shapes import family_e_multi as fm
    from test_list_cell_split import _sttm

    sttm = _sttm(tmp / "STTM_seg.xlsx", segmented=True)
    frd = tmp / "FRD_remit.docx"
    frd.write_bytes(fm.build_frd([], name="Northwind Remittance Data", table=""))
    return sttm, frd


def _post225(tmp: Path) -> Path:
    """File Details under a title row, every header upper-cased with a colon."""
    from test_helper_sheets_post225 import _workbook

    return _workbook(tmp / "sttm.xlsx", details_above=[["File Details"]],
                     details_header=["VENDOR:", "FILE_NAME", "File Description", "Location",
                                     " Frequency "],
                     history_header=["DATE:", "VERSION:", "Author(s)", "Change"])


def _post228(tmp: Path) -> Path:
    """Family E's workbook with an empty column A in its DQ and File Details sheets."""
    from acfc_shapes import sttm as sttm_fixtures
    from acfc_shapes.common import xlsx_bytes

    wb = sttm_fixtures.build_pair5()
    for name in ("Sheet1", "File Details"):
        wb[name].insert_cols(1)
    path = tmp / "STTM_aux.xlsx"
    path.write_bytes(xlsx_bytes(wb))
    return path


def _post229(tmp: Path) -> tuple[Path, Path]:
    """The segmented golden with an empty column A on every sheet."""
    import json

    from segmented_fixture import build_workbook, frd_contract_dict

    wb = build_workbook()
    for ws in wb.worksheets:
        ws.insert_cols(1)
    sttm, frd = tmp / "segmented.xlsx", tmp / "frd.contract.json"
    wb.save(sttm)
    frd.write_text(json.dumps(frd_contract_dict()), encoding="utf-8")
    return sttm, frd


def _post118(tmp: Path) -> Path:
    from test_frd_multi_object import _f1_pair2_with_target_schema

    return _f1_pair2_with_target_schema(tmp, "stg_vendor_b")


def _post57(landing: str) -> Callable[[Path], Path]:
    def build(tmp: Path) -> Path:
        from test_stated_landing import _frd

        return _frd(tmp / "frd.json", landing)
    return build


def _post84(_tmp: Path):
    from test_requirement_landing import _content

    return _content()


def _post160(tmp: Path) -> tuple[Path, Path]:
    """Family E's workbook against an FRD contract naming two stage tables more than the
    STTM maps."""
    import json

    from post51_pairs import family_e_frd, family_e_workbook
    from test_sttm_authoritative_tables import EXTRA

    frd = family_e_frd(tmp / "frd.json")
    data = json.loads(frd.read_text(encoding="utf-8"))
    data["feeds"][0]["stage_target"]["tables"] += EXTRA
    frd.write_text(json.dumps(data), encoding="utf-8")
    return family_e_workbook(tmp / "p3.xlsx", [None]), frd


def _extra_post160() -> list[str]:
    from test_sttm_authoritative_tables import EXTRA

    return list(EXTRA)


def _post161(tmp: Path) -> Path:
    from acfc_shapes import hedis_h4

    path = tmp / "SYN_HEDIS_XREF.xlsx"
    hedis_h4.build().save(path)
    return path


def _post176(tmp: Path) -> tuple[Path, Path]:
    """A format cell of labels no reader knows (the model names its lines)."""
    from acfc_shapes import family_e_multi as fm

    sttm, frd = tmp / "STTM_nb.xlsx", tmp / "FRD_nb.docx"
    fm.build_sttm().save(sttm)
    frd.write_bytes(fm.build_frd(format_cell="Kind Of File: .txt\nSeparator: Pipe Delimited"))
    return sttm, frd


PAIR_1_STTM = REPO / "fixtures" / "acfc_shapes" / "sttm" / "pair_1_family_a.xlsx"
PAIR_1_FRD = REPO / "fixtures" / "acfc_shapes" / "frd" / "f1_pair_1.docx"
PAIR_1_OVERLAY = "fixtures/acfc_shapes/pair_1/config_overlay.yaml"


def _post227(tmp: Path, lost: int = 5) -> tuple[Path, Path]:
    """Pair 1's fixed-width STTM with ``lost`` Start cells empty (formula results lost)."""
    from openpyxl import load_workbook

    wb = load_workbook(PAIR_1_STTM)
    left = lost
    for row in wb["FEED_1_MAPPING"].iter_rows(min_row=16):
        if left and isinstance(row[5].value, int):        # column F: Start
            row[5].value, left = None, left - 1
    sttm = tmp / "STTM_starts.xlsx"
    wb.save(sttm)
    return sttm, PAIR_1_FRD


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
    Replica("stated_file_pattern_over_samples", "post189",
            "a labelled file-pattern line among sample file names", "frd_direct",
            _post189_pattern,
            {"feeds[0].file_name_patterns": ["*_SYNRX_*_CMACCUM*"]},
            "tests/test_tracker_incidents_post189.py::"
            "test_a_stated_file_pattern_is_the_one_file_and_the_samples_are_expected_names",
            ("label_value_line",)),
    Replica("labelled_landing_lines", "post189",
            "a landing cell of labelled path lines (heading + path)", "frd_direct",
            _post189_landing,
            {"feeds[0].landing_location": _raw_post189},
            "tests/test_tracker_incidents_post189.py::"
            "test_the_raw_path_line_of_a_multi_line_cell_is_the_landing",
            ("heading_block",)),
    Replica("label_value_details_sheet", "post209",
            "an STTM sheet of label | value rows states format and delimiter", "pair",
            _post209,
            {"feeds[0].file_format": ".txt", "feeds[0].delimiter": "Pipe"},
            "tests/test_detail_sheet_meta_post209.py::"
            "test_a_label_value_sheet_states_the_format_and_delimiter",
            ("label_value_row",)),
    Replica("marker_word_table_cell", "post183",
            "an STTM table cell holding the skip-marker word names no table", "pair",
            _post183,
            {"feeds[0].stage_target.tables": _table_post183},
            "tests/test_sttm_marker_tables.py::"
            "test_an_frd_naming_no_stage_table_resolves_past_the_marker_row",
            ("marker_word",)),
    Replica("one_sheet_several_tables", "post156",
            "one mapping sheet maps several tables -> a feed per table", "chain", _post156,
            {"frd:feeds[*].stage_target.tables": _stage_lists_post156,
             "frd:feeds[*].feed_name": _stages_post156,
             "sttm:feeds[*].stage.table|set": _stages_post156},
            "tests/test_one_sheet_tables_split.py::test_each_table_of_the_sheet_is_its_own_feed",
            ("scope_table",)),
    Replica("record_type_column_segments", "post180",
            "a leading record-type column (HR / DR / TR) makes the sheet segmented",
            "chain", _post180,
            {"sttm:feeds[*].feed_id": ["nb_a_remit", "nb_b_remit"],
             "sttm:feeds[*].fields[*].record_segment|set": ["Detail", "Header", "Trailer"]},
            "tests/test_list_cell_split.py::"
            "test_a_record_type_column_makes_the_sheet_segmented_and_it_still_splits",
            ("segmented", "list_cell")),
    Replica("helper_sheet_headers_by_content", "post225",
            "File Details below a title row; helper headers upper-cased with a colon",
            "workbook", _post225,
            {"file_details[*].frequency": ["Monthly", "Weekly"],
             "file_details[*].file_name": ["acme_YYYYMMDD.csv", "acme_extra_YYYYMMDD.csv"],
             "version": "1.1"},
            "tests/test_helper_sheets_post225.py::"
            "test_the_file_details_header_is_found_below_rows_above_it",
            ("header_by_content",)),
    Replica("side_sheet_rows_at_their_headers", "post228",
            "side sheets (DQ rules, File Details) starting after an empty column A",
            "sttm_ir", _post228,
            {"auxiliary[kind=dq_rules].rows": [["Claim Number", "Not null", "varchar"],
                                               ["Service Date", "Valid date yyyyMMdd", "varchar"],
                                               ["Paid Amount", ">= 0", "decimal"]],
             "auxiliary[kind=file_details].rows[0][1]": "FEED_5_*.txt"},
            "tests/test_robustness_aux_columns.py::test_rows_are_read_at_their_headers_columns",
            ("header_by_content",)),
    Replica("segmented_block_any_start_column", "post229",
            "a segmented sheet whose metadata block starts after an empty column A",
            "sttm_contract", _post229,
            {"feeds[0].load_rules.recycle.applies_to": "Member ID",
             "feeds[0].load_rules.recycle.recycle_window_days": 15,
             "feeds[0].audit_columns[*].column": ["LOB", "FILE_TYPE", "SRC_FILE_NAME",
                                                  "REC_CREATION_TIME", "REC_UPDATED_TIME"],
             "feeds[0].fields[*].record_segment|set": ["Detail", "Header", "Trailer"]},
            "tests/test_robustness_segmented_offset.py::"
            "test_an_empty_leading_column_keeps_the_segmented_reader",
            ("segmented",)),
    Replica("stated_std_strategy_two_layer", "post118",
            "a Target Schema naming the stage schema only, STD Load Strategy stated",
            "frd", _post118,
            {"feeds[*].standard_target.load_strategy": ["Upsert", "Upsert"],
             "feeds[*].standard_target.tables": [["feed_2_claims"], ["feed_2_members"]]},
            "tests/test_frd_multi_object.py::"
            "test_a_stated_std_load_strategy_makes_the_feed_two_layer",
            ("scope_layer",)),
    Replica("landing_label_names_the_field", "post57",
            "a landing cell 'ADLS Location: <path>' (its label a synonym of the field)",
            "stated", _post57("ADLS Location: mftlanding/inbound/x/"),
            {"feeds[0].landing_location": "mftlanding/inbound/x/"},
            "tests/test_stated_landing.py::test_a_label_is_stripped_only_when_it_names_the_field",
            ("label_value_line",)),
    Replica("landing_label_of_another_field_kept", "post57",
            "a landing cell 'Frequency : Daily' (a label of another field) kept as stated",
            "stated", _post57("Frequency : Daily"),
            {"feeds[0].landing_location": "Frequency : Daily"},
            "tests/test_stated_landing.py::test_a_label_is_stripped_only_when_it_names_the_field",
            ("label_value_line",)),
    Replica("requirement_landing_label_lines", "post84",
            "per-requirement 'Raw ADLS Location :' lines, the path on that line or the next",
            "frd_content", _post84,
            {"requirement_landings": [("synland/inbound/syn_dom/sub_a/syn_vendor", 0),
                                      ("synland/inbound/syn_dom/sub_b/syn_vendor", 1)]},
            "tests/test_requirement_landing.py::"
            "test_each_requirement_is_keyed_by_its_name_and_its_own_identifiers",
            ("heading_block", "label_value_line")),
    Replica("frd_only_stage_tables_set_aside", "post160",
            "an FRD naming stage tables no STTM field maps (the STTM's own table matches)",
            "resolved", _post160,
            {"specs[0].frd_tables_set_aside": _extra_post160},
            "tests/test_sttm_authoritative_tables.py::"
            "test_frd_only_stage_tables_are_set_aside_loudly",
            ("scope_table",)),
    Replica("mapping_sheet_per_feed", "post161",
            "a consumption workbook: a CONTENTS sheet + one mapping sheet per target table",
            "hedis", _post161,
            {"dialect": "hedis_h4",
             "feeds[*].manifest_index": [1, 2, 3],
             "feeds[target.table=XREF_ALPHA].load_mode": "full",
             "feeds[target.table=XREF_ALPHA].columns[*].expression":
                 ["ALPHA_CD", "ALPHA_DSC", "'SYN'", None],
             "feeds[target.table=XREF_ALPHA].columns[*].edit_class":
                 ["direct", "direct", "hardcoded", "audit"]},
            "tests/test_hedis_consumption_reader.py::test_direct_hardcoded_and_audit_rows",
            ("scope_table",)),
    Replica("model_points_at_a_refused_cell_line", "post176",
            "a refused multi-line format cell; the (mock) model names each field's line",
            "chain", _post176,
            {"frd:feeds[*].file_format|set": [".txt"],
             "frd:feeds[*].delimiter|set": ["Pipe Delimited"]},
            "tests/test_cell_locate.py::"
            "test_layout_fills_the_refused_cell_through_the_model_and_flags_it",
            ("label_value_line", "model_located"),
            patches=(("codegen.layout.model", "MockLayoutProvider.locate_answers",
                      {"file_format": 1, "delimiter": 2}),)),
    Replica("fixed_width_starts_lost", "post227",
            "a fixed-width STTM with Start cells empty (formulas saved without results)",
            "resolved", _post227,
            {"starts_check[0]": "sttm.missing"},
            "tests/test_robustness_fixed_width_starts.py::"
            "test_fields_with_no_start_stop_clearly_with_the_count",
            ("fixed_width",), overlays=(PAIR_1_OVERLAY,)),
    Replica("fixed_width_starts_intact", "post227",
            "the same fixed-width STTM with every Start cell stated (the check passes)",
            "resolved", lambda tmp: _post227(tmp, lost=0),
            {"starts_check[0]": None},
            "tests/test_robustness_fixed_width_starts.py::"
            "test_the_tracked_fixed_width_pair_passes_the_check",
            ("fixed_width",), overlays=(PAIR_1_OVERLAY,)),
]

# catalogue shapes with no replica yet: version -> why
MISSING: dict[str, str] = {
    "post174": "a vocabulary approval (an answer proposes a label) - no document shape",
}


# ---------------------------------------------------------------- reading

_STEP = re.compile(r"([A-Za-z_]\w*)((?:\[\d+\])*)")


_STAR = re.compile(r"([A-Za-z_]\w*)\[\*\]")
_PICK = re.compile(r"([A-Za-z_]\w*)\[([A-Za-z_][\w.]*)=([^\]]+)\]((?:\[\d+\])*)")


def _attr(obj: Any, dotted: str) -> Any:
    for name in dotted.split("."):
        obj = getattr(obj, name)
    return obj


def contract_value(obj: Any, path: str) -> Any:
    """`feeds[0].stage_target.load_strategy` on a contract (pydantic models / lists);
    `feeds[*].feed_id` maps the rest of the path over the list; a trailing `|set`
    gives the sorted distinct values, flattened one level."""
    if path.endswith("|set"):
        values = contract_value(obj, path[:-len("|set")])
        flat = [v for item in values for v in (item if isinstance(item, list) else [item])]
        return sorted(set(flat))
    parts = re.split(r"\.(?![^\[]*\])", path)       # never a dot inside [...]
    for n, part in enumerate(parts):
        star = _STAR.fullmatch(part)
        if star is not None:
            rest = ".".join(parts[n + 1:])
            items = getattr(obj, star.group(1))
            return [contract_value(i, rest) if rest else i for i in items]
        pick = _PICK.fullmatch(part)
        if pick is not None:
            (obj,) = [i for i in getattr(obj, pick.group(1))
                      if str(_attr(i, pick.group(2))) == pick.group(3)]
            for index in re.findall(r"\[(\d+)\]", pick.group(4)):
                obj = obj[int(index)]
            continue
        m = _STEP.fullmatch(part)
        if m is None:
            raise KeyError(path)
        obj = getattr(obj, m.group(1))
        for index in re.findall(r"\[(\d+)\]", m.group(2)):
            obj = obj[int(index)]
    return obj


_CHAIN_ENV = {"CODEGEN_FORCE_MOCK_LAYOUT": "1", "CODEGEN_FORCE_MOCK_PROVIDER": "1",
              "CODEGEN_NOTIFICATION_EMAILS": "syn.dl.prodsupport@synthetic.example"}


def _run_chain(sttm: Path, frd: Path, tmp: Path, overlays: tuple[str, ...] = ()):
    """The harness chain, as tests/test_one_sheet_tables_split.py::_chain runs it."""
    import contextlib
    import io
    import os

    from codegen import cli
    from codegen.contracts.frd import FrdContract
    from codegen.contracts.sttm import SttmContract

    state = tmp / "state"
    state.mkdir(exist_ok=True)
    env = {**_CHAIN_ENV, "CODEGEN_STORAGE_STATE": f"local:{state.as_posix()}"}
    if overlays:
        env["CODEGEN_CONFIG_OVERLAYS"] = ";".join(str(REPO / o) for o in overlays)
    saved = {k: os.environ.get(k) for k in env}
    frd_out, sttm_out = tmp / "frd.contract.json", tmp / "sttm.contract.json"
    config = str(REPO / "config" / "config.yaml")   # the CLI default is cwd-relative
    out = io.StringIO()
    try:
        os.environ.update(env)
        with contextlib.redirect_stdout(out):
            code = cli.main(["layout", "--config", config, "--workbook", str(sttm),
                             "--frd", str(frd),
                             "--dry-run", "--no-cache", "--frd-contract-out", str(frd_out)])
            if code == 0:
                code = cli.main(["extract-sttm", "--config", config,
                                 "--workbook", str(sttm), "--frd-contract",
                                 str(frd_out), "--out", str(sttm_out),
                                 "--generated-date", "2026-12-04"])
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    assert code == 0, out.getvalue()
    return (FrdContract.model_validate_json(frd_out.read_text(encoding="utf-8")),
            SttmContract.model_validate_json(sttm_out.read_text(encoding="utf-8")))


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
    """Run today's reader on the replica; returns key -> extracted value. Every reader
    reads eagerly, so the replica's patches are restored before a value is asked for."""
    import importlib

    if replica.overlays:
        from codegen.config import load_config

        config = load_config(REPO / "config" / "config.yaml",
                             overlays=[REPO / o for o in replica.overlays])
    saved = []
    try:
        for module, dotted, value in replica.patches:
            owner_path, _, name = dotted.rpartition(".")
            owner = _attr(importlib.import_module(module), owner_path)
            saved.append((owner, name, owner.__dict__.get(name), name in owner.__dict__))
            setattr(owner, name, value)
        return _read(replica, tmp, config)
    finally:
        for owner, name, value, had in reversed(saved):
            if had:
                setattr(owner, name, value)
            else:
                delattr(owner, name)


def _read(replica: Replica, tmp: Path, config) -> Callable[[str], Any]:
    if replica.reader == "resolved":
        from types import SimpleNamespace

        from codegen.resolve import resolver

        sttm, frd = replica.build(tmp)
        if frd.suffix == ".json":
            from codegen.extract.extractor import contract_to_json, extract_contract

            frd_json, sttm_json = frd, tmp / "sttm.contract.json"
            sttm_json.write_text(contract_to_json(extract_contract(
                sttm, frd, config, generated_date="2026-12-04")), encoding="utf-8")
        else:
            _run_chain(sttm, frd, tmp, replica.overlays)
            frd_json, sttm_json = tmp / "frd.contract.json", tmp / "sttm.contract.json"
        specs = resolver.resolve_pair(frd_json, sttm_json, config)
        checks = []
        for i, spec in enumerate(specs):
            try:
                resolver.check_fixed_width_starts(spec, config, i)
                checks.append(None)
            except resolver.FixedWidthStartError as exc:
                checks.append(exc.reason)
        resolved = SimpleNamespace(specs=specs, starts_check=checks)
        return lambda key: contract_value(resolved, key)
    if replica.reader == "chain":
        frd_contract, sttm_contract = _run_chain(*replica.build(tmp), tmp, replica.overlays)
        contracts = {"frd": frd_contract, "sttm": sttm_contract}

        def value_of(key: str) -> Any:
            which, _, path = key.partition(":")
            return contract_value(contracts[which], path)
        return value_of
    if replica.reader == "pair":
        from codegen.layout.resolve import resolve_pair

        sttm, frd = replica.build(tmp)
        pair = resolve_pair(sttm, frd, config, provider=None, use_cache=False,
                            cache_dirs=[], runtime_cache_dir=tmp / "rt",
                            generated_date="2026-12-04")
        return lambda key: contract_value(pair.frd_contract, key)
    if replica.reader == "sttm_contract":
        from codegen.extract import extract_contract

        sttm, frd = replica.build(tmp)
        sttm_contract = extract_contract(sttm, frd, config, generated_date="2026-12-04")
        return lambda key: contract_value(sttm_contract, key)
    if replica.reader == "frd_content":
        from codegen.extract.frd_docx import requirement_landings

        found = requirement_landings(replica.build(tmp), config.extractor.frd)
        landings = [(path, table) for _key, path, table, _row in found]
        return lambda key: {"requirement_landings": landings}[key]
    path = replica.build(tmp)
    if replica.reader == "hedis":
        from codegen.layouts.hedis_consumption import read_workbook as read_hedis

        gold = read_hedis(path, config.hedis_consumption)
        return lambda key: contract_value(gold, key)
    if replica.reader == "workbook":
        from codegen.extract.workbook import parse_workbook

        ir = parse_workbook(path, config.extractor)
        return lambda key: contract_value(ir, key)
    if replica.reader == "sttm_ir":
        from codegen.extract.generic import read_workbook
        from codegen.layout.discover import discover

        ir = read_workbook(discover(path, config.extractor), path.name, config)
        return lambda key: contract_value(ir, key)
    if replica.reader == "stated":
        from codegen.contracts.frd import FrdContract
        from codegen.resolve.stated import strip_labels

        frd = FrdContract.model_validate_json(path.read_text(encoding="utf-8"))
        profile = config.conventions.get(None)
        feeds = [strip_labels(f, i, frd, profile, []) for i, f in enumerate(frd.feeds)]
        stripped = frd.model_copy(update={"feeds": feeds})
        return lambda key: contract_value(stripped, key)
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

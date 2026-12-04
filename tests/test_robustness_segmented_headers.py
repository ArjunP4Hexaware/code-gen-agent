"""post231 (the robustness check, 2026-12-01): a segmented-family STTM whose labels are
written "FIELD_NAME:" / "SOURCE_LAYOUT:" (case, underscore, colon) was no longer read by
the segmented reader (`workbook.norm_text` keeps punctuation) - the general reader took it and
pair_12 moved 414 IIG cells (post230 flagged it). Header / label cells now match by the
shared header key; values (segment names, yes words) are compared as before. Synthetic."""
from __future__ import annotations

import json

import pytest

from codegen.extract import extract_contract
from codegen.extract.segmented import _hkey
from codegen.layout.discover import discover
from segmented_fixture import build_workbook, frd_contract_dict

VALUE_WORDS = {"header", "detail", "details", "trailer", "y", "n", "yes", "no"}


@pytest.fixture()
def frd_path(tmp_path):
    path = tmp_path / "frd.contract.json"
    path.write_text(json.dumps(frd_contract_dict()), encoding="utf-8")
    return path


def _workbook(tmp_path, shout: bool):
    """The golden; with ``shout`` every label / header cell (metadata labels, band row,
    header row) upper-cased, spaces as underscores, a trailing colon - values untouched."""
    wb = build_workbook()
    ws = wb.worksheets[0]
    header_row = next(r for r in range(1, 40) if ws.cell(r, 1).value == "#")
    if shout:
        for row in ws.iter_rows(min_row=1, max_row=header_row):
            for index, cell in enumerate(row):
                value = cell.value
                is_label = row[0].row >= header_row - 1 or index == 0
                if isinstance(value, str) and is_label and value.strip() != "#" \
                        and value.strip().lower() not in VALUE_WORDS:
                    cell.value = value.strip().upper().replace(" ", "_") + ":"
    path = tmp_path / f"segmented_shout_{shout}.xlsx"
    wb.save(path)
    return path


def _facts(contract):
    data = json.loads(contract.model_dump_json())
    return [([(f["source_column"], f["stage_column"], f["standard_column"],
               f.get("record_segment")) for f in feed["fields"]],
             [a["column"] for a in feed["audit_columns"]],
             feed["load_rules"]["recycle"] is not None,
             feed.get("extraction_flags", []))
            for feed in data["feeds"]]


def test_shouted_labels_keep_the_segmented_reader_and_its_reading(config, tmp_path, frd_path):
    shouted = _workbook(tmp_path, shout=True)
    assert discover(shouted, config.extractor).profile.strategy == "segmented_family"
    base = extract_contract(_workbook(tmp_path, shout=False), frd_path, config,
                            generated_date="2026-01-01")
    moved = extract_contract(shouted, frd_path, config, generated_date="2026-01-01")
    assert _facts(moved) == _facts(base)


@pytest.mark.parametrize("cell, key", [
    ("Field Name", "fieldname"), ("FIELD_NAME:", "fieldname"), ("field-name", "fieldname"),
    ("#", "#"), ("  Segment (Ex:Header,Trailer,Detail)", "segmentexheadertrailerdetail"),
    (None, ""),
])
def test_the_header_key(cell, key):
    assert _hkey(cell) == key

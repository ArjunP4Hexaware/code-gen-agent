"""The robustness check (2026-11-30): a segmented-family STTM with an empty column A was no
longer recognised (the metadata block was read from columns A / B only), so the content
reader took it - pair_12 silently lost its recycle rule (36 DQ rows + the RECYCL_* cells)
and its audit columns' order. The metadata block is now read wherever its rows start.
Synthetic CAQH-shaped golden (tests/segmented_fixture.py)."""
from __future__ import annotations

import json

import pytest

from codegen.extract import extract_contract
from codegen.extract.segmented import _label_pair
from codegen.layout.discover import discover
from segmented_fixture import build_workbook, frd_contract_dict


@pytest.fixture()
def frd_path(tmp_path):
    path = tmp_path / "frd.contract.json"
    path.write_text(json.dumps(frd_contract_dict()), encoding="utf-8")
    return path


def _workbook(tmp_path, lead_columns: int):
    wb = build_workbook()
    for ws in wb.worksheets:
        if lead_columns:
            ws.insert_cols(1, lead_columns)
    path = tmp_path / f"segmented_{lead_columns}.xlsx"
    wb.save(path)
    return path


def _facts(contract):
    """What the run uses, without the cell coordinates (they move with the column)."""
    data = json.loads(contract.model_dump_json())
    out = []
    for feed in data["feeds"]:
        for f in feed["fields"]:
            f.pop("cells", None)
            f.pop("provenance", None)
        feed.pop("provenance", None)
        out.append(feed)
    return out


@pytest.mark.parametrize("lead", [1, 2])
def test_an_empty_leading_column_keeps_the_segmented_reader(config, tmp_path, frd_path, lead):
    shifted = _workbook(tmp_path, lead)
    assert discover(shifted, config.extractor).profile.strategy == "segmented_family"
    base = extract_contract(_workbook(tmp_path, 0), frd_path, config, generated_date="2026-01-01")
    moved = extract_contract(shifted, frd_path, config, generated_date="2026-01-01")
    assert [f["load_rules"]["recycle"] is not None for f in _facts(moved)] == \
        [f["load_rules"]["recycle"] is not None for f in _facts(base)]
    assert [[a["column"] for a in f["audit_columns"]] for f in _facts(moved)] == \
        [[a["column"] for a in f["audit_columns"]] for f in _facts(base)]
    assert [[(x["source_column"], x["stage_column"], x["standard_column"]) for x in f["fields"]]
            for f in _facts(moved)] == \
        [[(x["source_column"], x["stage_column"], x["standard_column"]) for x in f["fields"]]
         for f in _facts(base)]


@pytest.mark.parametrize("row, pair", [
    (("Files", "a.txt"), ("Files", "a.txt")),
    ((None, "Files", "a.txt"), ("Files", "a.txt")),
    ((None, None, "Files", "a.txt", None), ("Files", "a.txt")),
    (("Files", None, "a.txt"), None),            # a gap: no label / value pair (as before)
    (("Title only",), None),
    ((), None),
    ((None, "   ", None), None),
])
def test_a_label_value_pair_is_two_adjacent_filled_cells(row, pair):
    assert _label_pair(row) == pair

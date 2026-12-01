"""post230 (the robustness check, 2026-11-30): a segmented-family STTM the segmented
reader cannot resolve (a "Notes" column inside a band) is read by the general reader,
which reads the recycle rule and the audit columns' order differently - pair_12 moved 414
IIG cells with no flag. Every feed now carries a `segmented_family_fallback:` flag, listed
in the IIG review copy's summary. Synthetic CAQH-shaped golden (tests/segmented_fixture.py)."""
from __future__ import annotations

import json

import pytest

from codegen.extract import extract_contract
from codegen.extract.generic import SEGMENTED_FALLBACK_FLAG
from codegen.iig_review import review_flags
from codegen.layout.discover import discover
from segmented_fixture import build_workbook, frd_contract_dict


@pytest.fixture()
def frd_path(tmp_path):
    path = tmp_path / "frd.contract.json"
    path.write_text(json.dumps(frd_contract_dict()), encoding="utf-8")
    return path


def _workbook(tmp_path, notes: bool):
    wb = build_workbook()
    ws = wb.worksheets[0]
    if notes:
        header_row = next(r for r in range(1, 30) if ws.cell(r, 1).value == "#")
        ws.cell(header_row, ws.max_column + 1, "Notes")      # an unexpected band header
    path = tmp_path / f"segmented_notes_{notes}.xlsx"
    wb.save(path)
    return path


def _flags(contract):
    return [f for feed in contract.feeds for f in feed.extraction_flags
            if f.startswith("segmented_family_fallback:")]


def test_the_general_reader_taking_a_segmented_sttm_is_flagged(config, tmp_path, frd_path):
    path = _workbook(tmp_path, notes=True)
    assert discover(path, config.extractor).profile.strategy == "content"
    contract = extract_contract(path, frd_path, config, generated_date="2026-01-01")
    assert _flags(contract) == [SEGMENTED_FALLBACK_FLAG] * len(contract.feeds)


def test_the_segmented_reader_reading_it_adds_no_flag(config, tmp_path, frd_path):
    path = _workbook(tmp_path, notes=False)
    assert discover(path, config.extractor).profile.strategy == "segmented_family"
    assert _flags(extract_contract(path, frd_path, config, generated_date="2026-01-01")) == []


def test_the_flag_reaches_the_review_copy_summary(config):
    assert review_flags(["other:x", SEGMENTED_FALLBACK_FLAG], config) == [SEGMENTED_FALLBACK_FLAG]


def test_the_flag_names_no_document_text():
    # a fixed sentence: no sheet, field or cell text can reach the review copy through it
    assert "{" not in SEGMENTED_FALLBACK_FLAG


def test_a_band_row_without_the_metadata_block_is_not_this_family(config, tmp_path, frd_path):
    """pair_05 / pair_16 (2026-12-01 pair check): a band row and label rows but none of the
    family's metadata keys - the general reader is its reader, no fallback flag."""
    wb = build_workbook()
    ws = wb.worksheets[0]
    header_row = next(r for r in range(1, 30) if ws.cell(r, 1).value == "#")
    for r in range(1, header_row - 1):              # the metadata rows above the band row
        ws.cell(r, 1).value = f"Note {r}"
    ws.cell(header_row, ws.max_column + 1, "Notes")
    path = tmp_path / "no_metadata_block.xlsx"
    wb.save(path)
    found = discover(path, config.extractor)
    assert found.profile.strategy == "content"
    assert not any("not this family" not in d and "signature matched" in d
                   for d in found.diagnostics)
    assert _flags(extract_contract(path, frd_path, config, generated_date="2026-01-01")) == []

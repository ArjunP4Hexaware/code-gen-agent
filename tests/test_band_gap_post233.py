"""post233 - an untitled column between two band titles belongs to a band.

The robustness check (s_notes_column, 2026-12-03): a "Notes" column added after an STTM's
last band, titled in the band row too, left the untitled Recycle Flag column between the
standard title's merged range and the new title in NO band - the recycle rule (and the
DQ rows that read it) moved with no flag. The band-row reader already makes the columns
after the last title a 'rules' band (the trailing group); a header-carrying gap BETWEEN
two titles is now the same. A blank separator column stays in no band.
Synthetic shape (built in code), no client text.
"""
from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from acfc_shapes.common import xlsx_bytes
from codegen.config import load_config
from codegen.layout.discover import discover

SRC = ["Field Name", "Description", "Comments", "Sample Value", "Data Type", "Null Check",
       "PII", "Mandatory"]
TGT = ["Schema", "Table Name", "Column Name", "Data Type"]


def _workbook(notes_title: bool, notes_header: bool):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Detail"
    ws["A1"], ws["I1"], ws["N1"] = "Source", "Stage", "Standard"
    for span in ("A1:H1", "I1:L1", "N1:Q1"):
        ws.merge_cells(span)
    for start, headers in ((1, SRC), (9, TGT), (14, TGT)):
        for i, h in enumerate(headers, start):
            ws.cell(2, i, h)
    ws.cell(2, 18, "Recycle Flag")          # column 13 stays a blank separator
    if notes_title:
        ws.cell(1, 19, "Notes")
    if notes_header:
        ws.cell(2, 19, "Notes")
    for r in range(3, 8):
        row = [f"F{r}", "d", "", "x", "string", "Y", "N", "Y",
               "stg_s", "stg_t", f"c{r}", "string", None,
               "std_s", "std_t", f"c{r}", "string", "Y ( not null )" if r == 3 else "N"]
        for c, v in enumerate(row, 1):
            ws.cell(r, c, v)
    return wb


@pytest.fixture(scope="module")
def extractor():
    return load_config(Path(__file__).resolve().parents[1] / "config" / "config.yaml").extractor


def _bands(tmp_path, extractor, name, **kw):
    path = tmp_path / f"{name}.xlsx"
    path.write_bytes(xlsx_bytes(_workbook(**kw)))
    sp = discover(path, extractor).profile.sheets[0]
    return [(b.layer, b.col_start, b.col_end, dict(b.roles)) for b in sp.bands]


def _recycle_column(bands):
    return [b[3]["recycle_flag"] for b in bands if "recycle_flag" in b[3]]


@pytest.mark.parametrize("title,header", [(False, False), (False, True), (True, True),
                                          (True, False)])
def test_recycle_flag_stays_placed(tmp_path, extractor, title, header):
    bands = _bands(tmp_path, extractor, f"n{int(title)}{int(header)}",
                   notes_title=title, notes_header=header)
    assert _recycle_column(bands) == [18]


def test_titled_notes_gap_is_its_own_rules_band(tmp_path, extractor):
    bands = _bands(tmp_path, extractor, "gap", notes_title=True, notes_header=True)
    assert ("rules", 18, 18, {"recycle_flag": 18}) in bands
    assert any(b[0] == "rules" and b[1] == 19 for b in bands)


def test_blank_separator_column_stays_in_no_band(tmp_path, extractor):
    bands = _bands(tmp_path, extractor, "sep", notes_title=True, notes_header=True)
    assert not any(b[1] <= 13 <= b[2] for b in bands if b[0] != "source")
    stage = next(b for b in bands if b[0] == "stage")
    assert (stage[1], stage[2]) == (9, 12)

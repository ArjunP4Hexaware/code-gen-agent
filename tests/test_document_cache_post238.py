"""post238 (2026-12-07): ``extent.load_document`` opens a workbook once per (path,
content, stop_after) per process - a run's layout step asked for the same STTM up to 9
times, ~27 s each on a sheet formatted a million rows down - and hands every caller its
own copy, trimmed exactly as a fresh load is."""

from __future__ import annotations

import openpyxl
import pytest

from codegen.layout import extent


def _book(path, value="v", tail_row=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Mapping"
    ws.append(["Source Field", "Target Field"])
    ws.append(["a", value])
    ws["A1"].font = openpyxl.styles.Font(bold=True)
    ws["B1"].fill = openpyxl.styles.PatternFill("solid", fgColor="FF0000")
    if tail_row:
        ws.cell(tail_row, 1).number_format = "0.00"          # styled, empty, far down
    wb.save(path)


@pytest.fixture()
def loads(monkeypatch):
    calls = []
    real = openpyxl.load_workbook

    def counting(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(openpyxl, "load_workbook", counting)
    getattr(extent, "_document_cache", {}).clear()
    yield calls
    getattr(extent, "_document_cache", {}).clear()


def _cells(wb):
    return [(ws.title, ws.max_row, [tuple(c.value for c in r) for r in ws.iter_rows()])
            for ws in wb.worksheets]


def test_the_same_file_is_opened_once(tmp_path, loads):
    path = tmp_path / "s.xlsx"
    _book(path, tail_row=5000)
    first = extent.load_document(path, 200)
    second = extent.load_document(path, 200)
    assert len(loads) == 1
    assert _cells(first) == _cells(second)
    assert first.trim_report.sheets == second.trim_report.sheets
    assert first.trim_report.sheets["Mapping"][1] == 2        # trimmed as a fresh load


def test_a_copy_keeps_the_styles(tmp_path, loads):
    # 2026-12-07: a deepcopy'd workbook lost its style lists - cell.font raised IndexError
    path = tmp_path / "s.xlsx"
    _book(path)
    extent.load_document(path, 200)
    copy = extent.load_document(path, 200)
    assert copy.active["A1"].font.b is True
    assert copy.active["B1"].fill.fgColor.rgb.endswith("FF0000")
    assert len(copy._fonts) == len(openpyxl.load_workbook(path)._fonts)


def test_a_caller_cannot_change_what_the_next_caller_reads(tmp_path, loads):
    path = tmp_path / "s.xlsx"
    _book(path)
    first = extent.load_document(path, 200)
    first.active["B2"] = "changed"
    first.active.delete_rows(1)
    assert extent.load_document(path, 200).active["B2"].value == "v"


def test_a_changed_file_or_trim_setting_is_loaded_again(tmp_path, loads):
    path = tmp_path / "s.xlsx"
    _book(path, value="one")
    assert extent.load_document(path, 200).active["B2"].value == "one"
    _book(path, value="two")
    assert extent.load_document(path, 200).active["B2"].value == "two"
    extent.load_document(path, 0)
    assert len(loads) == 3


def test_the_cache_stays_small(tmp_path, loads):
    for n in range(extent._CACHE_SIZE + 3):
        path = tmp_path / f"s{n}.xlsx"
        _book(path, value=str(n))
        extent.load_document(path, 200)
    assert len(extent._document_cache) == extent._CACHE_SIZE

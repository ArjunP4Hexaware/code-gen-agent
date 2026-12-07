"""post239 (2026-12-07): ``extent.without_dead_rows`` cuts a sheet's dead tail from its XML
before openpyxl reads it. ``load_document`` must give EXACTLY what a plain load + the trim
gives - cells, styles, max_row, merges, row dimensions and the trim report - on every
shape the trim knows."""

from __future__ import annotations

import re
import zipfile
from io import BytesIO

import openpyxl
import pytest
from openpyxl.styles import Font, PatternFill

from codegen.layout import extent

STOP = 20


@pytest.fixture(autouse=True)
def _fresh_cache():
    extent._document_cache.clear()
    yield
    extent._document_cache.clear()


def _snapshot(wb):
    out = []
    for ws in wb.worksheets:
        cells = sorted((k, c.value, c.font.b, c.fill.fgColor.rgb, c.number_format)
                       for k, c in ws._cells.items())
        rows = sorted((r, d.height) for r, d in ws.row_dimensions.items())
        out.append((ws.title, ws.max_row, ws.max_column, cells, rows,
                    sorted(str(m) for m in ws.merged_cells.ranges)))
    return out, sorted(wb.trim_report.sheets.items())


def _plain(path, stop=STOP):
    wb = openpyxl.load_workbook(path, data_only=True)
    wb.trim_report = extent.trim_workbook(wb, stop)
    return wb


def _save(wb, path):
    wb.save(path)
    return path


def _base(tmp_path, name="s.xlsx"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Mapping"
    ws.append(["Source Field", "Target Field"])
    for n in range(10):
        ws.append([f"a{n}", f"b{n}"])
    ws["A1"].font = Font(bold=True)
    ws["B2"].fill = PatternFill("solid", fgColor="FF0000")
    return wb, ws, tmp_path / name


def _was_cut(path, stop=STOP):
    data = path.read_bytes()
    return extent.without_dead_rows(data, stop) != data


def _same(path, stop=STOP):
    assert _snapshot(extent.load_document(path, stop)) == _snapshot(_plain(path, stop))


def test_a_styled_cell_a_long_way_down_is_cut_and_reads_the_same(tmp_path):
    wb, ws, path = _base(tmp_path)
    ws.cell(5000, 3).number_format = "0.00"
    for row in range(40, 900):
        ws.row_dimensions[row].height = 12
    _save(wb, path)
    assert _was_cut(path)
    _same(path)
    report = extent.load_document(path, STOP).trim_report.sheets["Mapping"]
    assert report[0] == 5000 and report[1] < 5000          # declared kept, then trimmed


def test_values_below_a_long_gap_are_kept(tmp_path):
    wb, ws, path = _base(tmp_path)
    ws.cell(400, 1, "far value")
    ws.cell(4000, 2).number_format = "0.00"
    _save(wb, path)
    _same(path)
    assert extent.load_document(path, STOP)["Mapping"].cell(400, 1).value == "far value"
    assert extent.load_document(path, STOP).trim_report.sheets["Mapping"][2] == 1


def test_formatting_dragged_down_without_a_gap(tmp_path):
    wb, ws, path = _base(tmp_path)
    for row in range(12, 3000):
        ws.cell(row, 1).number_format = "0.00"
    _save(wb, path)
    assert _was_cut(path)
    _same(path)


def test_a_merge_in_the_dead_tail(tmp_path):
    wb, ws, path = _base(tmp_path)
    ws.merge_cells("A700:C702")
    ws.cell(3000, 1).number_format = "0.00"
    _save(wb, path)
    _same(path)


def test_a_short_tail_is_left_alone(tmp_path):
    wb, ws, path = _base(tmp_path)
    ws.cell(11 + 2 * STOP, 1).number_format = "0.00"
    _save(wb, path)
    assert not _was_cut(path)
    _same(path)


def test_no_trim_setting_means_no_cut(tmp_path):
    wb, ws, path = _base(tmp_path)
    ws.cell(5000, 1).number_format = "0.00"
    _save(wb, path)
    assert not _was_cut(path, stop=0)
    _same(path, stop=0)


def test_a_row_without_a_number_leaves_the_sheet_whole(tmp_path):
    wb, ws, path = _base(tmp_path)
    ws.cell(5000, 1).number_format = "0.00"
    _save(wb, path)
    source = zipfile.ZipFile(path)
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as target:
        for info in source.infolist():
            data = source.read(info)
            if info.filename == "xl/worksheets/sheet1.xml":
                data = re.sub(rb'<row r="3"', b"<row", data, count=1)
            target.writestr(info, data)
    path.write_bytes(out.getvalue())
    assert not _was_cut(path)
    _same(path)


def test_not_a_zip_is_passed_through():
    assert extent.without_dead_rows(b"not a workbook", STOP) == b"not a workbook"


def test_openpyxl_never_builds_the_dead_rows(tmp_path, monkeypatch):
    wb, ws, path = _base(tmp_path)
    for row in range(12, 3000):
        ws.cell(row, 1).number_format = "0.00"
    _save(wb, path)
    built = []
    real = openpyxl.load_workbook

    def counting(*args, **kwargs):
        book = real(*args, **kwargs)
        built.append(len(book.active._cells))
        return book

    monkeypatch.setattr(openpyxl, "load_workbook", counting)
    extent.load_document(path, STOP)
    assert built and built[0] < 22 + 3 * STOP                 # not the 2,988 styled rows

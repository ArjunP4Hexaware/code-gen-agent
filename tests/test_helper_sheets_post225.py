"""post225: the MAPPING- workbook's FILE_DETAILS and VERSION_HISTORY sheets read by content
(synthetic workbook, made-up names only).

The 2026-11-30 robustness check (pairs 1-17, mock, meaning-preserving edits): two real
pairs FAILED when their STTM's labels were upper-cased with a colon ("VERSION:") or a title
row sat above the File Details header - `_parse_version_history` compared "version" /
"date" exactly and `_parse_file_details` read its header from row 1 only. The general
reader already reads the MAPPING- sheets themselves by content; these two helper sheets
did not. Now: the File Details header is the first row (within discovery.scan_rows) that
names every required header, and both sheets match headers by `header_key`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook

from codegen.extract.workbook import WorkbookParseError, parse_workbook

DETAILS = ["Vendor", "FileName", "File Description", "Location", "Frequency"]
HISTORY = ["Date", "Version", "Author(s)", "Description of Version/Change"]


def _workbook(path: Path, *, details_above=(), details_header=DETAILS,
              history_header=HISTORY) -> Path:
    wb = Workbook()
    details = wb.active
    details.title = "FILE_DETAILS"
    for row in details_above:
        details.append(list(row))
    details.append(list(details_header))
    details.append(["Acme", "acme_YYYYMMDD.csv", None, None, "Monthly"])
    details.append(["Acme", "acme_extra_YYYYMMDD.csv", None, None, "Weekly"])

    history = wb.create_sheet("VERSION_HISTORY")
    history.append(list(history_header))
    history.append(["2026-01-01", "1.0", "T. Author", "Initial"])
    history.append(["2026-02-01", "1.1", "T. Author", "Second"])

    ws = wb.create_sheet("MAPPING-ACME")
    ws.append(["Source File Layout"] + [None] * 6 + ["Stage Layer"] + [None] * 3
              + ["Standard Layer"] + [None] * 3)
    ws.append(["Database column Name", "NULL CHECK", "Description", "Sample Value", "DataType",
               "PHI Field", "Mandatory Field"]
              + ["Schema", "TableName", "ColumnName", "DataType"] * 2)
    for column in ("col_a", "col_b"):
        ws.append([column, "Not NULL", "desc", "1", "String", "No", "Yes",
                   "stg_acme", "acme_table", column, "String",
                   "acme", "acme_table", column, "String"])
    wb.save(path)
    return path


def _read(tmp_path, config, **kw):
    return parse_workbook(_workbook(tmp_path / "sttm.xlsx", **kw), config.extractor)


def _details(ir):
    return [(r.vendor, r.file_name, r.frequency) for r in ir.file_details]


EXPECTED = [("Acme", "acme_YYYYMMDD.csv", "Monthly"), ("Acme", "acme_extra_YYYYMMDD.csv", "Weekly")]


def test_the_usual_layout_reads_as_before(tmp_path, config):
    ir = _read(tmp_path, config)
    assert _details(ir) == EXPECTED
    assert ir.version == "1.1"


@pytest.mark.parametrize("above", [
    [["File Details"]],                                   # a title row
    [[None], [None], [None]],                             # three empty rows
    [["File Details"], [None], ["Prepared for ingestion"]],
], ids=["title_row", "empty_rows", "title_and_note"])
def test_the_file_details_header_is_found_below_rows_above_it(tmp_path, config, above):
    assert _details(_read(tmp_path, config, details_above=above)) == EXPECTED


def test_file_details_headers_match_whatever_their_case_and_punctuation(tmp_path, config):
    header = ["VENDOR:", "FILE_NAME", "File Description", "Location", " Frequency "]
    assert _details(_read(tmp_path, config, details_header=header)) == EXPECTED


@pytest.mark.parametrize("header", [
    ["DATE:", "VERSION:", "Author(s)", "Change"],
    ["Date", "Version #", "Author(s)", "Change"],
    ["date", "version", "Author(s)", "Change"],
])
def test_the_version_header_matches_whatever_its_case_and_punctuation(tmp_path, config, header):
    assert _read(tmp_path, config, history_header=header).version == "1.1"


def test_a_file_details_sheet_with_no_header_row_still_stops_loudly(tmp_path, config):
    header = ["Supplier", "Document", "File Description", "Location", "Cadence"]
    with pytest.raises(WorkbookParseError, match="expected exactly one 'vendor' header"):
        _read(tmp_path, config, details_header=header)


def test_a_header_below_the_scan_depth_is_not_searched_for(tmp_path, config):
    depth = config.extractor.discovery.scan_rows
    with pytest.raises(WorkbookParseError, match="expected exactly one 'vendor' header"):
        _read(tmp_path, config, details_above=[["filler"]] * depth)


def test_two_file_name_headers_stay_an_error(tmp_path, config):
    """header_key makes "File Name" and "FileName" one key - two such columns are never a
    pick (the guard stays)."""
    header = ["Vendor", "FileName", "File Name", "Location", "Frequency"]
    with pytest.raises(WorkbookParseError, match="expected exactly one 'file_name' header"):
        _read(tmp_path, config, details_header=header)


def test_a_version_sheet_without_both_headers_still_stops_loudly(tmp_path, config):
    with pytest.raises(WorkbookParseError, match="'Version' and 'Date'"):
        _read(tmp_path, config, history_header=["When", "Version", "Author(s)", "Change"])

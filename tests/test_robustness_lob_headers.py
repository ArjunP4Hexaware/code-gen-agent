"""The robustness check (2026-11-30): an FRD LOB table whose headers are written
"LOB:" / "PLAN_ID" / "Region #" (case, colon, underscore) was dropped silently -
`resolve/files.py :: _norm_header` ignored only whitespace and case. LOB headers are
now looked up by the shared header key (post198 `layout.discover.header_key`).
All values synthetic."""
from __future__ import annotations

import pytest

from codegen.resolve.files import lob_column, lob_table_from_lines, lob_table_from_rows

LOB = ["LOB", "Line of Business", "LOB Code"]
PLAN = ["Plan", "Plan ID", "Plan Code", "Plan Number", "Plan #"]
REGION = ["Region", "REG#", "Region #", "Region Code"]


@pytest.mark.parametrize("lob, plan", [
    ("LOB:", "PLAN ID:"),
    ("LINE_OF_BUSINESS", "PLAN_ID"),
    ("Lob Code -", "plan-number"),
])
def test_a_table_with_punctuated_headers_is_still_a_lob_table(lob, plan):
    rows = [[plan, lob], ["1301", "0100"], ["1302", "0500"]]
    table = lob_table_from_rows(rows, LOB)
    assert table == [{plan: "1301", lob: "0100"}, {plan: "1302", lob: "0500"}]
    assert lob_column(table, LOB) == lob


def test_flattened_lines_with_punctuated_headers():
    lines = ["Region:", "LOB:", "REG#1", "0100", "REG#2", "0900"]
    assert lob_table_from_lines(lines, LOB, [*PLAN, *REGION]) == [
        {"Region:": "REG#1", "LOB:": "0100"}, {"Region:": "REG#2", "LOB:": "0900"}]


def test_a_data_line_is_never_read_as_a_header():
    # "REG#1" keys to "reg1", no header; the table still divides into whole rows
    assert lob_table_from_lines(["Region", "LOB", "REG#1"], LOB, REGION) == []
    assert lob_table_from_lines(["0100", "0500"], LOB, [*PLAN, *REGION]) == []


def test_two_lob_columns_are_still_no_table():
    rows = [["LOB:", "Line of Business"], ["0100", "0100"]]
    assert lob_table_from_rows(rows, LOB) == []

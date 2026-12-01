"""The robustness check (2026-11-30): an STTM whose DQ rules / File Details / Table
Details sheet has an empty column A (or a gap between headers) was read one column off -
`extract/generic.py :: _read_auxiliary` sliced each row from column A. pair_11 lost its 3
NullCheckRule rows silently. Rows are now read at their headers' columns. Synthetic."""
from __future__ import annotations

import pytest
from openpyxl import Workbook

from codegen.extract.generic import _read_auxiliary
from codegen.layout.profile import SheetProfile

HEADERS = ["FieldName", "DQ Rules", "DataType"]
ROWS = [["MBR_ID", "Don't allow nulls", "String"], ["PLAN_CD", "None", "String"]]


def _sheet(lead: int = 0, gap: bool = False):
    ws = Workbook().active
    ws.title = "DQ"
    def place(values):
        out = [None] * lead + list(values)
        if gap:
            out.insert(lead + 1, None)
        return out
    ws.append(place(HEADERS))
    for row in ROWS:
        ws.append(place(row))
    return ws


@pytest.mark.parametrize("lead, gap", [(0, False), (1, False), (2, False), (0, True), (1, True)])
def test_rows_are_read_at_their_headers_columns(lead, gap):
    sp = SheetProfile(name="DQ", kind="dq_rules", header_row=1, headers=HEADERS)
    aux = _read_auxiliary(_sheet(lead, gap), sp)
    assert aux.headers == HEADERS
    assert aux.rows == ROWS


def test_a_profile_cached_from_another_file_keeps_the_old_reading():
    """Headers that are not this sheet's header row (a cached profile): first columns."""
    sp = SheetProfile(name="DQ", kind="dq_rules", header_row=1,
                      headers=["Field", "Rule", "Type"])
    aux = _read_auxiliary(_sheet(0), sp)
    assert aux.rows == ROWS

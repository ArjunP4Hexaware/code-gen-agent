"""post224: ADLS SRC_FORMAT for a file pattern with NO extension (synthetic text only).

The 2026-11-30 measurement (pairs 1-17, mock): 6 ADLS rows had SRC_FORMAT blank + flagged
although the feed's FRD states its format (4 "csv", 1 ".xlsx", 1 fixed width) - the cell
was filled from the file pattern's extension only. Now a pattern with no extension takes
the ONE `src_format_stated_words` word the stated format names, cited; fixed width, none
or two words stay blank (fixed width is tracker #9 / #10's question).
"""

from __future__ import annotations

import pytest

from codegen.metadata_template import template_tab_rows
from test_iig_dq_rules import _v
from test_tracker_incidents_post193 import ADLS, acfc  # noqa: F401 (fixture)


def _no_extension(spec, file_format, flags=()):
    """The pair-4 spec with every file pattern's extension removed."""
    files = [f.model_copy(update={"pattern": f.pattern.rsplit(".", 1)[0]})
             for f in spec.files]
    patterns = [p.rsplit(".", 1)[0] for p in spec.file_name_patterns]
    return spec.model_copy(update={
        "files": files, "file_name_patterns": patterns, "file_format": file_format,
        "provenance_flags": [*spec.provenance_flags, *flags]})


def _formats(acfc, spec):  # noqa: F811
    config, tpl, feed = acfc
    return [row.get("SRC_FORMAT") for row in template_tab_rows(ADLS, feed, config, spec,
                                                              None, tpl)]


def test_the_shipped_template_carries_the_word_list(acfc):  # noqa: F811
    _config, tpl, _feed = acfc
    assert {"csv", "psv", "txt", "xlsx"} <= set(tpl.src_format_stated_words)


def test_an_extension_still_decides(acfc, pair4_spec):  # noqa: F811
    """Unchanged: a pattern WITH an extension is written as its extension, whatever the
    stated format says."""
    assert all(f.pattern.rsplit(".", 1)[-1] for f in pair4_spec.files)
    spec = pair4_spec.model_copy(update={"file_format": "XLSX"})
    for cell in _formats(acfc, spec):
        assert cell["value"] == pair4_spec.files[0].pattern.rsplit(".", 1)[1]
        assert cell["badge_entry"]["tooltip"] == "file pattern extension"


@pytest.mark.parametrize("stated, expected", [
    ("CSV", "csv"), ("csv", "csv"), (".xlsx", "xlsx"), ("XLSX files", "xlsx"),
    ("Pipe delimited (|) text file (.txt)", "txt"), ("PSV", "psv"),
])
def test_a_pattern_without_an_extension_takes_the_stated_format(acfc, pair4_spec, stated,  # noqa: F811
                                                                expected):
    cells = _formats(acfc, _no_extension(pair4_spec, stated))
    assert cells and all(c is not None for c in cells)
    for cell in cells:
        assert cell["value"] == expected
        entry = cell["badge_entry"]
        assert entry["badge"] == "from_frd"
        assert repr(stated) in entry["tooltip"] and "no extension" in entry["tooltip"]


@pytest.mark.parametrize("stated", [
    "Fixed width file", ".txt fixed width file", "fixed-width",   # tracker #9 / #10
    "Delimited", "text files", "",                                 # names no file type
    "csv or xlsx",                                                 # names two: never a pick
    "csvfile",                                                     # not a whole word
])
def test_otherwise_the_cell_stays_blank_and_flagged(acfc, pair4_spec, stated):  # noqa: F811
    for cell in _formats(acfc, _no_extension(pair4_spec, stated)):
        assert cell is None or cell["value"] in ("", None)


def test_a_format_filled_from_the_sttm_cites_the_sttm(acfc, pair4_spec):  # noqa: F811
    flag = "frd_unstated:file_format source_used:STTM Sheet1 meta row 'format': 'csv'"
    for cell in _formats(acfc, _no_extension(pair4_spec, "csv", [flag])):
        assert cell["value"] == "csv"
        assert cell["badge_entry"]["badge"] == "from_sttm"
        assert cell["badge_entry"]["tooltip"].split(";")[1].strip().startswith("STTM")


def test_an_empty_word_list_turns_it_off(acfc, pair4_spec):  # noqa: F811
    config, tpl, feed = acfc
    off = tpl.model_copy(update={"src_format_stated_words": []})
    spec = _no_extension(pair4_spec, "CSV")
    for row in template_tab_rows(ADLS, feed, config, spec, None, off):
        assert row.get("SRC_FORMAT") is None or _v(row, "SRC_FORMAT") in ("", None)

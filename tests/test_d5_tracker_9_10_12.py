"""D5 (Soham, 2026-12-04) - two tracker items as cited template knobs, ON in the ACFC
overlay, off in the shipped config.yaml (so the pair-1 golden keeps its cells):

- #12: STGDELTA TGT_DATA_TYPE in base types (`tgt_data_type_style: base`) - 'Decimal',
  not 'Decimal(12,2)'; SRC_DATA_TYPE was already base (post193). The DDL is untouched.
- #9 / #10: a FIXED-WIDTH file's ADLS row reads SRC_FORMAT 'CSV' and SRC_FILE_DELIMITER
  '|' (`fixed_width_src_format` / `fixed_width_delimiter` + `fixed_width_citation`). A
  delimited file, and a delimiter a document states, are never touched.

Synthetic pair 4 only.
"""

from __future__ import annotations

import pytest
import yaml

from codegen.config import MetadataTemplateConfig, load_config
from codegen.metadata_template import template_tab_rows
from test_iig_dq_rules import _v
from test_iig_v2_derivations import ACFC_OVERLAY, REPO
from test_tracker_incidents_post193 import ADLS, KEYS, STG_STD

D5_KEYS = ("tgt_data_type_style", "fixed_width_src_format", "fixed_width_delimiter",
           "fixed_width_citation")


@pytest.fixture(scope="module")
def acfc(tmp_path_factory):
    """(config, template, FRD feed) - pair 4 with the ACFC overlay's knobs, D5's included."""
    import json

    from acfc_shapes import FIXTURE_ROOT, pair4_nb
    from codegen.contracts.frd import FrdContract
    from multi_table_golden import PAIR4_OVERLAY

    shipped = yaml.safe_load(ACFC_OVERLAY.read_text(encoding="utf-8"))
    wanted = (*KEYS, *D5_KEYS)
    knobs = {k: v for k, v in shipped["metadata"]["templates"]["iig_v2"].items()
             if k in wanted}
    assert set(D5_KEYS) <= set(knobs), set(D5_KEYS) - set(knobs)
    overlay = tmp_path_factory.mktemp("d5") / "knobs.yaml"
    overlay.write_text(yaml.safe_dump({"metadata": {"templates": {"iig_v2": knobs}}}),
                       encoding="utf-8")
    config = load_config(REPO / "config" / "config.yaml", overlays=[PAIR4_OVERLAY, overlay])
    frd = FrdContract.model_validate(json.loads(
        (FIXTURE_ROOT / pair4_nb.FRD_PATH).read_text(encoding="utf-8")))
    return config, config.metadata.templates["iig_v2"], frd.feeds[0]


def _rows(acfc, tab, spec, tpl=None):
    config, shipped_tpl, feed = acfc
    return template_tab_rows(tab, feed, config, spec, None, tpl or shipped_tpl)


def _decimal(spec):
    return spec.model_copy(update={"segments": [
        s.model_copy(update={"fields": [
            f.model_copy(update={"stage_datatype": "Decimal(12,2)",
                                 "standard_datatype": "Decimal(12,2)"})
            for f in s.fields]})
        for s in spec.segments]})


def _fixed_width(spec, file_format="Fixed width file"):
    return spec.model_copy(update={"delimiter": "", "file_format": file_format})


# -- #12 ------------------------------------------------------------------------- #

def test_stgdelta_tgt_data_type_drops_the_precision(acfc, pair4_spec):
    rows = _rows(acfc, STG_STD, _decimal(pair4_spec))
    assert rows
    for row in rows:
        tgt = _v(row, "TGT_DATA_TYPE").split(",")
        assert len(tgt) == len(_v(row, "TGT_COLUMN_NAMES").split(","))
        assert "Decimal" in tgt and not any("(" in t for t in tgt)
        assert row["TGT_DATA_TYPE"]["badge_entry"]["badge"] == "from_sttm"


def test_the_shipped_default_keeps_the_precision(acfc, pair4_spec):
    """config.yaml (the pair-1 golden's form): full types, unchanged."""
    _config, tpl, _feed = acfc
    full = tpl.model_copy(update={"tgt_data_type_style": "full"})
    for row in _rows(acfc, STG_STD, _decimal(pair4_spec), full):
        assert "Decimal(12,2)" in _v(row, "TGT_DATA_TYPE")      # (a split would cut it)
    assert MetadataTemplateConfig.model_fields["tgt_data_type_style"].default == "full"


def test_adls_tgt_data_type_is_not_touched(acfc, pair4_spec):
    """#12 is the STGDELTA row only; the ADLS (stage) row keeps the STTM's stage types."""
    for row in _rows(acfc, ADLS, _decimal(pair4_spec)):
        assert "Decimal(12,2)" in _v(row, "TGT_DATA_TYPE")


# -- #9 / #10 -------------------------------------------------------------------- #

@pytest.mark.parametrize("file_format", ["Fixed width file", ".txt fixed-width", "fixedwidth"])
def test_a_fixed_width_file_reads_csv_with_a_pipe(acfc, pair4_spec, file_format):
    rows = _rows(acfc, ADLS, _fixed_width(pair4_spec, file_format))
    assert rows
    for row in rows:
        assert _v(row, "SRC_FORMAT") == "CSV"
        assert _v(row, "SRC_FILE_DELIMITER") == "|"
        for header in ("SRC_FORMAT", "SRC_FILE_DELIMITER"):
            entry = row[header]["badge_entry"]
            assert entry["badge"] == "synthetic"
            assert "fixed-width file: framework convention" in entry["tooltip"]
            assert "#9 / #10" in entry["tooltip"]


def test_a_differing_extension_is_noted(acfc, pair4_spec):
    """The extension a pattern states is kept in the review note when it differs."""
    spec = _fixed_width(pair4_spec)
    for row in _rows(acfc, ADLS, spec):
        extension = _v(row, "SRC_FILE_NAME").rsplit(".", 1)[-1]
        note = row["SRC_FORMAT"]["badge_entry"].get("note", "")
        if extension.lower() != "csv":
            assert note.startswith(f"iig_fixed_width_format:{ADLS}.SRC_FORMAT")
            assert repr(extension) in note


def test_no_delimiter_and_no_fixed_width_word_counts_as_fixed_width(acfc, pair4_spec):
    """Unchanged definition (`_is_fixed_width_file`): no delimiter stated = fixed width."""
    for row in _rows(acfc, ADLS, pair4_spec.model_copy(update={"delimiter": ""})):
        assert _v(row, "SRC_FORMAT") == "CSV" and _v(row, "SRC_FILE_DELIMITER") == "|"


def test_a_delimited_file_is_not_touched(acfc, pair4_spec):
    assert pair4_spec.delimiter
    for row in _rows(acfc, ADLS, pair4_spec):
        assert _v(row, "SRC_FILE_DELIMITER") == pair4_spec.delimiter
        assert row["SRC_FORMAT"]["badge_entry"]["tooltip"] == "file pattern extension"


def test_a_stated_delimiter_wins_over_the_constant(acfc, pair4_spec):
    """A fixed-width WORD with a stated delimiter: the document's delimiter stays."""
    spec = pair4_spec.model_copy(update={"file_format": "fixed width"})
    for row in _rows(acfc, ADLS, spec):
        assert _v(row, "SRC_FILE_DELIMITER") == pair4_spec.delimiter


def test_a_leave_blank_delimiter_is_not_filled(acfc, pair4_spec):
    """post170: a delimiter the engineer left blank is not fixed width - nothing filled."""
    spec = pair4_spec.model_copy(update={"delimiter": "", "left_blank": ["delimiter"]})
    for row in _rows(acfc, ADLS, spec):
        assert _v(row, "SRC_FILE_DELIMITER") in ("", None)


def test_off_by_default(acfc, pair4_spec):
    """config.yaml ships the knobs off: blank as before (post224's fixed-width case)."""
    _config, tpl, _feed = acfc
    off = tpl.model_copy(update={"fixed_width_src_format": None, "fixed_width_delimiter": None})
    for row in _rows(acfc, ADLS, _fixed_width(pair4_spec), off):
        assert _v(row, "SRC_FILE_DELIMITER") in ("", None)
        assert row["SRC_FORMAT"]["badge_entry"].get("tooltip") == "file pattern extension"


def test_a_constant_needs_its_citation():
    with pytest.raises(ValueError, match="fixed_width_citation"):
        MetadataTemplateConfig(tabs={}, fixed_width_src_format="CSV")
    MetadataTemplateConfig(tabs={}, fixed_width_src_format="CSV", fixed_width_citation="a source")

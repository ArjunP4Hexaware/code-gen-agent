"""post235 (a tester's staging run 2026-12-07; synthetic text only):

Her FRD describes TWO files in ONE F1 metadata block, preceded by a document-level Data
Quality requirement table (the block has its own Data Quality table after it). The run
FAILED before any question: "sheet ... matches 0 FRD feeds".

1. ``_discover_f1`` started a feed at every repeated section, so the second Data Quality
   table opened a second "feed" (Data Quality + Vendor only: no file, no table). With
   two FRD feeds the layout stage's one-feed split per STTM mapping sheet never ran.
   Now a run of section tables with no ``extractor.frd.feed_identity_sections`` section
   (descriptive / structural) joins its neighbour - unless no run has one (post208).
2. Her Object Name cell lists the files as numbered items (``1) <file>.csv``); a numbered
   item is a labelled line now (its number is the label; the name may hold a space).
3. Her format cell states ``.csv``: three places looked the format up in
   ``extractor.format_delimiters`` as written, so no delimiter was implied; they go
   through the one reader ``gapfill.format_delimiter`` now."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from acfc_shapes.cold_pairs import _f1
from acfc_shapes.common import docx_bytes
from codegen.config import load_config
from codegen.extract.frd_docx import read_frd
from codegen.layout.resolve import resolve_frd
from codegen.resolve.resolver import _resolve_delimiter

REPO = Path(__file__).resolve().parents[1]
CONFIG = load_config(REPO / "config" / "config.yaml")
IDENTITY = CONFIG.extractor.frd.feed_identity_sections


# ------------------------------------------------------------------ feed groups


def test_the_identity_sections_are_config():
    assert IDENTITY == ["descriptive", "structural"]


def test_a_repeated_data_quality_run_joins_the_feed_before_it():
    from codegen.extract.frd_docx import _f1_feed_groups

    notes: list[str] = []
    tables = [(18, "data_quality"), (19, "descriptive"), (20, "structural"),
              (21, "administrative"), (22, "technical"), (23, "data_quality"), (24, "vendor")]
    assert _f1_feed_groups(tables, IDENTITY, notes) == [0] * 7
    assert len(notes) == 1 and "tables [23, 24]" in notes[0] and "table 18" in notes[0]


def test_a_leading_run_without_identity_joins_the_feed_after_it():
    from codegen.extract.frd_docx import _f1_feed_groups

    notes: list[str] = []
    tables = [(1, "vendor"), (2, "vendor"), (3, "descriptive"), (4, "structural")]
    assert _f1_feed_groups(tables, IDENTITY, notes) == [0, 0, 0, 0]
    assert len(notes) == 1


def test_two_real_feeds_stay_two():
    from codegen.extract.frd_docx import _f1_feed_groups

    tables = [(1, "descriptive"), (2, "structural"), (3, "data_quality"),
              (4, "descriptive"), (5, "structural"), (6, "data_quality")]
    assert _f1_feed_groups(tables, IDENTITY, []) == [0, 0, 0, 1, 1, 1]


def test_no_identity_section_anywhere_keeps_every_run():
    from codegen.extract.frd_docx import _f1_feed_groups

    # post208's shape: no Descriptive / Structural table at all - nothing to join to
    tables = [(1, "data_quality"), (2, "vendor"), (3, "data_quality")]
    assert _f1_feed_groups(tables, IDENTITY, []) == [0, 0, 1]


# ------------------------------------------------------------------ numbered items


def test_numbered_items_are_labelled_lines():
    from codegen.extract.frd_docx import _numbered_items

    assert _numbered_items("1) syn_a.csv\n2) syn b file.csv") == [
        ("1)", "syn_a.csv"), ("2)", "syn b file.csv")]
    assert _numbered_items("1. one\n\n2. two") == [("1.", "one"), ("2.", "two")]


def test_a_cell_that_is_not_all_numbered_items_is_none():
    from codegen.extract.frd_docx import _numbered_items

    assert _numbered_items("1) syn_a.csv") is None                 # one line: no list
    assert _numbered_items("Files:\n1) syn_a.csv\n2) syn_b.csv") is None
    assert _numbered_items("2) syn_a.csv\n1) syn_b.csv") is None   # out of order
    assert _numbered_items("1) syn_a.csv\n3) syn_b.csv") is None   # a gap


# ------------------------------------------------------------------ the tester's shape


def _one_block_two_files() -> bytes:
    return docx_bytes([
        _f1("DQ-0", "Data Quality: SYN-DQ", [("DQ-01", "Name", "Data Quality rules"),
                                             ("DQ-02", "Description", "the DQ rules")]),
        _f1("DM", "Descriptive Metadata", [
            ("DM-1", "Name", "Descriptive Metadata for the syn files"),
            ("DM-2", "Data Source", "Syn Vendor"),
            ("DM-3", "Object Name", "1) syn_alpha.csv\n2) syn beta.csv"),
            ("DM-4", "Frequency", "Daily")]),
        _f1("SM", "Structural Metadata", [
            ("SM-1", "Object/data Format", ".csv"),
            ("SM-2", "Load Strategy STG", "Truncate and Load")]),
        _f1("DQ", "Data Quality: SYN-DQ2", [
            ("DQ-1", "Name", "Data Quality for the syn files"),
            ("DQ-2", "Record Recycle Process", "Not applicable")]),
        _f1("VM", "Vendor Metadata", [("VM-1", "Vendor Name", "Syn Vendor")]),
    ])


def _contract(tmp_path):
    path = tmp_path / "FRD.docx"
    path.write_bytes(_one_block_two_files())
    doc, content = resolve_frd(path, CONFIG, use_cache=False, runtime_cache_dir=tmp_path / "rt")
    contract = read_frd(content, doc.profile, CONFIG, document_name="FRD.docx",
                        generated_date="2026-12-07")
    return doc, contract


def test_one_metadata_block_is_one_feed(tmp_path):
    doc, contract = _contract(tmp_path)
    assert doc.profile.feed_count == 1
    assert len(contract.feeds) == 1
    assert any("not a feed of its own" in n for n in doc.profile.notes)
    # the trailing Data Quality table's rows are this feed's
    assert [s.feed_index for s in doc.profile.sections] == [0, 0, 0, 0, 0]
    assert doc.profile.fields["feeds[0].validation_rules[0]"].table == 3
    assert not any(k.startswith("feeds[1]") for k in doc.profile.fields)


def test_the_numbered_object_name_lines_are_the_feeds_files(tmp_path):
    _doc, contract = _contract(tmp_path)
    assert contract.feeds[0].file_name_patterns == ["syn_alpha.csv", "syn beta.csv"]
    assert any(f.startswith("file_pattern_from_object_name:feeds[0]")
               for f in contract.extraction_flags)


# ------------------------------------------------------------------ the one format reader


def test_a_dotted_format_implies_its_delimiter():
    frd = SimpleNamespace(file_format=".csv", delimiter=None, file_name_patterns=[])
    sttm = SimpleNamespace(source_file=SimpleNamespace(delimiter=None, name_pattern=None))
    errors: list = []
    assert _resolve_delimiter(frd, sttm, errors, CONFIG, []) == ","
    assert errors == []


def test_the_format_lookup_only_drops_a_leading_dot():
    from codegen.resolve.gapfill import implied_format_delimiter

    formats = CONFIG.extractor.format_delimiters
    assert implied_format_delimiter(".csv", formats) == ","
    assert implied_format_delimiter(" CSV ", formats) == ","
    # free text is not read for delimiter words here (a blank answer must stay blank)
    assert implied_format_delimiter("txt (pipe delimited |)", formats) is None
    assert implied_format_delimiter(None, formats) is None

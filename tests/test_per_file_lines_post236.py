"""post236 (open item -13, the post235 tester's FRD; synthetic text only):

One F1 block describes two files and states some values PER FILE, one
``[n)] <file label> - <value>`` line each (the standard load strategy, the Business Key).
Once the layout stage has split the one FRD feed per STTM mapping sheet, each derived
feed gets the line whose label names its file, read through the field's own reader
(``extractor.frd.per_file_line_fields``). One feed (no split) keeps the old reading."""

from __future__ import annotations

from pathlib import Path

from acfc_shapes.cold_pairs import _f1
from acfc_shapes.common import docx_bytes
from codegen.config import load_config
from codegen.extract.frd_docx import read_frd
from codegen.layout.resolve import resolve_frd, resolve_structured_fields

REPO = Path(__file__).resolve().parents[1]
CONFIG = load_config(REPO / "config" / "config.yaml")


def test_the_per_file_fields_are_config():
    assert CONFIG.extractor.frd.per_file_line_fields == [
        "frequency", "stage_target.load_strategy", "standard_target.load_strategy",
        "key_statement"]


# ------------------------------------------------------------------ the line grammar


def test_per_file_lines_read_label_and_value():
    from codegen.extract.frd_docx import per_file_lines

    rows = per_file_lines("syn_alpha – Upsert\nsyn beta - Append")
    assert [(r.key, r.values["value"]) for r in rows] == [("syn_alpha", "Upsert"),
                                                          ("syn beta", "Append")]
    rows = per_file_lines("1) syn_alpha - member_id, k1\n2) syn beta - member_id, k2")
    assert [(r.key, r.values["value"]) for r in rows] == [
        ("syn_alpha", "member_id, k1"), ("syn beta", "member_id, k2")]


def test_a_cell_that_is_not_per_file_lines_is_none():
    from codegen.extract.frd_docx import per_file_lines

    assert per_file_lines("syn_alpha - Upsert") is None                  # one line
    assert per_file_lines("Upsert\nsyn beta - Append") is None           # a plain line
    assert per_file_lines("syn - Upsert\nsyn - Append") is None          # one label twice
    assert per_file_lines("z-use-pr-dlk\nsyn-raw-01") is None            # hyphens, no spaces


# ------------------------------------------------------------------ per derived feed


def _frd_contract(tmp_path, strategy: str):
    path = tmp_path / "FRD.docx"
    path.write_bytes(docx_bytes([
        _f1("DM", "Descriptive Metadata", [
            ("DM-1", "Name", "Descriptive Metadata for the syn files"),
            ("DM-2", "Data Source", "Syn Vendor"),
            ("DM-3", "Object Name", "1) syn_alpha.csv\n2) syn beta.csv")]),
        _f1("SM", "Structural Metadata", [
            ("SM-1", "Object/data Format", ".csv"),
            ("SM-2", "Load Strategy STG", "Truncate and Load"),
            ("SM-3", "Load Strategy STD", strategy)]),
        _f1("TM", "Technical Metadata", [
            ("TM-1", "Business Key", "1) syn_alpha - member_id, k1\n2) syn beta - member_id, k2")]),
    ]))
    doc, content = resolve_frd(path, CONFIG, use_cache=False, runtime_cache_dir=tmp_path / "rt")
    return read_frd(content, doc.profile, CONFIG, document_name="FRD.docx",
                    generated_date="2026-12-07")


def _split(contract):
    """The layout stage's split, as far as these fields care: one derived feed per file."""
    (feed,) = contract.feeds
    feeds = [feed.model_copy(update={"feed_name": name, "file_name_patterns": [pattern]})
             for name, pattern in (("syn_alpha", "syn_alpha.csv"), ("syn_beta", "syn beta.csv"))]
    return contract.model_copy(update={"feeds": feeds})


def test_each_derived_feed_gets_its_own_lines(tmp_path):
    contract = _frd_contract(tmp_path, "syn_alpha – Upsert\nsyn beta - Append")
    assert contract.feeds[0].standard_target.load_strategy is None     # refused, multiline
    resolved, flags = resolve_structured_fields(_split(contract), CONFIG)
    alpha, beta = resolved.feeds
    assert (alpha.standard_target.load_strategy, beta.standard_target.load_strategy) == (
        "Upsert", "Append")
    assert (alpha.key_statement, beta.key_statement) == ("member_id, k1", "member_id, k2")
    assert sum(f.startswith("frd_nested:feeds[") for f in flags) == 2
    assert sum(f.startswith("frd_per_file_lines:feeds[") and "source_used:" in f
               for f in flags) == 2


def test_a_line_the_reader_cannot_read_stays_unstated(tmp_path):
    contract = _frd_contract(tmp_path, "syn_alpha - <TBD>\nsyn beta - Append")
    resolved, flags = resolve_structured_fields(_split(contract), CONFIG)
    alpha, beta = resolved.feeds
    assert alpha.standard_target.load_strategy is None
    assert beta.standard_target.load_strategy == "Append"
    assert any("reads as no standard_target.load_strategy" in f for f in flags)


def test_one_feed_keeps_the_multiline_reading(tmp_path):
    contract = _frd_contract(tmp_path, "syn_alpha – Upsert\nsyn beta - Append")
    resolved, flags = resolve_structured_fields(contract, CONFIG)
    (feed,) = resolved.feeds
    assert feed.standard_target.load_strategy is None
    assert "\n" in (feed.key_statement or "")                          # as stated
    assert any(f.startswith("frd_multiline:feeds[0].standard_target.load_strategy")
               for f in flags)

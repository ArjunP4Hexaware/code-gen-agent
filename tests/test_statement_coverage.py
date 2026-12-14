"""READER_GENERALIZATION Phase 1's exit test on the shape corpus: every value today's
reader extracts from a replica appears among the statements of its documents
(`codegen.statements`) - except the values today's reader DERIVES (a normaliser, a
classification) or takes from a contract JSON, each pinned below with its reason. A new
miss fails; so does a pinned one that is found after all (unpin it). Synthetic only."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

import shape_corpus as sc
import statement_coverage as cov
from codegen.statements import Statement, cell_statements, norm, sheet_statements

# (replica id, expect key) -> why no statement states it
NOT_STATED = {
    ("requirement_load_type_blocks", "feeds[0].stage_target.load_strategy"):
        "the strategy normaliser (post199) reads 'Truncate & load' as 'Truncate and Load'",
    ("record_type_column_segments", "sttm:feeds[*].fields[*].record_segment|set"):
        "segment names derived from the HR / DR / TR record-type codes",
    ("landing_label_names_the_field", "feeds[0].landing_location"):
        "the FRD is a contract JSON (no document)",
    ("landing_label_of_another_field_kept", "feeds[0].landing_location"):
        "the FRD is a contract JSON (no document)",
    ("frd_only_stage_tables_set_aside", "specs[0].frd_tables_set_aside"):
        "the FRD is a contract JSON (no document)",
    ("mapping_sheet_per_feed", "dialect"): "the reader's dialect name",
    ("mapping_sheet_per_feed", "feeds[target.table=XREF_ALPHA].load_mode"):
        "the load mode word derived from the CONTENTS sheet",
    ("mapping_sheet_per_feed", "feeds[target.table=XREF_ALPHA].columns[*].edit_class"):
        "the reader's classification of each row (direct / hardcoded / audit)",
    ("fixed_width_starts_lost", "starts_check[0]"): "a reason code, not document text",
}


@pytest.mark.parametrize("replica", sc.REPLICAS, ids=lambda r: f"{r.version}-{r.id}")
def test_every_stated_value_is_a_statement(replica, tmp_path, config):
    found = cov.replica_coverage(replica, tmp_path)
    missing = {key for key, c in found.items() if c["missing"]}
    pinned = {key for (rid, key) in NOT_STATED if rid == replica.id}
    assert missing == pinned, {"new misses": sorted(missing - pinned),
                               "pinned but found": sorted(pinned - missing)}


def test_every_pinned_miss_names_a_replica_and_a_key():
    by_id = {r.id: r for r in sc.REPLICAS}
    for (rid, key), reason in NOT_STATED.items():
        assert rid in by_id and key in by_id[rid].expect and reason.strip(), (rid, key)


# ---- the grammars, one at a time ----------------------------------------------------


def _paths(statements: list[Statement]) -> dict[tuple[str, ...], list[str]]:
    out: dict[tuple[str, ...], list[str]] = {}
    for s in statements:
        out.setdefault(s.path, []).append(s.value)
    return out


def test_label_value_lines_and_a_label_whose_value_is_on_the_next_line():
    text = "File Format: .txt\nRaw ADLS Location :\nsyn/inbound/x\nabfss://c@a.dfs/x"
    paths = _paths(list(cell_statements(text, ("Details",), "table[0]", (0, 1, 1))))
    assert paths[("Details", "File Format")] == [".txt"]
    assert paths[("Details", "Raw ADLS Location")][0] == "syn/inbound/x"   # the next line
    assert ("Details", "abfss") not in paths                 # a URI scheme is no label
    assert paths[("Details",)] == [text]                     # the whole cell
    assert len([p for p in paths if p[-1].startswith("[")]) == 4   # one per line


def test_a_heading_line_nests_the_label_lines_under_it():
    text = "Load Type:\nSTG: Truncate & load\nSTD: Upsert"
    paths = _paths(list(cell_statements(text, ("Functional Requirement",), "t", (0,))))
    assert paths[("Functional Requirement", "Load Type", "STG")] == ["Truncate & load"]
    assert paths[("Functional Requirement", "Load Type", "STD")] == ["Upsert"]
    assert paths[("Functional Requirement", "STG")] == ["Truncate & load"]


def test_bracketed_tokens_are_their_own_statements():
    paths = _paths(list(cell_statements("Drop <SYN_FILE_*.csv> daily", (), "t", (0,))))
    assert paths[("<>",)] == ["SYN_FILE_*.csv"]


def test_a_sheet_reads_label_value_rows_anywhere_and_columns_under_band_and_header():
    rows = [[None, "Files", "a.txt"],                         # starts in column B
            [],
            ["Source", None, "Stage", None],
            ["Field Name", "Type", "ColumnName", "DataType"],
            ["Member Id", "varchar", "MEMBER_ID", "String"]]
    paths = _paths(list(sheet_statements(rows, 0, "sheet[0]")))
    assert paths[("Files",)] == ["a.txt"]
    assert paths[("Stage", "ColumnName")] == ["MEMBER_ID"]
    assert paths[("Source", "Field Name")] == ["Member Id"]


def test_coverage_counts_exact_labelled_joined_contained_and_missing():
    statements = [Statement("t", ("Rule",), "Rejected when null", "cell", (0,)),
                  Statement("t", (), "Load as is from the vendor file", "cell", (1,))]
    found = cov.tool.coverage(statements, [
        ("a", "rejected  WHEN null"), ("b", "Rule: Rejected when null"),
        ("f", "Rejected when null; Load as is from the vendor file"),
        ("g", "Rejected when null; not stated"),          # one part missing: not joined
        ("c", "the vendor file"), ("d", "vend"), ("e", "absent")])
    assert {k: next(n for n, v in c.items() if v) for k, c in found.items()} == {
        "a": "exact", "b": "labelled", "f": "joined", "g": "missing", "c": "contained",
        "d": "missing", "e": "missing"}


def test_norm_folds_case_and_whitespace_only():
    assert norm("  Pipe\n Delimited ") == "pipe delimited"
    assert norm("a_b") != norm("a b")


def test_the_extractor_is_not_on_the_run_path():
    """Phase 1 changes no output: nothing under src/ imports codegen.statements but the
    Phase 2 shadow (post254), itself off the run path (tests/test_shadow.py pins that
    nothing imports codegen.shadow)."""
    src = Path(cov.REPO / "src" / "codegen")
    users = [p.name for p in src.rglob("*.py") if p.name != "statements.py"
             and "codegen.statements" in p.read_text(encoding="utf-8")]
    assert users == ["shadow.py"]


def test_the_corpus_totals_are_reported(tmp_path):
    totals: Counter = Counter()
    for r in sc.REPLICAS[:3]:
        (tmp_path / r.id).mkdir()
        for c in cov.replica_coverage(r, tmp_path / r.id).values():
            totals.update(c)
    assert sum(totals.values()) > 0

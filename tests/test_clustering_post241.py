"""post241 (a tester's Feedback suggestion, 2026-12-08; Soham's yes 2026-12-09): the data
engineer may choose liquid-clustering columns in place of CLUSTER BY AUTO - a run choice
(App Advanced options / generate --cluster-by, codegen.clustering), checked against each
table's own columns, at most four per rule (Databricks' limit), each among the first 32
columns (Delta's statistics), flagged where applied or refused. No choice = no change.
Synthetic only."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from codegen import clustering
from codegen.config import load_config

REPO = Path(__file__).resolve().parents[1]
AUTO = "CLUSTER BY AUTO"


@pytest.fixture(scope="module")
def shipped():
    return load_config(REPO / "config" / "config.yaml")


@pytest.fixture(scope="module")
def profile(shipped):
    return shipped.conventions.get("acfc_prx")


# -- the choice --------------------------------------------------------------- #

def test_the_shipped_knobs(shipped, profile):
    assert shipped.conventions.cluster_columns is None             # never set in config
    assert shipped.conventions.cluster_columns_max == 4
    assert shipped.conventions.cluster_stats_columns == 32
    assert profile.cluster_by_columns == "CLUSTER BY ({columns})"
    assert profile.cluster_by == {"stage": AUTO, "standard": AUTO}  # the default stays


def test_lines_parse_into_table_and_every_table_rules():
    rules = clustering.parse([" T1 :  A ,B ", "", "C, D", "cat.sch.T2: E"], 4)
    assert [(r.table, r.columns) for r in rules] == [
        ("T1", ("A", "B")), (None, ("C", "D")), ("cat.sch.T2", ("E",))]
    assert rules[0].line == "T1 : A ,B"                            # spaces normalised


@pytest.mark.parametrize("line, why", [
    ("T: A, B, C, D, E", "at most 4"),
    ("T: A, , B", "name the columns"),
    ("T:", "name the columns"),
    ("T: A-B", "is not a column name"),
    ("T: A, a", "named twice"),
    ("bad table: A", "is not a table name"),
    ("a.b.c.d: A", "is not a table name"),
])
def test_a_bad_line_is_refused_with_its_reason(line, why):
    with pytest.raises(ValueError, match=why):
        clustering.parse([line], 4)


def test_a_table_named_twice_is_refused():
    with pytest.raises(ValueError, match="has a rule already"):
        clustering.parse(["T: A", "t: B"], 4)


def test_with_clustering_keeps_the_config_when_nothing_is_chosen(shipped):
    assert clustering.with_clustering(shipped, None) is shipped
    assert clustering.with_clustering(shipped, ["  ", ""]) is shipped
    chosen = clustering.with_clustering(shipped, "A,  B\n\nT: C")
    assert chosen.conventions.cluster_columns == ["A, B", "T: C"]
    with pytest.raises(ValueError):
        clustering.with_clustering(shipped, ["A, B, C, D, E"])


# -- the clause per table ----------------------------------------------------- #

COLUMNS = ["CLAIM_NUMBER", "MEMBER_ID", "SERVICE_DATE", "SRC_FILE_NAME"]


def _clause(rules, profile, qualified="c.s.SYN_T", columns=COLUMNS, stats=32):
    flags: list[str] = []
    return clustering.clause(qualified, columns, AUTO, profile,
                             clustering.parse(rules, 4), flags, stats), flags


def test_no_rule_is_the_default_and_no_flag(profile):
    assert _clause([], profile) == (AUTO, [])


def test_a_table_rule_wins_and_keeps_the_tables_spelling(profile):
    clause, flags = _clause(["member_id, service_date", "syn_t: claim_number"], profile)
    assert clause == "CLUSTER BY (CLAIM_NUMBER)"
    assert len(flags) == 1 and flags[0].startswith("ddl_cluster_by_chosen:c.s.SYN_T — ")
    assert "'syn_t: claim_number'" in flags[0]


def test_an_every_table_rule_needs_all_its_columns(profile):
    assert _clause(["MEMBER_ID, NOT_HERE", "SERVICE_DATE"], profile)[0] == \
        "CLUSTER BY (SERVICE_DATE)"
    assert _clause(["MEMBER_ID, NOT_HERE"], profile) == (AUTO, [])


def test_a_three_part_rule_matches_only_that_table(profile):
    assert _clause(["c.s.SYN_T: MEMBER_ID"], profile)[0] == "CLUSTER BY (MEMBER_ID)"
    assert _clause(["x.s.SYN_T: MEMBER_ID"], profile) == (AUTO, [])


def test_a_column_the_table_lacks_keeps_auto_and_is_flagged(profile):
    clause, flags = _clause(["SYN_T: MEMBER_ID, NOT_HERE"], profile)
    assert clause == AUTO
    assert flags[0].startswith("ddl_cluster_by_refused:c.s.SYN_T — ")
    assert "NOT_HERE the table does not have" in flags[0] and "AUTO kept" in flags[0]


def test_a_column_past_the_statistics_columns_keeps_auto(profile):
    clause, flags = _clause(["SYN_T: SRC_FILE_NAME"], profile, stats=3)
    assert clause == AUTO and "after the table's first 3" in flags[0]


def test_a_profile_with_no_columns_template_refuses(profile):
    bare = profile.model_copy(update={"cluster_by_columns": None})
    clause, flags = _clause(["SYN_T: MEMBER_ID"], bare)
    assert clause == AUTO and "writes no chosen columns" in flags[0]


def test_unmatched_reads_the_flags():
    rules = clustering.parse(["NO_SUCH: A", "B", "SYN_T: C"], 4)
    flags = ["ddl_cluster_by_refused:c.s.SYN_T — the run's clustering choice 'SYN_T: C' "
             "names column(s) C the table does not have; CLUSTER BY AUTO kept"]
    assert [r.line for r in clustering.unmatched(rules, flags)] == ["NO_SUCH: A", "B"]


# -- end to end: generate --cluster-by on the synthetic family-E pair ------------- #

@pytest.fixture(scope="module")
def chosen_run(tmp_path_factory):
    sys.path.insert(0, str(REPO / "tests"))
    from test_naming_codes import _framework_run

    tmp = tmp_path_factory.mktemp("cluster")
    done, report, _log = _framework_run(tmp, None, extra=[
        "--cluster-by", "member_id, service_date",
        "--cluster-by", "feed_5_dtl_reject: CLAIM_NUMBER",
        "--cluster-by", "NO_SUCH: A"])
    return tmp, done, report


def test_generate_writes_the_chosen_columns_and_the_ddl_still_parses(chosen_run):
    tmp, done, report = chosen_run
    assert done.returncode in (0, 3), done.stdout + done.stderr
    (ddl,) = (tmp / "out").rglob("*/framework/*_DDL.txt")
    text = ddl.read_text(encoding="utf-8")
    assert text.count("CLUSTER BY (MEMBER_ID, SERVICE_DATE)\n") == 2    # stage + standard
    assert text.count("CLUSTER BY (CLAIM_NUMBER)\n") == 1               # the reject table
    assert AUTO not in text
    assert "| ddl_parses | pass |" in report
    assert report.count("ddl_cluster_by_chosen:") == 3


def test_a_rule_that_reaches_no_table_is_a_note_and_an_open_input(chosen_run):
    tmp, done, _report = chosen_run
    assert ("NOTE           run.cluster_by[2] — the clustering choice 'NO_SUCH: A' reached "
            "no table: no table of this run is named NO_SUCH") in done.stdout
    import json

    manifest = json.loads((tmp / "out" / "CODEGEN_STAGES.json").read_text(encoding="utf-8"))
    assert {"line": "INPUT_NEEDED", "key": "run.cluster_by[2]", "scope": "run",
            "blocking": False} in manifest["questions"]


def test_without_a_choice_the_ddl_is_unchanged(chosen_run, tmp_path):
    from test_naming_codes import _framework_run

    done, _report, _log = _framework_run(tmp_path, None)
    assert done.returncode in (0, 3)
    (ddl,) = (tmp_path / "out").rglob("*/framework/*_DDL.txt")
    text = ddl.read_text(encoding="utf-8")
    assert text.count(AUTO + "\n") == 3 and "CLUSTER BY (" not in text
    assert "run.cluster_by" not in done.stdout


def test_a_bad_line_stops_generate_before_anything_is_written(tmp_path):
    sys.path.insert(0, str(REPO / "tests"))
    from test_naming_codes import _framework_run

    done, _report, _log = _framework_run(tmp_path, None,
                                         extra=["--cluster-by", "A, B, C, D, E"])
    assert done.returncode == 1
    assert "at most 4" in done.stdout + done.stderr
    assert not list((tmp_path / "out").rglob("*_DDL.txt"))

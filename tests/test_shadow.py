"""READER_GENERALIZATION Phase 2 (post254): the shadow resolver (`codegen.shadow`) - fields
as config vocabulary, one scope-to-feed binding, one conflict policy - for the single-value
FRD fields. Its exit test on the shape corpus: on every FRD-side replica that expects a
format / delimiter / frequency, the shadow agrees with today's reader, except the pinned
differences below (each with its reason). Synthetic only; changes no output."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

import shape_corpus as sc
import statement_coverage as cov
from codegen import shadow
from codegen.statements import Scope, Statement, docx_statements, frd_statements

REPO = Path(__file__).resolve().parents[1]
FIELDS = ("file_format", "delimiter", "frequency")

# (replica id, field) -> why the shadow and today's reader differ there
DIFFERS = {
    ("model_points_at_a_refused_cell_line", "file_format"):
        "today's value is the model's line answer (post176); the labels are no vocabulary's",
    ("model_points_at_a_refused_cell_line", "delimiter"):
        "today's value is the model's line answer (post176); the labels are no vocabulary's",
}


def _field(key: str) -> str | None:
    if "feeds[" not in key:
        return None
    name = key.split(".")[-1].split("|")[0]
    return name if name in FIELDS else None


FRD_REPLICAS = [r for r in sc.REPLICAS
                if r.reader != "pair" and any(_field(k) for k in r.expect)]


def _statements(replica: sc.Replica, tmp: Path) -> tuple[list[Scope], list[Statement]]:
    scopes: list[Scope] = []
    statements: list[Statement] = []
    for doc in cov._documents(replica.build(tmp)):
        if not isinstance(doc, Path):
            got = docx_statements(doc)
        elif doc.suffix.lower() == ".docx":
            got = frd_statements(doc)
        else:
            continue
        scopes += got[0]
        statements += got[1]
    return scopes, statements


def test_the_corpus_has_frd_replicas_for_every_field():
    covered = {_field(k) for r in FRD_REPLICAS for k in r.expect} - {None}
    assert covered == set(FIELDS)


@pytest.mark.parametrize("replica", FRD_REPLICAS, ids=lambda r: f"{r.version}-{r.id}")
def test_the_shadow_agrees_with_todays_reader(replica, tmp_path, config):
    scopes, statements = _statements(replica, tmp_path)
    values = {v.field: v for v in shadow.resolve(scopes, statements, [set()], config)}
    kinds = {}
    for key, raw in replica.expect.items():
        name = _field(key)
        if name is None:
            continue
        expected = sc.expected(raw)
        if isinstance(expected, list):
            assert len(expected) == 1, key       # one feed: a set of one value
            expected = expected[0]
        kinds[name] = shadow.compare(expected, values[name], config)
    differs = {name for name, kind in kinds.items() if kind not in ("equal", "both_none")}
    pinned = {name for (rid, name) in DIFFERS if rid == replica.id}
    assert differs == pinned, kinds


def test_every_pinned_difference_names_a_replica_and_a_reason():
    ids = {r.id for r in FRD_REPLICAS}
    for (rid, name), reason in DIFFERS.items():
        assert rid in ids and name in FIELDS and reason.strip()


# ---- Step B: the vocabulary ---------------------------------------------------------


def test_every_field_is_an_frd_feed_field_with_labels(config):
    from codegen.contracts.frd import FrdFeed

    assert set(config.shadow_reader.fields) == set(FIELDS)
    labels = shadow.field_labels(config)
    for name in config.shadow_reader.fields:
        assert name in FrdFeed.model_fields
        assert labels[name], name


def test_a_label_path_that_is_not_in_config_is_loud(config):
    with pytest.raises(KeyError, match="no config value"):
        shadow.config_path(config, "extractor.frd.labels.no_such_label")


def _st(path, value, scope="table[0]", coord=(0, 0, 1)):
    return Statement(scope, tuple(path), value, "cell", coord)


def test_a_statement_states_a_field_by_its_last_label_and_type(config):
    found = shadow.candidates([
        _st(["Object/data Format"], "CSV"),
        _st(["Object/data Format", "Delimiter"], "Pipe Delimited"),
        _st(["Frequency"], "Monthly"),
        _st(["Frequency", "[0]"], "Monthly"),           # a list line restates its cell
        _st(["Object/data Format"], "File Data Ingestion"),   # names no format
        _st(["Owner"], "CSV"),                               # no field's label
    ], config)
    assert [(c.field, c.value) for c in found] == [
        ("file_format", "CSV"), ("delimiter", "Pipe Delimited"), ("frequency", "Monthly")]


@pytest.mark.parametrize("value", ["N/A", "TBD", "Refer to the mapping document",
                                   "Monthly " + "x" * 121, "", "Either weekly or monthly"])
def test_blank_pointer_sentence_and_ambiguous_values_state_nothing(value, config):
    assert shadow.candidates([_st(["Frequency"], value)], config) == []


def test_a_cadence_is_read_by_the_frequency_reader_lines_and_all(config):
    """post210's ONE reader: the leading token wins, a cell's lines included; the
    cadences compare by token ("Monthly" == "Monthly run")."""
    found = shadow.candidates([_st(["Frequency"], "Monthly\nfiles on the 5th")], config)
    assert [c.value for c in found] == ["Monthly\nfiles on the 5th"]
    new = shadow.ShadowValue(0, "frequency", "value", found[0].value)
    assert shadow.compare("Monthly run", new, config) == "equal"


def test_formats_compare_by_the_format_words_they_name(config):
    new = shadow.ShadowValue(0, "file_format", "value", "CSV")
    assert shadow.compare(".csv", new, config) == "equal"
    assert shadow.compare("txt", new, config) == "differ"


def test_the_length_cap_is_per_line(config):
    cell = "Monthly " + "x" * 100 + "\nfiles " + "y" * 100     # each line < the cap
    assert [c.field for c in shadow.candidates([_st(["Frequency"], cell)], config)] == [
        "frequency"]


def test_a_format_cell_must_name_a_format_and_stay_one_line(config):
    assert shadow.candidates([_st(["Object/data Format"], "csv\npipe")], config) == []
    assert not shadow.reads_as("format", "File Data Ingestion", config)
    assert shadow.reads_as("format", "Pipe delimited text", config)


def test_a_delimiter_must_name_one_character(config):
    found = shadow.candidates([_st(["Delimiter"], "Comma or pipe"),
                               _st(["Delimiter"], "|")], config)
    assert [c.value for c in found] == ["|"]


# ---- Step C: the binding ------------------------------------------------------------


def test_one_feed_binds_every_scope():
    scopes = [Scope("document", "document"), Scope("table[2]", "table")]
    assert shadow.bind(scopes, [{"x"}]) == {"document": 0, "table[2]": 0}


def test_several_feeds_bind_by_evidence_never_by_elimination():
    scopes = [Scope("table[1]", "requirement", ("feed_a",)),
              Scope("table[2]", "requirement", ("feed_a", "feed_b")),
              Scope("table[3]", "table")]
    binding = shadow.bind(scopes, [{"feed_a"}, {"feed_b"}])
    assert binding == {"table[1]": 0, "table[2]": None, "table[3]": None}


def test_feed_identities_read_names_patterns_requirements_and_tables():
    contract = {"feeds": [{"feed_name": "Feed_A", "file_name_patterns": ["A_*.csv"],
                           "requirement_ids": ["SR-1"],
                           "stage_target": {"tables": ["STG_A"]},
                           "standard_target": {"tables": ["STD_A"]}}]}
    assert shadow.feed_identities(contract) == [
        {"feed_a", "a_*.csv", "sr-1", "stg_a", "std_a"}]


# ---- Step D: the conflict policy ----------------------------------------------------


def test_agreeing_spellings_are_one_value_and_disagreeing_ones_a_conflict(config):
    scopes = [Scope("table[0]", "table"), Scope("table[1]", "table")]
    agree = shadow.resolve(scopes, [_st(["Delimiter"], "Pipe"),
                                    _st(["Delimiter"], "|", "table[1]")], [set()], config)
    by = {v.field: v for v in agree}
    assert by["delimiter"].status == "value" and by["delimiter"].value == "Pipe"
    assert len(by["delimiter"].candidates) == 2          # both cited
    clash = shadow.resolve(scopes, [_st(["Frequency"], "Monthly"),
                                    _st(["Frequency"], "Weekly", "table[1]")], [set()], config)
    freq = {v.field: v for v in clash}["frequency"]
    assert freq.status == "conflict" and freq.value is None
    assert freq.values == ["Monthly", "Weekly"]


def test_candidates_no_scope_binds_are_unbound_not_guessed(config):
    scopes = [Scope("table[0]", "table")]
    got = shadow.resolve(scopes, [_st(["Frequency"], "Monthly")], [{"a"}, {"b"}], config)
    assert {(v.feed, v.status) for v in got if v.field == "frequency"} == {
        (0, "unbound"), (1, "unbound")}


@pytest.mark.parametrize("old,status,value,kind", [
    ("Pipe Delimited", "value", "|", "equal"),
    (None, "none", None, "both_none"),
    ("CSV", "none", None, "old_only"),
    (None, "value", "CSV", "shadow_only"),
    ("CSV", "value", "TXT", "differ"),
])
def test_compare_kinds(old, status, value, kind, config):
    field = "delimiter" if kind == "equal" else "file_format"
    new = shadow.ShadowValue(0, field, status, value)
    assert shadow.compare(old, new, config) == kind


# ---- off the run path ---------------------------------------------------------------


def test_the_shadow_is_not_on_the_run_path():
    """Phase 2 changes no output: nothing under src/ imports codegen.shadow."""
    src = REPO / "src" / "codegen"
    imports = re.compile(r"^\s*(from\s+codegen\.shadow\b|import\s+codegen\.shadow\b"
                         r"|from\s+codegen\s+import\s+.*\bshadow\b)", re.MULTILINE)
    users = [p.name for p in src.rglob("*.py") if p.name != "shadow.py"
             and imports.search(p.read_text(encoding="utf-8"))]
    assert users == []


def test_the_diff_tool_loads():
    sys.path.insert(0, str(REPO / "tools" / "check" / "reach"))
    try:
        import shadow_diff
    finally:
        sys.path.pop(0)
    assert callable(shadow_diff.main)

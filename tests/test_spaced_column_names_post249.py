"""post249 (a staging GATE_FAIL, 2026-12-10; Soham: "build the pre-generate check for column
names"): an STTM whose ColumnName cells are stated WITH SPACES ran to the end and failed
the gate (`ddl_identifiers` + `ddl_parses`). Now the STTM read holds that feed back with ONE
choice before anything is generated: `answers.underscore_spaces` writes each run of spaces
as '_' (every renamed cell flagged with its STTM cell), any other answer keeps the
question, and the other way out is a fixed STTM. The gate is unchanged: a name that is no
identifier for another reason still fails it. Synthetic Family E workbooks only."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from codegen.config import load_config
from codegen.extract import extract_contract
from codegen.extract.extractor import NeedsAnswersError
from post73_pairs import frd, mapping_workbook

DATE = "2026-01-01"
KEY = "feeds[0].column_names"
REPO = Path(__file__).resolve().parents[1]
SPACED = {0: {"stage_column": "MEMBER  ID", "standard_column": "MEMBER  ID"},
          1: {"stage_column": "CLAIM NO", "standard_column": "CLAIM NO"}}


@pytest.fixture(scope="module")
def config():
    return load_config(REPO / "config" / "config.yaml")


def _extract(tmp_path, config, overrides, answer=None):
    gaps = {KEY: {"value": answer}} if answer is not None else None
    return extract_contract(mapping_workbook(tmp_path / "p.xlsx", overrides),
                            frd(tmp_path / "frd.json"), config, generated_date=DATE, gaps=gaps)


def test_spaced_names_hold_the_feed_with_one_choice(config, tmp_path):
    with pytest.raises(NeedsAnswersError) as held:
        _extract(tmp_path, config, SPACED)
    (pending,) = held.value.pending
    assert pending.key == KEY
    assert "4 ColumnName cell(s) are stated with spaces (2 stage, 2 standard" in pending.reason
    assert repr(config.answers.underscore_spaces) in pending.reason


def test_the_choice_writes_underscores_and_flags_each_cell(config, tmp_path):
    contract = _extract(tmp_path, config, SPACED, config.answers.underscore_spaces)
    assert contract.needs_answers == []
    feed = contract.feeds[0]
    stage = [f.stage_column for f in feed.fields]
    standard = [f.standard_column for f in feed.fields]
    assert {"MEMBER_ID", "CLAIM_NO"} <= set(stage) and {"MEMBER_ID", "CLAIM_NO"} <= set(standard)
    assert not any(" " in (name or "") for name in stage + standard)
    flags = {f.split(" ")[0]: f for f in feed.extraction_flags
             if f.startswith("sttm_column_name_underscored:")}
    assert set(flags) == {"sttm_column_name_underscored:stage",
                          "sttm_column_name_underscored:standard"}
    assert "2 STTM ColumnName cell(s)" in flags["sttm_column_name_underscored:stage"]
    assert "'CLAIM NO' -> 'CLAIM_NO'" in flags["sttm_column_name_underscored:standard"]
    assert config.answers.underscore_spaces not in str(contract.model_dump())


def test_any_other_answer_keeps_the_question(config, tmp_path):
    with pytest.raises(NeedsAnswersError) as held:
        _extract(tmp_path, config, SPACED, "MEMBER_ID")
    assert [p.key for p in held.value.pending] == [KEY]


def test_a_name_no_identifier_for_another_reason_is_left_to_the_gate(config, tmp_path):
    contract = _extract(tmp_path, config, {0: {"stage_column": "MEMBER-ID"}})
    assert contract.needs_answers == []
    assert "MEMBER-ID" in [f.stage_column for f in contract.feeds[0].fields]
    assert not any(f.startswith("sttm_column_name_underscored:")
                   for f in contract.feeds[0].extraction_flags)


def test_a_sheet_without_spaced_names_is_unchanged(config, tmp_path):
    plain = _extract(tmp_path, config, None)
    answered = _extract(tmp_path, config, None, config.answers.underscore_spaces)
    assert plain.model_dump() == answered.model_dump()      # the answer touches nothing
    assert not any("column_name_underscored" in f for f in plain.feeds[0].extraction_flags)


def test_which_cells_count():
    from codegen.extract.generic import spaced_column_names, underscored

    row = SimpleNamespace(row=12, values={"stage.column": " A  B ", "standard.column": "A_B",
                                          "stage.target_type": "has space"})
    other = SimpleNamespace(row=13, values={"stage.column": "A (B)", "standard.column": None})
    found = spaced_column_names([row, other], ("stage.column", "standard.column"))
    assert [(r.row, role) for r, role, _t in found] == [(12, "stage.column")]
    assert underscored(" A  B ") == "A_B"


def test_the_app_asks_it_as_a_one_option_choice(config):
    from ui.backend.demo import needs_answer_item, pending_question

    pending = SimpleNamespace(key=KEY, reason="sheet 'S': 4 ColumnName cell(s) are stated "
                              "with spaces", candidates=[])
    question = pending_question(pending, KEY, config)
    assert question["kind"] == "choice" and question["leave_blank"] is None
    assert [c["value"] for c in question["candidates"]] == [config.answers.underscore_spaces]
    item = needs_answer_item(question)
    assert (item["section"], item["answer_as"], item["label"]) == ("gaps", "gap", "QUESTION")


def test_the_app_inline_choice_reaches_the_extractor(monkeypatch, tmp_path, config):
    """The App's re-run passes the extractor only the keys it reads (``demo.extractor_gaps``,
    post250) - the choice must be one of them, or the feed stays held back."""
    pytest.importorskip("fastapi")
    import json
    import time

    from ui.backend.demo import DemoRunner
    from ui.backend.service import GenerationStore

    monkeypatch.setenv("CODEGEN_FORCE_MOCK_PROVIDER", "1")
    monkeypatch.setenv("CODEGEN_FORCE_MOCK_LAYOUT", "1")
    for role in ("state", "outputs"):
        (tmp_path / role).mkdir()
        monkeypatch.setenv(f"CODEGEN_STORAGE_{role.upper()}",
                           f"local:{(tmp_path / role).as_posix()}")

    def wait(runner):
        deadline = time.monotonic() + 300
        while runner.state not in ("needs_layout", "needs_answers", "failed", "done"):
            assert time.monotonic() < deadline, runner.stages[-3:]
            time.sleep(0.05)
        return runner.state

    runner = DemoRunner(GenerationStore(str(REPO / "config" / "config.yaml")), index_warmup=False)
    runner.selected_workbook = mapping_workbook(tmp_path / "STTM_feed5.xlsx", SPACED)
    runner.select_frd(frd(tmp_path / "frd.contract.json"), "frd.contract.json")
    runner.start_live()
    assert wait(runner) == "needs_answers", (runner.error, runner.stages[-3:])
    assert [i["key"] for i in runner.status()["needs_answers"]] == [KEY]

    runner.rerun_with_answers({"gaps": {KEY: {"value": config.answers.underscore_spaces}}})
    assert wait(runner) == "done", (runner.error, runner.stages[-3:])
    assert runner.status()["needs_answers"] == []
    [path] = (tmp_path / "outputs" / runner.last_run_label).glob("extracted_sttm.contract.json")
    feed = json.loads(path.read_text(encoding="utf-8"))["feeds"][0]
    assert "MEMBER_ID" in [f["stage_column"] for f in feed["fields"]]
    assert any(f.startswith("sttm_column_name_underscored:") for f in feed["extraction_flags"])

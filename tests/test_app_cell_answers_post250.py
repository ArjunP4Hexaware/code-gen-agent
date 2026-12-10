"""post250 (found 2026-12-10 while building post249): an answer typed in the App for ONE
STTM row's cell question - post74's blank stage type, post213's standard type that reads
a note - never reached the extractor. The App's re-run passed it only the deliberate-blank
gaps (``demo.blank_gaps``, post170), so the question came back on every re-run and the
feed stayed open; the CLI (`generate --answers`) always passed them. Now
``demo.extractor_gaps`` passes every key the extractor reads. DemoRunner, mock, synthetic
Family E workbooks (tests/post73_pairs.py), state and outputs in tmp roles."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from ui.backend.demo import DemoRunner, extractor_gaps  # noqa: E402
from ui.backend.service import GenerationStore  # noqa: E402

from codegen.config import load_config  # noqa: E402
from post73_pairs import frd, mapping_workbook  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
CASES = {
    "post213 standard type": ("feeds[0].columns[2].standard_type",
                              {2: {"standard_type": "Derived"}}),
    "post74 stage type": ("feeds[0].columns[2].target_type", {2: {"stage_type": None}}),
}


@pytest.fixture()
def roles(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEGEN_FORCE_MOCK_PROVIDER", "1")
    monkeypatch.setenv("CODEGEN_FORCE_MOCK_LAYOUT", "1")
    for role in ("state", "outputs"):
        (tmp_path / role).mkdir()
        monkeypatch.setenv(f"CODEGEN_STORAGE_{role.upper()}",
                           f"local:{(tmp_path / role).as_posix()}")
    return tmp_path


def _wait(runner: DemoRunner) -> str:
    deadline = time.monotonic() + 300
    while runner.state not in ("needs_layout", "needs_answers", "failed", "done"):
        assert time.monotonic() < deadline, runner.stages[-3:]
        time.sleep(0.05)
    return runner.state


def _asked(runner: DemoRunner) -> list[str]:
    return [item["key"] for item in runner.status().get("needs_answers") or []]


@pytest.mark.parametrize("case", CASES)
def test_an_inline_cell_answer_reaches_the_extractor(roles, case):
    key, overrides = CASES[case]
    runner = DemoRunner(GenerationStore(str(REPO / "config" / "config.yaml")),
                        index_warmup=False)
    runner.selected_workbook = mapping_workbook(roles / "STTM_feed5.xlsx", overrides)
    runner.select_frd(frd(roles / "frd.contract.json"), "frd.contract.json")
    runner.start_live()
    assert _wait(runner) == "done", (runner.error, runner.stages[-3:])
    assert key in _asked(runner)

    runner.rerun_with_answers({"gaps": {key: {"value": "String"}}})
    assert _wait(runner) == "done", (runner.error, runner.stages[-3:])
    assert key not in _asked(runner)
    [path] = (roles / "outputs" / runner.last_run_label).glob("extracted_sttm.contract.json")
    contract = json.loads(path.read_text(encoding="utf-8"))
    assert key not in [q["key"] for q in contract.get("needs_answers") or []]
    assert any(f.startswith(f"answered_cell:{key}")
               for f in contract["feeds"][0]["extraction_flags"])


def test_only_the_keys_the_extractor_reads_are_passed():
    config = load_config(REPO / "config" / "config.yaml")

    class F:
        def __init__(self, name):
            self.feed_name = name

    feeds = [F("a"), F("b")]
    gaps = {"feeds[1].columns[3].standard_type": {"value": "String"},
            "feeds[0].column_names": {"value": config.answers.underscore_spaces},
            "feeds[0].frequency": {"value": config.answers.leave_blank},
            "feeds[0].recycle.applies_to": {"value": "MEMBER_ID"},
            "feeds[0].stage_target.load_strategy": {"value": "Append"},   # the layout's
            "feeds[1].columns[4].target_type": {"value": "  "}}           # empty: no answer
    assert extractor_gaps(gaps, config, feeds, feeds) == {
        "feeds[1].columns[3].standard_type": {"value": "String"},
        "feeds[0].column_names": {"value": config.answers.underscore_spaces},
        "feeds[0].frequency": {"value": config.answers.leave_blank},
        "feeds[0].recycle.applies_to": {"value": "MEMBER_ID"}}
    # renumbered to the run FRD: layout feeds[1] is the run's feeds[0] when feeds[0] is set aside
    assert extractor_gaps({"feeds[1].columns[3].standard_type": {"value": "String"}},
                          config, [feeds[1]], feeds) == {
        "feeds[0].columns[3].standard_type": {"value": "String"}}

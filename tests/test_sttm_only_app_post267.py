"""post267: the App's STTM-only run - an EDH / BSL STTM ALONE (no FRD) -> the target DDL.

With the "STTM only" switch on, Generate needs no FRD: the run goes through
``codegen.pipeline_run.run_pair`` (``codegen run`` without ``--frd``), its questions are
the page's needs-answers items (gaps keys, answered inline and re-run), its DDL + log are
the card's downloads, and no feed run is served. Off, a run with no FRD is refused as
before. Synthetic workbook (tests/test_edh_sttm_ddl.py); state and outputs in tmp roles.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from ui.backend.demo import DemoRunner  # noqa: E402
from ui.backend.service import GenerationStore  # noqa: E402

from test_edh_sttm_ddl import _workbook  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ANSWERS = {"target_catalog": "syn_edh", "target_schema": "syn_gold",
           "fact_gamma.gamma_value.target_type": "INT",
           "fact_gamma.gamma late.column_name": "gamma_late",
           "fact_gamma.3_month_total.nullable": "NULLABLE"}


@pytest.fixture()
def roles(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEGEN_FORCE_MOCK_PROVIDER", "1")
    monkeypatch.setenv("CODEGEN_FORCE_MOCK_LAYOUT", "1")
    for role in ("state", "outputs"):
        (tmp_path / role).mkdir()
        monkeypatch.setenv(f"CODEGEN_STORAGE_{role.upper()}",
                           f"local:{(tmp_path / role).as_posix()}")
    return tmp_path


def _runner(tmp_path: Path) -> DemoRunner:
    runner = DemoRunner(GenerationStore(str(REPO / "config" / "config.yaml")),
                        index_warmup=False)
    runner.selected_workbook = _workbook(tmp_path / "synthetic_edh_sttm.xlsx")
    return runner


def _wait(runner: DemoRunner, *states: str, timeout: float = 240.0) -> str:
    deadline = time.monotonic() + timeout
    while runner.state not in states:
        assert time.monotonic() < deadline, f"stuck in {runner.state}: {runner.stages[-3:]}"
        time.sleep(0.05)
    return runner.state


def test_without_the_switch_a_run_with_no_frd_is_refused(roles):
    runner = _runner(roles)
    with pytest.raises(ValueError):
        runner.start_live()
    assert runner.state == "idle"


def test_sttm_only_writes_the_answered_tables_asks_the_rest_then_reruns(roles):
    runner = _runner(roles)
    runner.set_sttm_only(True)
    runner.start_live()
    assert _wait(runner, "done", "needs_answers", "failed") == "done", runner.error
    status = runner.status()
    result = status["sttm_only_result"]
    assert result["outcome"] == "NEEDS_ANSWERS"
    assert result["tables"] == {"read": 3, "written": 1, "held": 2}     # fact_beta states it
    names = {f["name"] for f in result["files"]}
    assert names == {"synthetic_edh_sttm_EDH_DDL.txt", "synthetic_edh_sttm_EDH_LOG.md",
                     "synthetic_edh_sttm_EDH_LOAD_DRAFT.sql"}     # post268: + the draft
    assert runner.sttm_only_file("synthetic_edh_sttm_EDH_LOAD_DRAFT.sql") is not None
    items = {i["key"]: i for i in status["needs_answers"]}
    assert set(ANSWERS) <= set(items)
    assert all(i["answer_as"] == "gap" and i["question"]["kind"] == "text"
               for i in items.values())
    assert {i["feed_name"] for i in items.values()} == {
        "every table with no target catalog / schema of its own", "fact_gamma"}
    assert items["target_catalog"]["question"]["candidates"] == [
        {"value": "syn_edh", "source": "STTM"}]                   # stated for another table
    ddl = runner.sttm_only_file("synthetic_edh_sttm_EDH_DDL.txt")
    assert ddl is not None and "syn_edh.syn_gold.fact_beta" in ddl.read_text(encoding="utf-8")
    assert runner.sttm_only_file("../selection.json") is None        # only listed names

    runner.rerun_with_answers({"gaps": {k: {"value": v} for k, v in ANSWERS.items()}})
    assert _wait(runner, "done", "needs_answers", "failed") == "done", runner.error
    status = runner.status()
    assert status["sttm_only_result"]["outcome"] == "PASS"
    assert status["sttm_only_result"]["tables"] == {"read": 3, "written": 3, "held": 0}
    assert status["needs_answers"] == []
    text = runner.sttm_only_file("synthetic_edh_sttm_EDH_DDL.txt").read_text(encoding="utf-8")
    assert "`3_month_total` INT" in text and "gamma_late INT" in text


def test_every_table_held_back_ends_as_needs_answers(roles, tmp_path):
    from openpyxl import Workbook

    from test_edh_sttm_ddl import _mapping

    wb = Workbook()
    _mapping(wb.active, [("std_s.src", "k", "dim_only", "only_key", "BIGINT", "NOT NULL", "k")])
    path = tmp_path / "only_held.xlsx"
    wb.save(path)
    runner = DemoRunner(GenerationStore(str(REPO / "config" / "config.yaml")),
                        index_warmup=False)
    runner.selected_workbook = path
    runner.set_sttm_only(True)
    runner.start_live()
    assert _wait(runner, "done", "needs_answers", "failed") == "needs_answers", runner.error
    assert {i["key"] for i in runner.status()["needs_answers"]} == {"target_catalog",
                                                                    "target_schema"}


def test_the_api_switch_and_download(roles, monkeypatch):
    from ui.backend import main

    if main.store is None:
        pytest.skip("the App's store did not start in this environment")
    runner = _runner(roles)
    monkeypatch.setattr(main, "runner", runner)
    client = TestClient(main.app, raise_server_exceptions=False)
    assert client.post("/api/demo/sttm-only", json={"enabled": True}).json()["sttm_only"] is True
    assert client.get("/api/demo/sttm-only/files/x.txt").status_code == 404   # no run yet
    runner.start_live()
    _wait(runner, "done", "needs_answers", "failed")
    got = client.get("/api/demo/sttm-only/files/synthetic_edh_sttm_EDH_LOG.md")
    assert got.status_code == 200 and got.text.startswith("# EDH target DDL")
    assert "attachment" in got.headers["content-disposition"]
    runner.state = "running"
    assert client.post("/api/demo/sttm-only", json={"enabled": False}).status_code == 409
    runner.state = "done"

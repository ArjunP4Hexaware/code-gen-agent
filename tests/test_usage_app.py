"""post252: the Usage page - one record per run (ui/backend/usage.py), counted for the
signed-in user or, for a usage admin, for everyone (the unified agent's C26 rule).

Synthetic users only; every role is a tmp_path folder."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from ui.backend import main, usage  # noqa: E402
from ui.backend import stores as ui_stores  # noqa: E402
from ui.backend.demo import DemoRunner, RunCancelled  # noqa: E402
from ui.backend.service import GenerationStore  # noqa: E402

from codegen.reasoning.usage import StageUsage  # noqa: E402
from codegen.storage import open_storage  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ALICE = {"x-forwarded-email": "alice@example.com"}
BOB = {"x-forwarded-email": "Bob@Example.com"}
BOSS = {"x-forwarded-email": "Boss@Example.com"}        # a feedback admin, mixed case
LEAD = {"x-forwarded-email": "Lead@Example.com"}        # in ACFC_USAGE_ADMINS


def _live(calls: int = 3) -> dict:
    return StageUsage(stage="layout", provider="databricks_fmapi",
                      endpoint="databricks-claude-opus-5-5", model="claude-opus-5-5",
                      calls=calls, requests=calls, seconds=40.0, input_tokens=20_000,
                      output_tokens=3_000).as_dict()


@pytest.fixture
def roles(monkeypatch, tmp_path):
    outputs, state = tmp_path / "outputs", tmp_path / "state"
    outputs.mkdir()
    state.mkdir()
    (state / "feedback_admins.txt").write_text("boss@example.com\n", encoding="utf-8")
    env = {"CODEGEN_STORAGE_OUTPUTS": f"local:{outputs.as_posix()}",
           "CODEGEN_STORAGE_STATE": f"local:{state.as_posix()}"}
    monkeypatch.setattr(ui_stores, "open_storage",
                        lambda config, base: open_storage(config, base, env=env))
    monkeypatch.setenv(usage.ADMINS_ENV, " other@example.com , LEAD@example.com ")
    ui_stores.reset_stores()
    store = GenerationStore(str(REPO / "config" / "config.yaml"))
    monkeypatch.setattr(main, "store", store)
    yield {"store": store, "root": outputs / usage.ROOT}
    ui_stores.reset_stores()


def _records(root: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("run_*.json"))]


def _run(store, work, *, user="alice@example.com", kind="new") -> DemoRunner:
    box: dict = {}
    runner = DemoRunner(store, work=lambda: work(box["r"]), index_warmup=False)
    box["r"] = runner
    runner.state = "running"
    runner._run_user, runner._run_kind = user, kind
    runner._run()
    return runner


# ---------------------------------------------------------------- the record

def test_a_live_run_writes_one_record_with_its_user_outcome_and_cost(roles):
    def work(r):
        r._run_label = "demo_20261211_100000"
        r.outcome = "PASS"
        r.model_usage = [_live()]

    runner = _run(roles["store"], work, user="Alice@Example.com")
    assert runner.state == "done"
    [rec] = _records(roles["root"])
    assert rec["user"] == "alice@example.com"
    assert rec["run_label"] == "demo_20261211_100000"
    assert (rec["state"], rec["outcome"], rec["kind"]) == ("done", "PASS", "new")
    assert rec["provider"] == "live" and rec["calls"] == 3
    assert rec["cost_usd"] == pytest.approx((20_000 * 4.0 + 3_000 * 20.0) / 1_000_000)
    assert rec["sttm_count"] == 1 and rec["error_type"] is None
    assert usage.RUN_ID_RE.match(rec["run_id"])


def test_a_mock_run_has_no_cost(roles):
    def work(r):
        r.outcome = "PASS_WITH_OPEN_INPUTS"
        r.model_usage = [StageUsage(stage="layout", provider="mock", requests=1).as_dict()]

    _run(roles["store"], work)
    [rec] = _records(roles["root"])
    assert rec["provider"] == "mock" and rec["calls"] == 0 and rec["cost_usd"] is None


def test_a_run_that_fails_before_its_folder_is_still_recorded_by_error_type_only(roles):
    def work(r):
        raise RuntimeError("a message that may quote a document")

    runner = _run(roles["store"], work, kind="rerun")
    assert runner.state == "failed"
    [rec] = _records(roles["root"])
    assert rec["run_label"] is None and rec["state"] == "failed"
    assert rec["error_type"] == "RuntimeError" and rec["kind"] == "rerun"
    assert "message" not in json.dumps(rec)


def test_a_cancelled_run_is_not_recorded(roles):
    def work(r):
        raise RunCancelled("cancelled")

    runner = _run(roles["store"], work)
    assert runner.state == "idle"
    assert _records(roles["root"]) == []


@pytest.mark.parametrize("ending", ["done", "needs_answers", "failed"])
def test_the_record_is_written_before_the_run_shows_its_end_state(roles, monkeypatch, ending):
    """Whoever sees the run's end state (the page, a poller) finds its record."""
    from ui.backend.demo import RunNeedsAnswers

    states, real_save = [], usage.save

    def save(outputs, rec):
        states.append(box["r"].state)
        real_save(outputs, rec)

    def work(r):
        r.outcome = "PASS"
        if ending == "needs_answers":
            raise RunNeedsAnswers("held")
        if ending == "failed":
            raise RuntimeError("x")

    monkeypatch.setattr(usage, "save", save)
    box: dict = {}
    runner = DemoRunner(roles["store"], work=lambda: work(box["r"]), index_warmup=False)
    box["r"] = runner
    runner.state = "running"
    runner._run()
    assert runner.state == ending
    assert states == ["running"]
    assert _records(roles["root"])[0]["state"] == ending


def test_a_failed_record_write_never_fails_the_run(roles, monkeypatch):
    def boom(outputs, rec):
        raise OSError("disk full")

    monkeypatch.setattr(usage, "save", boom)
    runner = _run(roles["store"], lambda r: setattr(r, "outcome", "PASS"))
    assert runner.state == "done"


def test_generate_and_rerun_pass_the_signed_in_user(roles, monkeypatch):
    seen = []

    class Runner:
        def start_live(self, **kw):
            seen.append(("start", kw))

        def rerun_with_answers(self, answers, **kw):
            seen.append(("rerun", kw))

    monkeypatch.setattr(main, "_require_runner", lambda: Runner())
    monkeypatch.setattr(main, "_live_ready", lambda: (True, ""))
    monkeypatch.setattr(main, "_refresh_state", lambda: None)
    monkeypatch.setattr(main, "demo_status", lambda: {})
    client = TestClient(main.app)
    run = client.post("/api/demo/run-live", json={"confirm": True}, headers=ALICE)
    assert run.status_code == 200
    assert client.post("/api/demo/rerun-with-answers", json={"confirm": True, "answers": {}},
                       headers=BOB).status_code == 200
    assert seen == [("start", {"user": "alice@example.com"}),
                    ("rerun", {"user": "Bob@Example.com"})]


# ---------------------------------------------------------------- the report

def _rec(user: str, day: str, *, outcome="PASS", state="done", cost=None, wall=120.0) -> dict:
    started = datetime.fromisoformat(f"{day}T10:00:00+00:00")
    return usage.build_record(
        run_id=usage.new_run_id(started), user=user, started_at=started, ended_at=started,
        wall_seconds=wall, waited_seconds=0, state=state, outcome=outcome, kind="new",
        sttm_count=1, output_parts=["framework"], run_label=None,
        model_usage=[_live()] if cost else [], questions_open=0, feeds_held=0,
        error_type=None, version="t", prices=None) | ({"cost_usd": cost} if cost else {})


@pytest.fixture
def seeded(roles):
    store = ui_stores.get_stores(roles["store"].config).outputs
    for rec in (_rec("alice@example.com", "2026-12-01", cost=0.5),
                _rec("alice@example.com", "2026-12-16", outcome="NEEDS_ANSWERS",
                     state="needs_answers"),
                _rec("bob@example.com", "2026-12-02", outcome=None, state="failed")):
        usage.save(store, rec)
    (roles["root"] / "notes.txt").write_text("not a record", encoding="utf-8")
    return TestClient(main.app)


@pytest.mark.parametrize("who", [BOSS, LEAD])
def test_a_usage_admin_sees_everyone(seeded, who):
    body = seeded.get("/api/usage", headers=who).json()
    assert body["scope"] == "all" and body["usage_admin"] is True
    t = body["totals"]
    assert (t["runs"], t["users"], t["completed"], t["needs_answers"], t["failed"]) == \
        (3, 2, 1, 1, 1)
    assert t["cost_usd"] == 0.5 and t["runs_with_cost"] == 1
    assert [u["user"] for u in body["users"]] == ["alice@example.com", "bob@example.com"]
    assert body["counting_since"] == "2026-12-01"
    assert body["feedback"] == {"total": 0, "open": 0}
    # Monday weeks, the empty week between kept
    assert [w["week"] for w in body["weeks"]] == ["2026-11-30", "2026-12-07", "2026-12-14"]
    assert [w["runs"] for w in body["weeks"]] == [2, 0, 1]


def test_anyone_else_sees_only_their_own_runs(seeded):
    body = seeded.get("/api/usage", headers=BOB).json()
    assert body["scope"] == "own" and body["usage_admin"] is False
    assert body["totals"]["runs"] == 1 and [u["user"] for u in body["users"]] == \
        ["bob@example.com"]
    assert body["feedback"] is None
    assert seeded.get("/api/usage", headers={"x-forwarded-email": "nobody@example.com"}
                      ).json()["totals"]["runs"] == 0


def test_the_date_range_and_a_bad_date(seeded):
    body = seeded.get("/api/usage?from=2026-12-02&to=2026-12-10", headers=BOSS).json()
    assert body["totals"]["runs"] == 1 and body["range"] == {"from": "2026-12-02",
                                                               "to": "2026-12-10"}
    assert seeded.get("/api/usage?from=12/02/2026", headers=BOSS).status_code == 400


def test_no_records_yet(roles):
    body = TestClient(main.app).get("/api/usage", headers=ALICE).json()
    assert body["totals"]["runs"] == 0 and body["weeks"] == [] and \
        body["counting_since"] is None


def test_a_workspace_outputs_role_keeps_the_records_remotely(tmp_path):
    from codegen.storage import RoleStore
    from codegen.storage.remote import WorkspaceBackend
    from storage_fakes import FakeWorkspaceClient

    backend = WorkspaceBackend("/Workspace/Users/u/shared/out", client=FakeWorkspaceClient())
    outputs = RoleStore("outputs", backend, tmp_path / "work")
    rec = _rec("alice@example.com", "2026-12-11")
    usage.save(outputs, rec)
    assert usage.load(outputs) == [rec]

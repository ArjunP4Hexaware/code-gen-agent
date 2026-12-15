"""post257 (2026-12-15, a tester on the unified agent): the App was redeployed a minute
after a run finished, and every download on the page left open failed ("No file") - the
restart emptied the in-memory store. Now the served live run's label is kept in the state
role (``served_run.json``) and a restart serves that run again before the first request.
Only under a configured (non-default) state role - the deployed Apps; the checkout's
``ui/backend/state`` is never written. Synthetic CV-golden run directories."""
from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

import pytest
from ui.backend import stores as ui_stores
from ui.backend.replay import load_past_live_run, restore_served_run
from ui.backend.service import SERVED_RUN_FILE, STATE_DIR, GenerationStore

from codegen.storage import open_storage

REPO = Path(__file__).resolve().parents[1]
_FRD = REPO / "fixtures" / "contracts" / "FRD_demo_cv_golden.contract.json"
_STTM = REPO / "fixtures" / "contracts" / "sttm_mapping_contracts_cv_golden.json"
CV_FEEDS = ["cv_community_demographic_risk", "cv_community_risk", "cv_individual_risk"]
RUN = "demo_20261215_154552"

pytestmark = pytest.mark.skipif(not (_FRD.is_file() and _STTM.is_file()),
                                reason="demo fixture pair not restored")


@pytest.fixture
def roles(monkeypatch, tmp_path):
    """State on a scratch dir; outputs under the repo's out/ (written_files are
    repo-relative, as for real runs) in a folder of its own, removed afterwards."""
    state = tmp_path / "state"
    state.mkdir()
    outputs = REPO / "out" / f"_pytest_served_{uuid.uuid4().hex[:12]}"
    outputs.mkdir(parents=True)
    env = {"CODEGEN_STORAGE_STATE": f"local:{state.as_posix()}",
           "CODEGEN_STORAGE_OUTPUTS": f"local:{outputs.as_posix()}"}
    monkeypatch.setattr(ui_stores, "open_storage",
                        lambda config, base: open_storage(config, base, env=env))
    yield state, outputs
    shutil.rmtree(outputs, ignore_errors=True)


def _make_run(outputs: Path, name: str = RUN) -> Path:
    run_dir = outputs / name
    for feed in CV_FEEDS:
        (run_dir / feed).mkdir(parents=True)
        (run_dir / feed / "README.md").write_text("generated", encoding="utf-8")
    shutil.copyfile(_FRD, run_dir / "frd.contract.json")
    shutil.copyfile(_STTM, run_dir / "extracted_sttm.contract.json")
    return run_dir


def _store() -> GenerationStore:
    return GenerationStore(str(REPO / "config" / "config.yaml"))


def test_a_restart_serves_the_run_again_and_its_downloads_work(roles):
    state, outputs = roles
    _make_run(outputs)
    before = _store()
    load_past_live_run(before, RUN)
    assert json.loads((state / SERVED_RUN_FILE).read_text(encoding="utf-8")) == {"label": RUN}

    after = _store()                                   # the restarted App
    assert after.runs == {}
    assert restore_served_run(after) == RUN
    assert after.label == RUN and after.mode == "live"
    assert sorted(after.runs) == CV_FEEDS
    # the page's download link (slug + path) answers again
    assert after.read_generated_bytes(CV_FEEDS[0], "README.md")


def test_a_deleted_run_is_forgotten_and_a_restart_serves_nothing(roles):
    state, outputs = roles
    _make_run(outputs)
    store = _store()
    load_past_live_run(store, RUN)
    assert store.forget_runs([RUN]) is True
    assert json.loads((state / SERVED_RUN_FILE).read_text(encoding="utf-8")) == {"label": None}
    assert restore_served_run(_store()) is None


def test_a_record_whose_run_is_gone_starts_empty_without_raising(roles):
    state, _outputs = roles
    (state / SERVED_RUN_FILE).write_text(json.dumps({"label": "demo_20000101_000000"}),
                                         encoding="utf-8")
    store = _store()
    assert restore_served_run(store) is None
    assert store.runs == {} and store.label is None


def test_an_unreadable_record_starts_empty_without_raising(roles):
    state, _outputs = roles
    (state / SERVED_RUN_FILE).write_text("{not json", encoding="utf-8")
    assert restore_served_run(_store()) is None


def test_the_default_state_role_writes_and_restores_nothing(monkeypatch):
    """The checkout's ui/backend/state is shared by every test: never written."""
    record = STATE_DIR / SERVED_RUN_FILE
    existed = record.is_file()
    store = _store()
    store.adopt({}, [], mode="live", label=RUN, out_root=REPO / "out",
                reports_root=REPO / "out" / "reports")
    assert record.is_file() == existed
    assert restore_served_run(_store()) is None


def test_the_app_start_restores_it(roles, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from ui.backend import main

    _state, outputs = roles
    _make_run(outputs)
    load_past_live_run(_store(), RUN)
    restarted = _store()
    monkeypatch.setattr(main, "store", restarted)
    with TestClient(main.app) as client:              # runs the lifespan (startup)
        feeds = client.get("/api/feeds").json()
        assert feeds["label"] == RUN and feeds["mode"] == "live"
        got = client.get(f"/api/feeds/{CV_FEEDS[0]}/download", params={"path": "README.md"})
        assert got.status_code == 200

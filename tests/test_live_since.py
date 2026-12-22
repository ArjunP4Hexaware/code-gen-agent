"""tools/check/live_since.py (2026-12-22): the commit an App runs and when it FIRST went
live - the daily morning redeploy of the same commit is not the deploy that shipped it."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "check" / "live_since.py"
_spec = importlib.util.spec_from_file_location("live_since", _PATH)
live_since = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(live_since)


def _dep(when: str, commit: str, state: str = "SUCCEEDED") -> dict:
    return {"create_time": when, "status": {"state": state},
            "git_source": {"branch": "main", "resolved_commit": commit}}


def test_the_first_deploy_of_the_running_commit_wins_over_the_daily_redeploys():
    deps = [_dep("2026-12-22T08:39:19Z", "b" * 40), _dep("2026-12-21T20:02:00Z", "b" * 40),
            _dep("2026-12-21T08:40:00Z", "a" * 40),
            _dep("2026-12-23T08:40:00Z", "c" * 40, "FAILED")]
    assert live_since.first_live(deps) == ("bbbbbbb", "2026-12-21 20:02", 2)


def test_a_snapshot_or_no_deployment():
    snap = [{"create_time": "2026-12-22T08:39:00Z", "status": {"state": "SUCCEEDED"}}]
    assert live_since.first_live(snap) == ("-", "2026-12-22 08:39", 1)
    assert live_since.first_live([]) == ("-", "- -", 0)

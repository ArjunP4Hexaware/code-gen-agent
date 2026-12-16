"""The xdist groups conftest sets are REAL (2026-12-16) - checked by BEHAVIOUR.

`pytest -n <k> --dist loadgroup` must keep every module listed in
tests/shared_state_modules.txt on ONE worker. It silently did not for ~7 weeks:
conftest's mark came after xdist 3.8's hook turned marks into the id's `@group` suffix
(fixed by `tryfirst`), and pytest 9.2 ignores that rewrite (xdist #1386; pytest-xdist 3.9
sends the group names separately instead - pyproject caps pytest < 9.2 until 3.9 is the
floor here). An id-suffix check fits only one of those xdist versions, so this test runs
two cheap shared-state modules on 2 workers in a child pytest and asserts one worker ran
them all. The recorder plugin writes `<worker> <nodeid>` per test start.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SHARED_PAIR = ("tests/test_live_run_history.py", "tests/test_clear_runs.py")
RECORDER = '''
import os

def pytest_runtest_logstart(nodeid, location):
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker:
        with open(os.environ["XDIST_GROUP_RECORD"], "a", encoding="utf-8") as fh:
            fh.write(f"{worker} {nodeid}\\n")
'''


def test_the_shared_state_modules_run_on_one_worker(tmp_path):
    pytest.importorskip("xdist")
    from conftest import shared_state_modules

    assert {Path(m).stem for m in SHARED_PAIR} <= shared_state_modules()
    (tmp_path / "xdist_group_recorder.py").write_text(RECORDER, encoding="utf-8")
    record = tmp_path / "record.txt"
    env = {**os.environ, "XDIST_GROUP_RECORD": str(record),
           "PYTHONPATH": os.pathsep.join([str(tmp_path), os.environ.get("PYTHONPATH", "")])}
    env.pop("PYTEST_XDIST_WORKER", None)
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         "-p", "xdist_group_recorder", "-n", "2", "--dist", "loadgroup", *SHARED_PAIR],
        cwd=REPO, env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    lines = record.read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 20, lines                       # both modules ran
    workers = {line.split(" ", 1)[0] for line in lines}
    assert len(workers) == 1, (
        f"the shared-state modules ran on {sorted(workers)} - xdist groups are not "
        "applied (check conftest's tryfirst and the pytest / pytest-xdist versions)")

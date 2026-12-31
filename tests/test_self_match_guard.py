""".claude/hooks/self_match_guard.py (2026-12-22): a Bash call running `pgrep -f` /
`pkill -f` is blocked (it matches its own shell); a command that only mentions it passes."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "self_match_guard.py"
_spec = importlib.util.spec_from_file_location("self_match_guard", HOOK)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


@pytest.mark.parametrize("command", [
    "pkill -f uvicorn",
    "until ! pgrep -f 'export-dir'; do sleep 1; done",
    "while pgrep -af pytest >/dev/null; do sleep 5; done",
    "cd /tmp && pkill -9 -f server.py",
    "x=$(pgrep -f codegen)",
    "pgrep --full serve_local",
    "sleep 1; sudo pkill -fl node",
])
def test_a_self_matching_call_is_found(command):
    assert guard.offending(command)


@pytest.mark.parametrize("command", [
    "pgrep uvicorn",
    "pkill -9 node",
    "kill \"$(cat /tmp/t/ui/server.pid)\"",
    "grep -n 'pgrep -f' docs/CLAUDE_HISTORY.md",
    "echo never pkill -f here",
    "git commit -m 'no pkill -f'",
    "ls -f /tmp",
])
def test_a_mention_or_a_safe_call_passes(command):
    assert guard.offending(command) is None


def _run(event: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(event),
                          capture_output=True, text=True, check=False)


def test_the_hook_blocks_with_exit_2_and_a_reason():
    done = _run({"tool_name": "Bash", "tool_input": {"command": "pkill -f uvicorn"}})
    assert done.returncode == 2
    assert "pkill -f" in done.stderr and "PID" in done.stderr


def test_other_tools_and_bad_input_pass():
    assert _run({"tool_name": "Edit", "tool_input": {"command": "pkill -f x"}}).returncode == 0
    done = subprocess.run([sys.executable, "-I", str(HOOK)], input="not json",
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0

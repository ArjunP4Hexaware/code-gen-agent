""".claude/hooks/client_term_warn.py (2026-12-22): a Bash output holding a denylist term
gets a warning that never prints the term; no denylist copy = no check."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "client_term_warn.py"


def _run(event: dict, denylist: Path | None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "CODEGEN_LEAKGATE_DENYLIST"}
    env["CODEGEN_LEAKGATE_DENYLIST"] = str(denylist) if denylist else "/nonexistent/denylist"
    return subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(event),
                          capture_output=True, text=True, check=False, env=env)


def _bash(stdout: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": "x"},
            "tool_response": {"stdout": stdout, "stderr": ""}}


def test_a_term_in_the_output_warns_without_naming_it(tmp_path):
    deny = tmp_path / "deny.txt"
    deny.write_text("# a comment\nsynzorbel\nabc\nQuixplat\n", encoding="utf-8")
    done = _run(_bash("found SYNZORBEL and quixplat_7 here"), deny)
    assert done.returncode == 2
    assert "2 denylist term(s)" in done.stderr and "[2, 4]" in done.stderr
    assert "synzorbel" not in done.stderr.casefold() and "quixplat" not in done.stderr.casefold()


def test_clean_output_short_terms_other_tools_and_no_list_pass(tmp_path):
    deny = tmp_path / "deny.txt"
    deny.write_text("synzorbel\nabc\n", encoding="utf-8")
    assert _run(_bash("nothing here, abc"), deny).returncode == 0      # 3 letters: never matched
    edit = {"tool_name": "Edit", "tool_response": "synzorbel"}
    assert _run(edit, deny).returncode == 0
    assert _run(_bash("synzorbel"), None).returncode == 0              # no copy: no check

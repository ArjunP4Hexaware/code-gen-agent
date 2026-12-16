# Flaky tests — the record

One section per flaky test: what CI showed, the hypotheses, and EVERY reproduction attempt
(`tools/check/flake_hunt.sh` appends a row under "Attempts"; hand-made attempts are added
by hand in the same shape). Test ids and counts only - no client text. When a flake is
fixed: its root cause and the BUG_FIX_LOG entry here, then the section stays as the record.

## F1 — d1: `test_live_run_history.py::test_fmapi_chat_reports_the_response_tokens`

**Status:** OPEN (found 2026-12-16; RESTART open item -20).

**Symptom (CI `pytest (d1)`, `-n auto --dist loadgroup`, 4 vCPU runner):**
`DatabricksTransportError: serving_endpoints.query('e') failed: No module named 'databricks'`,
raised at `src/codegen/databricks.py :: chat` on
`from databricks.sdk.service.serving import ChatMessage, ChatMessageRole` - though the job
installed databricks-sdk 0.30.0 (its install log). The test passes a fake `client`, so this
import is the first `databricks` import on that path.

**CI history (feature/multi-table, last 40 runs read 2026-12-16):** 2 hits -
49641797661 (75f50ea, 2026-12-15, 3 min 15 s) and 48871438952 (639193f, 2026-12-11,
2 min 41 s); 38 runs without it. The `pytest (full)` job (databricks-sdk 0.176.0) never.
Other d1 failures in those 40: 1 (`test_no_notebook_marker_post243`, 6ff1b33 - a real
failure of its day, not this flake).

**Ruled out (by reading, 2026-12-16):**
- `tests/test_databricks.py`'s fake `databricks` module (`monkeypatch.setitem(sys.modules,
  ...)`): that whole module is SKIPPED in d1 (no fastapi), so it never runs there.
- Any other test patching `sys.modules['databricks*']`, `sys.path` (only inserts of
  `scripts/` / `tools/` dirs, none holding a `databricks` module), `sys.meta_path`,
  `importlib` finders, or installing into / editing the venv: none found.
  `test_banner_single_line`'s `builtins.__import__` patch blocks only `sqlglot` and is
  monkeypatched (restored).
- `codegen._srcpath.ensure_src_first` drops only `codegen*` modules and keeps every
  `sys.path` entry.

**Hypotheses still open:**
- H1 state an EARLIER test on the same worker leaves (not found by reading). Evidence
  will come from conftest's missing-module diagnostics (since the commit adding this file):
  a hit's report now carries `sys.path`, the `databricks*` modules, `find_spec`, the cwd
  and the tests that worker ran before.
- H2 a FRESH venv (no `.pyc` yet, as on every CI runner) with 4 workers importing at once.
- H3 CI's speed (≈ 3 min vs ≈ 7.5 min here) changing which tests share a worker.
- H4 the pkgutil-style namespace `databricks/__init__.py` (`extend_path` over `sys.path`)
  computing `__path__` while `sys.path` / the cwd is in an unusual state.

## Attempts

| date | tree | env | workers | venv | hits / runs | avg run | note |
|---|---|---|---|---|---|---|---|
| 2026-12-16 | ef9c21d | d1 | -n auto (4) | checkout's `.venv-d1` (warm .pyc), worktree | 0 / 5 | 445 s | plain repeat (by hand; every run also failed `test_edh_e2e_reader::test_cli_questions_workbook_is_refused_inside_the_repo_and_read_back` - the checkout's editable install in a worktree, not a bug) |

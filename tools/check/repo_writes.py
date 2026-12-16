"""pytest plugin: which tests WRITE inside the checkout (and read its shared dirs).

    PYTHONPATH=tools/check .venv/bin/python -m pytest -p repo_writes -p no:cacheprovider \
        -n 3 --dist loadgroup -q
    .venv/bin/python -I tools/check/repo_writes.py report [/tmp/t/repo_writes]
    .venv/bin/python -I tools/check/repo_writes.py check  [/tmp/t/repo_writes]   # CI

Decides membership of conftest's `repo_shared_state` xdist group by evidence (2026-12-16):
a module belongs there (tests/shared_state_modules.txt) only if it writes - or reads what
another test writes - under the checkout; `check` exits 1 naming any such module the list
lacks. A sys.addaudithook records, per test id, every open-for-write, mkdir, rename,
replace, remove, rmdir and rmtree whose path resolves inside the repo (minus __pycache__
/ .pytest_cache / .ruff_cache), and every read under the SHARED dirs below. One JSONL file
per process in $REPO_WRITES_DIR (default /tmp/t/repo_writes). A background thread's I/O
is charged to the test running at that moment. Paths are repo-relative, test ids only.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get("REPO_WRITES_DIR", "/tmp/t/repo_writes"))
SHARED = ("inputs", "ui/backend/state")          # what conftest's markers guard
IGNORED = ("__pycache__", ".pytest_cache", ".ruff_cache", ".git/")
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
_current = {"test": None, "last": None}
_seen: set[tuple] = set()
_fh = None
_root = str(REPO) + os.sep


def _rel(path) -> str | None:
    try:
        p = os.fsdecode(path)
    except TypeError:
        return None
    if not isinstance(p, str):
        return None
    p = os.path.abspath(p)
    if not p.startswith(_root):
        return None
    rel = p[len(_root):]
    return None if any(i in rel for i in IGNORED) else rel


def _record(kind: str, path) -> None:
    # between tests (a background thread of the last one): charged to it, marked
    test = _current["test"] or (_current["last"] and _current["last"] + " (after)")
    rel = _rel(path)
    if test is None or rel is None or _fh is None:
        return
    if kind == "read" and not rel.startswith(SHARED):
        return
    key = (test, kind, rel)
    if key in _seen:
        return
    _seen.add(key)
    _fh.write(json.dumps({"test": test, "kind": kind, "path": rel}) + "\n")
    _fh.flush()


def _hook(event: str, args: tuple) -> None:
    if _current["test"] is None and _current["last"] is None:
        return
    try:
        # Only ABSOLUTE paths: a relative one is usually relative to a dir_fd
        # (shutil.rmtree / copytree inside a tmp dir), which the open event does not carry.
        if event == "open":
            path, mode, flags = args
            if isinstance(path, int) or not os.path.isabs(os.fsdecode(path)):
                return
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & WRITE_FLAGS)
            _record("write" if writing else "read", path)
        elif event in ("os.mkdir", "os.remove", "os.rmdir", "shutil.rmtree"):
            if os.path.isabs(os.fsdecode(args[0])):
                _record("write", args[0])
        elif event in ("os.rename", "os.replace"):
            for path in args[:2]:
                if os.path.isabs(os.fsdecode(path)):
                    _record("write", path)
    except Exception:  # noqa: BLE001 - a tracer never breaks a test
        pass


def pytest_configure(config):
    global _fh
    OUT.mkdir(parents=True, exist_ok=True)
    worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
    _fh = (OUT / f"{worker}_{os.getpid()}.jsonl").open("a", encoding="utf-8")
    sys.addaudithook(_hook)


def pytest_runtest_setup(item):
    _current["test"] = _current["last"] = item.nodeid.split("@")[0]


def pytest_runtest_logfinish(nodeid, location):
    _current["test"] = None


def listed_modules() -> set[str]:
    text = (REPO / "tests" / "shared_state_modules.txt").read_text(encoding="utf-8")
    return {line.split("#")[0].strip() for line in text.splitlines() if line.split("#")[0].strip()}


def _by_module(out: Path) -> dict[str, dict[str, set]]:
    by_module: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for f in sorted(out.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            module = Path(r["test"].split("::")[0]).stem
            if r["test"].endswith(" (after)"):
                module += " (after its test ended)"
            top = "/".join(r["path"].split("/")[:3])
            by_module[module][r["kind"]].add(top)
    return by_module


def check(out: Path) -> int:
    files = list(out.glob("*.jsonl"))
    if not files:
        print(f"repo_writes check: no trace in {out} (run the suite with -p repo_writes)")
        return 1
    by_module = _by_module(out)
    touching = {m.split(" (after")[0] for m, k in by_module.items() if k["write"] or k["read"]}
    missing = sorted(touching - listed_modules())
    for m in missing:
        k = by_module.get(m) or by_module.get(m + " (after its test ended)")
        print(f"NOT in tests/shared_state_modules.txt: {m} - writes {sorted(k['write'])}, "
              f"reads {sorted(k['read'])}")
    print(f"repo_writes check: {len(touching)} module(s) touch shared repo files, "
          f"{len(missing)} missing from the list")
    return 1 if missing else 0


def report(out: Path) -> int:
    by_module = _by_module(out)
    writers = {m for m, k in by_module.items() if k["write"]}
    print(f"modules writing inside the repo: {len(writers)}")
    for m in sorted(writers):
        print(f"  {m}: writes {sorted(by_module[m]['write'])}")
    readers = {m for m, k in by_module.items() if k["read"] and m not in writers}
    print(f"modules only READING the shared dirs: {len(readers)}")
    for m in sorted(readers):
        print(f"  {m}: reads {sorted(by_module[m]['read'])}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] in ("report", "check"):
        fn = report if sys.argv[1] == "report" else check
        raise SystemExit(fn(Path(sys.argv[2]) if len(sys.argv) > 2 else OUT))
    print(__doc__)

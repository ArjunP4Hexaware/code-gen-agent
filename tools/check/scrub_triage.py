"""Triage the scrub check's NEW hits under the static denylist (2026-12-22) - masked.

    CODEGEN_LEAKGATE_DENYLIST=/tmp/cgs/denylist_local.txt \\
        .venv/bin/python -I tools/check/scrub_triage.py

Per tracked file with a hit outside the LEAK_LEDGER baseline: its hits, the denylist LINE
NUMBERS of its terms (never a term), whether the repo's code / tests / tools name the file
(then it cannot just be deleted), and per term whether tracked src/ config/ tools/check
already spell it (public by AGENTS.md "Client documents"). Read-only.
"""
from __future__ import annotations

import collections
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "src")]

import scrub_check as scrub  # noqa: E402
from codegen.term_hash import term_sha256  # noqa: E402


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True,
                          check=False)


def main() -> int:
    path = os.environ.get("CODEGEN_LEAKGATE_DENYLIST")
    if not path or not Path(path).is_file():
        print("set CODEGEN_LEAKGATE_DENYLIST to the copied list (oauth_login.sh denylist)")
        return 2
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    by_hash = {term_sha256(t.strip()): n for n, t in enumerate(lines, 1)
               if t.strip() and not t.lstrip().startswith("#") and len(t.strip()) >= 4}
    public = {n for n, t in enumerate(lines, 1) if n in by_hash.values()
              and _git("grep", "-q", "-i", "-F", t.strip(), "--", "src", "config",
                       "tools/check").returncode == 0}
    base = {(f, d) for f, _k, d in scrub.read_ledger_baseline()}
    counts = scrub.ledger_hit_counts(scrub.tracked_files(*scrub.LEDGER_ROOTS),
                                     scrub.active_denylist())
    new = collections.defaultdict(dict)
    for (f, _klass, digest), n in counts.items():
        if (f, digest) not in base:
            new[f][by_hash.get(digest, "?")] = n
    print(f"{sum(len(v) for v in new.values())} new (file, term) pairs in {len(new)} files; "
          f"public terms (lines): {sorted(public)}")
    for f in sorted(new, key=lambda x: (x.split('/')[:-1], x)):
        name = Path(f).name
        refs = _git("grep", "-l", "-F", name, "--", "src", "tests", "tools", "scripts",
                    "ui/backend", "config").stdout.split()
        terms = ", ".join(f"{n}{'*' if n in public else ''}x{c}"
                          for n, c in sorted(new[f].items(), key=lambda kv: str(kv[0])))
        print(f"{f} | {Path(f).suffix or '-'} | refs {len(refs)} | {terms}")
    print("(* = public term; nxc = denylist line n, c occurrences)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

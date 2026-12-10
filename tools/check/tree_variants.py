"""Which code tree does a deployed copy run? (the unified agent's src_tree, 2026-12-09).

An App deployed without .git reports `src_tree <12 hex>` in /api/health
(codegen.build_info.src_tree_hash). `git rev-parse <ref>:src` names a committed tree; when
no commit matches, a copy step may have altered a file. This rebuilds <ref>'s src/ in a
temp dir and hashes the usual copy-step variants of each named file (no .py extension = a
Workspace notebook object, missing, a notebook header prepended; CRLF is no variant -
src_tree_hash reads blobs with line endings normalised). Repo code only.

    .venv/bin/python -I tools/check/tree_variants.py <hash12> <ref> [src/<file> ...]
    .venv/bin/python -I tools/check/tree_variants.py <hash12> --scan [n]   # last n src commits

The default file is src/codegen/emit/notebook_files.py (post243's case)."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from codegen.build_info import src_tree_hash  # noqa: E402
from codegen.emit.notebook_files import DATABRICKS_HEADER  # noqa: E402

DEFAULT_FILE = "src/codegen/emit/notebook_files.py"
HEADER = DATABRICKS_HEADER + "\n"   # never the literal line (post243)


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True,
                          check=True).stdout


def checkout(ref: str, into: Path) -> Path:
    tar = subprocess.run(["git", "-C", str(REPO), "archive", ref, "src"], capture_output=True,
                         check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(into)], input=tar, check=True)
    return into / "src"


def scan(target: str, n: int) -> int:
    hits = 0
    for line in git("log", "--format=%h %s", f"-n{n}", "--", "src").splitlines():
        sha = line.split()[0]
        tree = git("rev-parse", f"{sha}:src").strip()[:12]
        if tree == target:
            print(f"MATCH {line[:100]}")
            hits += 1
    print(f"{hits} of the last {n} src commits match {target}")
    return 0 if hits else 1


def variants(target: str, ref: str, files: list[str]) -> int:
    found = False
    with tempfile.TemporaryDirectory() as tmp:
        src = checkout(ref, Path(tmp))

        def report(label: str) -> None:
            nonlocal found
            tree = src_tree_hash(src)[:12]
            found |= tree == target
            print(f"{label:64} {tree} {'<== MATCH' if tree == target else ''}")

        report(f"{ref} as committed")
        for rel in files:
            path = src.parent / rel
            text = path.read_text(encoding="utf-8")
            path.rename(path.with_suffix(""))
            report(f"{rel}: no .py (a notebook object)")
            path.with_suffix("").unlink()
            report(f"{rel}: missing")
            path.write_text(HEADER + text, encoding="utf-8")
            report(f"{rel}: notebook header prepended")
            path.write_text(text, encoding="utf-8")
        report("restored (sanity: = committed)")
    return 0 if found else 1


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    target = argv[0][:12]
    if argv[1] == "--scan":
        return scan(target, int(argv[2]) if len(argv) > 2 else 60)
    return variants(target, argv[1], argv[2:] or [DEFAULT_FILE])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

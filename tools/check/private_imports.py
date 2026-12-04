"""List private names (`_x`) one codegen module imports from another - the D4(c) inventory
(2026-12-04: 87 in src/ at the start). Names only - no document text.

    .venv/bin/python tools/check/private_imports.py [--all] [--collisions]

--all also scans ui/ tests/ tools/ scripts/; --collisions prints, per name, whether its
public spelling (no underscore) already appears as a word in a file that would be renamed.
"""
from __future__ import annotations

import ast
import collections
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"


def module_of(path: Path) -> str | None:
    try:
        rel = path.relative_to(SRC)
    except ValueError:
        return None
    parts = list(rel.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def file_of(module: str) -> Path:
    base = SRC.joinpath(*module.split("."))
    return base / "__init__.py" if base.is_dir() else base.with_suffix(".py")


def scan(roots: list[Path]) -> dict[tuple[str, str], set[Path]]:
    """(defining module, private name) -> files importing it."""
    found: dict[tuple[str, str], set[Path]] = collections.defaultdict(set)
    for root in roots:
        for f in root.rglob("*.py"):
            if "node_modules" in f.parts or ".venv" in str(f):
                continue
            try:
                tree = ast.parse(f.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for node in ast.walk(tree):
                if (isinstance(node, ast.ImportFrom) and node.module
                        and node.module.split(".")[0] == "codegen" and node.level == 0):
                    for a in node.names:
                        if (a.name.startswith("_") and not a.name.startswith("__")
                                and module_of(f) != node.module):
                            found[(node.module, a.name)].add(f)
    return found


def main(argv: list[str]) -> None:
    roots = [SRC]
    if "--all" in argv:
        roots += [REPO / d for d in ("ui", "tests", "tools", "scripts") if (REPO / d).is_dir()]
    found = scan(roots)
    print(f"{sum(len(v) for v in found.values())} import(s) of {len(found)} private name(s)")
    for (mod, name), files in sorted(found.items()):
        line = f"{mod}.{name}: {len(files)} file(s)"
        if "--collisions" in argv:
            public = name.lstrip("_")
            pat = re.compile(rf"(?<![\w.]){re.escape(public)}\b")
            hits = [p for p in {file_of(mod), *files}
                    if p.is_file() and pat.search(p.read_text(encoding="utf-8"))]
            if hits:
                line += f"  COLLIDES in {len(hits)} file(s)"
        print(line)


if __name__ == "__main__":
    main(sys.argv[1:])

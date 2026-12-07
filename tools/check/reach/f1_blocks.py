"""Reach of post235 over a folder of FRD .docx files (counts only, no client words).

Per document: the F1 feed count before (a feed at every repeated section) and after
(``_f1_feed_groups``: a run with no ``feed_identity_sections`` section joins its
neighbour), whether an Object Name cell is a list of numbered items, and whether a
format cell starts with a dot (".csv"). First used 2026-12-07 (a tester's one-block,
two-file FRD). Documents are numbered in sorted order; names are never printed.

    .venv/bin/python -I tools/check/reach/f1_blocks.py <dir with .docx files, searched recursively>
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))

from codegen.config import load_config  # noqa: E402
from codegen.extract import frd_docx as fd  # noqa: E402

config = load_config(REPO / "config" / "config.yaml")
frd = config.extractor.frd
docs = sorted(Path(sys.argv[1]).rglob("*.docx"))
tot: dict[str, int] = {}


def add(key: str) -> None:
    tot[key] = tot.get(key, 0) + 1


for n, path in enumerate(docs, start=1):
    try:
        content = fd.read_docx(path, prose_ok=True)
        profile = fd.discover_frd(content, frd)
    except Exception as exc:  # noqa: BLE001 - a reach scan reports, never stops
        print(f"doc {n}: unreadable ({type(exc).__name__})")
        add("unreadable")
        continue
    sections = [(s.table, s.section) for s in profile.sections]
    old, seen = -1, set()
    for _t, section in sections:
        if section in seen or old < 0:
            old, seen = old + 1, set()
        seen.add(section)
    before = old + 1 if sections else 0
    numbered = sum(
        1 for k, src in profile.fields.items()
        if k.endswith(".feed_name") and src.value_col is not None
        and fd._numbered_items(content.tables[src.table][src.row][src.value_col]) is not None)
    dotted = sum(
        1 for k, src in profile.fields.items()
        if k.endswith(".file_format") and src.value_col is not None
        and content.tables[src.table][src.row][src.value_col].strip().startswith("."))
    after = profile.feed_count if profile.family == "F1" else before
    print(f"doc {n}: family {profile.family}, F1 feeds before {before} after {after}, "
          f"numbered Object Name cells {numbered}, dotted format cells {dotted}")
    add(f"family {profile.family}")
    if profile.family == "F1" and before != after:
        add("F1 feed count changed")
    if numbered:
        add("numbered Object Name")
    if dotted:
        add("dotted format")
print("documents:", len(docs), "|", ", ".join(f"{k}: {v}" for k, v in sorted(tot.items())))

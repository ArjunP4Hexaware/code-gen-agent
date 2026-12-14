"""READER_GENERALIZATION Phase 2 on the real pairs: for each pair the pair check ran, the
shadow resolver's values (`codegen.shadow`, from the pair's FRD read in place) against the
FRD contract today's reader wrote (the harness work dir), per field: equal / both_none /
differ / old_only / shadow_only / conflict / unbound. An `old_only` is split by where
today's value came from: an FRD cell (`field_provenance`, by its source: synonyms / model /
user / cache) or not the FRD (another document, an answer). Prints field names, kinds and
counts only, every line through tools/check/mask.py.

    python -I tools/check/reach/shadow_diff.py <pairs dir> <work dir> [--pairs 1,2]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO / "src"), str(REPO / "tools" / "check"), str(REPO / "scripts")]

from mask import mask_line  # noqa: E402

from codegen import shadow  # noqa: E402


def classify(contract: dict, values: list[shadow.ShadowValue], config) -> list[tuple[str, str]]:
    """(field, kind) per (feed, field); an old_only gets its value's origin appended."""
    feeds = contract.get("feeds") or []
    provenance = contract.get("field_provenance") or {}
    out = []
    for v in values:
        old = feeds[v.feed].get(v.field) if v.feed < len(feeds) else None
        kind = shadow.compare(old, v, config)
        if kind == "old_only":
            cell = provenance.get(f"feeds[{v.feed}].{v.field}")
            kind += f":frd_{cell.get('source')}" if isinstance(cell, dict) else ":not_frd"
        out.append((v.field, kind))
    return out


def main(argv: list[str] | None = None) -> int:
    from container_harness import discover

    from codegen.config import load_config

    ap = argparse.ArgumentParser()
    ap.add_argument("pairs_dir", type=Path)
    ap.add_argument("work_dir", type=Path)
    ap.add_argument("--pairs", default=None)
    ap.add_argument("--state-dir", type=Path, default=None)
    args = ap.parse_args(argv)
    config = load_config(REPO / "config" / "config.yaml")
    numbers = ([int(n) for n in args.pairs.split(",")] if args.pairs else
               sorted(int(p.name.split("_")[1]) for p in args.pairs_dir.glob("pair_*")))
    by_field: dict[str, Counter] = defaultdict(Counter)
    for n in numbers:
        work = args.work_dir / f"pair_{n:02d}"
        docs = discover(args.pairs_dir / f"pair_{n}", args.state_dir or work)
        frd_c = work / "frd.contract.json"
        frd = docs.get("frd")
        if frd is None or Path(frd).suffix.lower() != ".docx" or not frd_c.is_file():
            print(f"pair {n}\tskipped (no .docx FRD / no FRD contract)")
            continue
        contract = json.loads(frd_c.read_text(encoding="utf-8"))
        kinds = classify(contract, shadow.shadow_frd(Path(frd), contract, config), config)
        mine = Counter(kind for _, kind in kinds)
        for name, kind in kinds:
            by_field[name][kind] += 1
        feeds = len(contract.get("feeds") or [])
        print(f"pair {n}\tfeeds {feeds}\t"
              + mask_line(" ".join(f"{k}={c}" for k, c in sorted(mine.items()))))
    print("field\t" + "\t".join(shadow.KINDS) + "\tother")
    for name in sorted(by_field):
        c = by_field[name]
        plain = [str(c.get(k, 0)) for k in shadow.KINDS]
        other = " ".join(f"{k}={v}" for k, v in sorted(c.items()) if k not in shadow.KINDS)
        print(mask_line(f"{name}\t" + "\t".join(plain) + f"\t{other}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

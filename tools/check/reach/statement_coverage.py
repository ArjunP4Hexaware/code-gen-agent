"""READER_GENERALIZATION Phase 1 on the real pairs: for each pair the pair check ran, the
statements of its FRD + STTM (read in place) against the contracts today's reader wrote
(the harness work dir), summed per contract field. Prints field paths and counts only,
every line through tools/check/mask.py (a dict key in a path can be a sheet name).

    python -I tools/check/reach/statement_coverage.py <pairs dir> <work dir> [--pairs 1,2]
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

import statements as tool  # noqa: E402
from container_harness import discover  # noqa: E402
from mask import mask_line  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs_dir", type=Path)
    ap.add_argument("work_dir", type=Path)
    ap.add_argument("--pairs", default=None)
    ap.add_argument("--state-dir", type=Path, default=None)
    args = ap.parse_args(argv)
    numbers = ([int(n) for n in args.pairs.split(",")] if args.pairs else
               sorted(int(p.name.split("_")[1]) for p in args.pairs_dir.glob("pair_*")))
    by_field: dict[str, Counter] = defaultdict(Counter)
    for n in numbers:
        work = args.work_dir / f"pair_{n:02d}"
        docs = discover(args.pairs_dir / f"pair_{n}", args.state_dir or work)
        frd_c, sttm_c = work / "frd.contract.json", work / "sttm.contract.json"
        if docs["sttm"] is None or not frd_c.is_file():
            print(f"pair_{n:02d}\tskipped (no STTM / no FRD contract)")
            continue
        statements = tool.statements_of(Path(docs["sttm"]))
        if docs["frd"] is not None and Path(docs["frd"]).suffix.lower() == ".docx":
            statements += tool.statements_of(Path(docs["frd"]))
        values = []
        for name, contract in (("frd", frd_c), ("sttm", sttm_c)):
            if contract.is_file():
                data = json.loads(contract.read_text(encoding="utf-8"))
                values += [(f"{name}:{f}", v) for f, v in tool.flatten(data)]
        cov = tool.coverage(statements, values)
        total = Counter()
        for field, c in cov.items():
            by_field[field].update(c)
            total.update(c)
        print(mask_line(tool._row(f"pair_{n:02d}", total, sum(total.values()) or 1)))
    print("\t".join(["field", *tool.COLUMNS, "covered"]))
    for line in tool.report(by_field):
        print(mask_line(line))
    return 0


if __name__ == "__main__":
    sys.exit(main())

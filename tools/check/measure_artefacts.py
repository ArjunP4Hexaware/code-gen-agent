"""The efficiency sheet's measured numbers from a pair-check run (counts only, no client
words): per pair the outcome and run time, and over the combined artefact sets the DDL
tables / columns / lines, the DDL test cases and the IIG cells filled (raw: non-empty
cells of the data rows over header columns, every sheet). First used 2026-12-07 for the
sheet's "Measured 2026-12-07" tab (the 2026-11-05 tab counted the same things on post176).

    .venv/bin/python -I tools/check/measure_artefacts.py /tmp/t/pairs/out_new /tmp/t/pairs/work_new
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl

out_dir, work_dir = Path(sys.argv[1]), Path(sys.argv[2])
report = next(p for p in sorted(out_dir.glob("run_*/run_*.json"))
              if not p.name.endswith((".stub.json",)))
pairs = json.loads(report.read_text(encoding="utf-8"))["pairs"]
times = [p["runtime_sec"] for p in pairs if p.get("runtime_sec") is not None]
print(f"pairs: {len(pairs)}; outcomes: {dict(Counter(p['outcome'] for p in pairs))}")
if times:
    s = sorted(times)
    print(f"run time per pair: {s[0]:.1f} to {s[-1]:.1f} s, median {s[len(s) // 2]:.1f} s")

CREATE = re.compile(r"^\s*CREATE TABLE", re.IGNORECASE)
COLUMN = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_]*\s+[A-Za-z]")
tot = Counter()
per_pair_fill = []
for pair in sorted(work_dir.glob("pair_*")):
    combined = pair / "out" / "combined"
    ddls = sorted(combined.glob("*_DDL.txt"))
    if not ddls:
        continue
    tot["pairs with a full set"] += 1
    for ddl in ddls:
        lines = ddl.read_text(encoding="utf-8").splitlines()
        tot["ddl lines"] += len(lines)
        inside = False
        for line in lines:
            if CREATE.match(line):
                tot["ddl tables"] += 1
                inside = True
            elif inside and line.strip().startswith(")"):
                inside = False
            elif inside and COLUMN.match(line):
                tot["ddl columns"] += 1
    for cases in combined.glob("*_DDL_TestCases.txt"):
        tot["ddl test cases"] += sum(1 for line in cases.read_text(encoding="utf-8").splitlines()
                                     if line.startswith("--   Check:"))
    filled = cells = 0
    for iig in combined.glob("*_IIG.xlsx"):
        if iig.name.endswith("_REVIEW.xlsx"):
            continue
        wb = openpyxl.load_workbook(iig, read_only=True)
        for ws in wb.worksheets:
            rows = list(ws.iter_rows(values_only=True))
            if len(rows) < 2:
                continue
            width = sum(1 for h in rows[0] if h not in (None, ""))
            for row in rows[1:]:
                values = list(row[:width])
                if not any(v not in (None, "") for v in values):
                    continue
                cells += width
                filled += sum(1 for v in values if v not in (None, ""))
    tot["iig cells"] += cells
    tot["iig filled"] += filled
    if cells:
        per_pair_fill.append(filled / cells)
print(", ".join(f"{k}: {v:,}" for k, v in tot.items()))
if tot["iig cells"]:
    print(f"IIG filled raw: {tot['iig filled']:,} of {tot['iig cells']:,} = "
          f"{100 * tot['iig filled'] / tot['iig cells']:.0f}% "
          f"({100 * min(per_pair_fill):.0f}% to {100 * max(per_pair_fill):.0f}% per pair)")

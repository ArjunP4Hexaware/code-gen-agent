"""Which IIG columns / DDL line shapes differ between base and a mutation for one pair.
usage: coldiff.py <rob dir> <mutation> <pair>   (template column names + masked shapes only)"""
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl

R, m, pair = Path(sys.argv[1]), sys.argv[2], sys.argv[3]


def combined(side, suffix):
    hits = [f for f in (R / f"work_{side}" / pair).rglob(f"*{suffix}") if "combined" in f.parts]
    return hits[0] if hits else None


def iig_cols(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows or ws.title.startswith("_"):
            continue
        head = rows[0]
        for c, h in enumerate(head):
            out[(ws.title, h)] = Counter(str(r[c]) for r in rows[1:]
                                         if c < len(r) and r[c] not in (None, ""))
    return out


a, b = iig_cols(combined("base", "_IIG.xlsx")), iig_cols(combined(m, "_IIG.xlsx"))
moved = Counter()
for k in set(a) | set(b):
    d = (a.get(k, Counter()) - b.get(k, Counter())) + (b.get(k, Counter()) - a.get(k, Counter()))
    if d:
        moved[k] = sum(d.values())
print(f"{pair} {m}: IIG columns that differ (sheet, template column: cells)")
for (s, h), n in sorted(moved.items(), key=lambda x: -x[1])[:15]:
    print(f"   {n:4}  {s[:28]:28} {h}")


def mask(line):
    return re.sub(r"'[^']*'", "'…'", re.sub(r"\b[A-Za-z_][A-Za-z0-9_]*\b",
                  lambda x: x.group(0) if x.group(0).isupper() and len(x.group(0)) < 12 else "w",
                  line))[:90]


def ddl_lines(side):
    text = combined(side, "_DDL.txt").read_text()
    return Counter(ln for ln in text.splitlines() if not ln.startswith("--"))


da, db = ddl_lines("base"), ddl_lines(m)
print("DDL changed line shapes (old -, new +):")
for sign, d in (("-", da - db), ("+", db - da)):
    for shape, n in Counter(mask(ln) for ln in d.elements()).most_common(5):
        print(f"   {sign} {n:3}  {shape}")

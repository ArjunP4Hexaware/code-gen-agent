"""Compare every mutation's harness run with the baseline (counts only, no cell text).

usage: compare.py <rob dir> <mutation> [<mutation> ...]
"""
import json
import sys
from collections import Counter
from pathlib import Path

import openpyxl

R = Path(sys.argv[1])
muts = sys.argv[2:]


def outcomes(m):
    rep = json.loads((R / f"out_{m}" / f"rob_{m}" / f"rob_{m}.json").read_text())
    runs = rep["pairs"]
    return {r["pair"]: (r["outcome"], len([k for s in r["stages"].values()
                                            for k in (s.get("keys") or [])]))
            for r in runs}


def artefacts(m):
    """pair -> {kind/relative name: payload} for combined IIG / DDL."""
    out = {}
    for pair in sorted((R / f"work_{m}").glob("pair_*")):
        files = {}
        for f in pair.rglob("*"):
            if not f.is_file():
                continue
            rel = str(f.relative_to(pair))
            if "/combined/" not in "/" + rel:
                continue
            if f.name.endswith("_IIG.xlsx"):
                wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
                cells = {}
                for ws in wb.worksheets:
                    if ws.title.startswith("_") or ws.title.upper().startswith(("README", "PROV")):
                        continue
                    for r, row in enumerate(ws.iter_rows(values_only=True), 1):
                        for c, v in enumerate(row, 1):
                            if v not in (None, ""):
                                cells[(ws.title, r, c)] = v
                files["IIG"] = cells
            elif f.name.endswith("_DDL.txt"):
                files["DDL"] = [ln for ln in f.read_text(errors="replace").splitlines()
                                if not ln.lstrip().startswith("--") and ln.strip()]
        out[pair.name] = files
    return out


base_o, base_a = outcomes("base"), artefacts("base")
print(f"baseline outcomes: {dict(Counter(o for o, _ in base_o.values()))}")
for m in muts:
    try:
        mo, ma = outcomes(m), artefacts(m)
    except FileNotFoundError as e:
        print(f"\n## {m}: NO REPORT ({type(e).__name__})")
        continue
    moved, same_out, diff_vals, keys_moved = [], 0, Counter(), 0
    for pair, (o, k) in sorted(base_o.items()):
        mo_o, mo_k = mo.get(pair, ("MISSING", 0))
        if mo_o != o:
            moved.append(f"{pair} {o}->{mo_o}")
            continue
        same_out += 1
        if mo_k != k:
            keys_moved += 1
        b, a = base_a.get(pair, {}), ma.get(pair, {})
        if "IIG" in b or "IIG" in a:
            bi, ai = b.get("IIG", {}), a.get("IIG", {})
            bv, av = Counter(map(str, bi.values())), Counter(map(str, ai.values()))
            n = sum(((bv - av) + (av - bv)).values())
            if n:
                diff_vals[f"{pair} IIG values"] = n
        if b.get("DDL") != a.get("DDL"):
            bd, ad = Counter(b.get("DDL") or []), Counter(a.get("DDL") or [])
            diff_vals[f"{pair} DDL lines"] = sum(((bd - ad) + (ad - bd)).values())
    print(f"\n## {m}: outcome same {same_out}/{len(base_o)}; open-question count moved on "
          f"{keys_moved}")
    for line in moved:
        print(f"   OUTCOME  {line}")
    for k, n in sorted(diff_vals.items()):
        print(f"   VALUES   {k}: {n}")

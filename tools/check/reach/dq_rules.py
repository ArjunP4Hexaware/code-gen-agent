"""Reach of the DQ-rule codeflow over a harness run (counts only, no client words).

What it counts per pair: required fields (with no standard column / outside the Detail
segment), NullCheckRule and MandatoryColumnCheckRule rows, their column overlap, open
error codes, ADLS MANDATORY_FIELD_LIST set / blank. First used 2026-12-01 (both rules'
bug ranking). Input: the work dir of a mock harness run, e.g. the robustness baseline:

    tools/check/robustness/run.sh one base
    .venv/bin/python -I tools/check/reach/dq_rules.py /tmp/t/rob/work_base

A new reach question = a new script beside this one (same rules: counts, pair numbers and
repo vocabulary only; anything else through tools/check/mask.py)."""
import json
import sys
from pathlib import Path

import openpyxl


def sheet_rows(ws):
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    header = [str(h or "").strip() for h in rows[0]]
    return [dict(zip(header, r, strict=False)) for r in rows[1:]
            if any(c not in (None, "") for c in r)]


def split(v):
    return [c.strip() for c in str(v or "").split(",") if c.strip()]


work = Path(sys.argv[1])
tot = {}


def add(k, n=1):
    tot[k] = tot.get(k, 0) + n


for pair in sorted(p for p in work.iterdir() if p.is_dir()):
    pid = pair.name[-2:] if pair.name[-2:].isdigit() else "?"
    for sttm in pair.rglob("sttm.contract.json"):
        d = json.loads(sttm.read_text())
        req_no_std = req_nondetail = req = 0
        for feed in d["feeds"]:
            req_cols = set(feed["load_rules"]["not_null_columns"])
            for f in feed["fields"]:
                if f["source_column"] in req_cols or f.get("mandatory"):
                    req += 1
                    if not f.get("standard_column"):
                        req_no_std += 1
                    if (f.get("record_segment") or "Detail") != "Detail":
                        req_nondetail += 1
        print(f"pair {pid}: required fields {req}, with no standard column {req_no_std}, "
              f"outside the Detail segment {req_nondetail}")
        add("pairs with required w/o standard column", int(req_no_std > 0))
        add("pairs with required outside Detail", int(req_nondetail > 0))
    for x in pair.rglob("*.xlsx"):
        try:
            wb = openpyxl.load_workbook(x, read_only=True, data_only=True)
        except Exception:
            continue
        if "DATA_QUALITY_RULES" not in wb.sheetnames or "review" in x.name.lower():
            continue
        dq = sheet_rows(wb["DATA_QUALITY_RULES"])
        def cls(r):
            return str(r.get("RULE_CLASS") or r.get("RULE_NAME") or "")
        null = [r for r in dq if "NullCheckRule" in cls(r)]
        mand = [r for r in dq if "MandatoryColumnCheckRule" in cls(r)]
        null_cols = {c.upper() for r in null for c in split(r.get("SOURCE_COLUMN"))}
        mand_cols = {c.upper() for r in mand for c in split(r.get("SOURCE_COLUMN"))}
        open_code = sum(1 for r in mand if not str(r.get("INPUT_PARAM") or "").strip())
        adls = [s for s in wb.sheetnames if s.startswith("ADLS")]
        mfl_blank = mfl_set = 0
        for s in adls:
            for r in sheet_rows(wb[s]):
                if "MANDATORY_FIELD_LIST" in r:
                    if str(r["MANDATORY_FIELD_LIST"] or "").strip():
                        mfl_set += 1
                    else:
                        mfl_blank += 1
        both = bool(null and mand)
        print(f"pair {pid} IIG: NullCheck rows {len(null)}, Mandatory rows {len(mand)} "
              f"(open code {open_code}), both {both}, column-name overlap "
              f"{len(null_cols & mand_cols)}, null-only cols {len(null_cols - mand_cols)}; "
              f"ADLS list set {mfl_set} / blank {mfl_blank}")
        add("IIGs with both rules", int(both))
        add("IIGs with mandatory rule", int(bool(mand)))
        add("mandatory rows open code", open_code)
        add("IIGs list blank and no mandatory and no null",
            int(mfl_blank > 0 and not mand and not null))
print("TOTALS", json.dumps(tot))

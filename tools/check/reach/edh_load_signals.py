"""What an EDH / BSL STTM folder states for its LOAD (SCD type, keys, joins) - COUNTS ONLY.

GOLD_STTM_SHAPE §7 asks how the gold load works (SCD2 / SK / MERGE keys / join type). This
counts, over every mapping sheet the STTM-only reader finds (codegen.layouts.edh_sttm), what
the workbooks themselves state for it, so only what they leave open is asked:

    cd /tmp && PYTHONPATH=<repo>/src <venv>/bin/python \
        <repo>/tools/check/reach/edh_load_signals.py --config <repo>/config/config.yaml <dir>

Printed: counts and the repo's own vocabulary only - every cell value goes through
tools/check/mask.py (``mask_line``); numbers in values are folded to 9.
"""

from __future__ import annotations

import argparse
import collections
import io
import re
import sys
from pathlib import Path

from openpyxl import load_workbook

from codegen.config import load_config
from codegen.layouts.edh_sttm import _layout

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mask import mask_line  # noqa: E402

JOIN = {
    "join (any)": r"\bjoin\b", "left join": r"\bleft\s+(outer\s+)?join\b",
    "inner join": r"\binner\s+join\b", "right join": r"\bright\s+(outer\s+)?join\b",
    "full join": r"\bfull\s+(outer\s+)?join\b", "where / filter": r"\bwhere\b|\bfilter",
    "coalesce": r"\bcoalesce\b", "union": r"\bunion\b", "case": r"\bcase\b",
}
COLS = {"sk (name ends _sk / sk)": r"(_|^)sk$|_sk_|skey$", "effective / start date":
        r"eff|start_?d|begin", "end date": r"end_?d|expir|thru", "current / active flag":
        r"curr|active|is_?latest", "hash / checksum": r"hash|checksum|md5|sha"}


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def _cell(row: tuple, i: int | None) -> str:
    return _t(row[i]) if i is not None and i < len(row) else ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("folder")
    args = ap.parse_args()
    cfg = load_config(Path(args.config)).edh_sttm
    c: collections.Counter = collections.Counter()
    scd_vals: collections.Counter = collections.Counter()
    notes_hdr: collections.Counter = collections.Counter()
    col_types: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    joins: collections.Counter = collections.Counter()
    for path in sorted(Path(args.folder).glob("*.xlsx")):
        wb = load_workbook(io.BytesIO(path.read_bytes()), read_only=True, data_only=True)
        for ws in wb.worksheets:
            rows = list(ws.iter_rows(values_only=True))
            lay = _layout(rows, cfg)
            if lay is None:
                continue
            c["mapping sheets"] += 1
            hdr = [_t(v) for v in rows[lay.header_row - 1]]
            scd = [i for i, h in enumerate(hdr) if re.search(r"scd|type\s*2", h, re.I)]
            if scd:
                c["sheets with an SCD column"] += 1
            for h in hdr:
                if re.search(r"\btype\s*[0-9]\b", h, re.I) and not re.search(r"scd", h, re.I):
                    notes_hdr[mask_line(re.sub(r"\d", "9", h)) + "  (digit: "
                              + re.search(r"type\s*([0-9])", h, re.I).group(1) + ")"] += 1
            tc, dt = lay.cols.get("target_column"), lay.cols.get("data_type")
            crit, srct = lay.cols.get("criteria"), lay.cols.get("source_table")
            for r in rows[lay.header_row:]:
                def cell(i, r=r):
                    return _cell(r, i)
                name = cell(tc)
                if not name:
                    continue
                c["target rows"] += 1
                for i in scd:
                    if cell(i):
                        scd_vals[mask_line(re.sub(r"\d", "9", cell(i)))[:40]] += 1
                for label, pat in COLS.items():
                    if re.search(pat, name, re.I):
                        col_types[label][(cell(dt) or "(blank)").upper()[:20]] += 1
                text = cell(crit)
                if text:
                    c["rows with a criteria cell"] += 1
                    for label, pat in JOIN.items():
                        if re.search(pat, text, re.I):
                            joins[label] += 1
                if re.search(r"no\s*mapping", cell(srct) + " " + text, re.I):
                    c["'No mapping' rows"] += 1
    for k, v in c.items():
        print(f"{k}: {v}")
    print("SCD column values (masked, digits as 9):",
          dict(scd_vals.most_common(12)))
    print("Notes headers naming a type (masked):", dict(notes_hdr))
    for label, types in col_types.items():
        print(f"columns named like {label}: {sum(types.values())}, types {dict(types)}")
    print("criteria cells mentioning:", dict(joins))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

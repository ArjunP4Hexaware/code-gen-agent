"""How much of a gold LOAD the STTM states, per target table - COUNTS ONLY.

Before a deterministic load is built (fill what the STTM states, leave the rest blank and
flagged), this measures over a folder of EDH / BSL STTMs, per target table read by
codegen.layouts.edh_sttm: how many source tables feed it (one = a straight SELECT; several
= a join or a union whose condition only the criteria text can state), how many columns
map one source column directly, say "No mapping", or have no source, and how many rows
carry a criteria cell. Nothing from a workbook is printed:

    cd /tmp && PYTHONPATH=<repo>/src <venv>/bin/python \\
        <repo>/tools/check/reach/edh_load_reach.py --config <repo>/config/config.yaml <dir>

``--draft`` (post268) also renders codegen.emit.edh_load per workbook and prints what the
draft writes: columns by kind, tables, straight SELECTs, OPEN markers, any ``--`` line
ending in ``;`` (the draft's own, must be 0) and source cells that are a bare NA / N/A
(read as no source).
"""

from __future__ import annotations

import argparse
import collections
import io
import re
from pathlib import Path

from openpyxl import load_workbook

from codegen.config import load_config
from codegen.layouts.edh_sttm import _tables

NO_MAPPING = re.compile(r"no\s*mapping|not\s*mapped|n/?a$", re.I)


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def _bucket(n: int) -> str:
    return "0" if n == 0 else "1" if n == 1 else "2" if n == 2 else "3-5" if n <= 5 else "6+"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("folder")
    ap.add_argument("--draft", action="store_true")
    args = ap.parse_args()
    cfg = load_config(Path(args.config)).edh_sttm
    if args.draft:
        _draft(cfg, load_config(Path(args.config)).extractor.blank_words, Path(args.folder))
    sources_per_table: collections.Counter = collections.Counter()
    c: collections.Counter = collections.Counter()
    qualified: collections.Counter = collections.Counter()
    straight = 0
    for path in sorted(Path(args.folder).glob("*.xlsx")):
        wb = load_workbook(io.BytesIO(path.read_bytes()), read_only=True, data_only=True)
        for table in _tables(wb, cfg):
            c["tables"] += 1
            srcs = set()
            cols: dict[str, list[dict]] = collections.defaultdict(list)
            crit_rows = 0
            for _r, cells in table.rows:
                cols[_t(cells.get("target_column")).lower()].append(cells)
                st = _t(cells.get("source_table"))
                if st and not NO_MAPPING.search(st):
                    srcs.add(st.lower())
                    qualified[f"{st.count('.') + 1}-part"] += 1
                if _t(cells.get("criteria")):
                    crit_rows += 1
            sources_per_table[_bucket(len(srcs))] += 1
            for rows in cols.values():
                c["columns"] += 1
                both = [_t(r.get("source_table")) + " " + _t(r.get("source_column")) for r in rows]
                stated = [r for r, text in zip(rows, both, strict=True)
                          if _t(r.get("source_table")) and _t(r.get("source_column"))
                          and not NO_MAPPING.search(text)]
                if any(NO_MAPPING.search(text) for text in both):
                    c["columns: 'No mapping'"] += 1
                elif not stated:
                    c["columns: no source stated"] += 1
                elif len({(_t(r["source_table"]).lower(), _t(r["source_column"]).lower())
                          for r in stated}) == 1:
                    c["columns: one source column"] += 1
                else:
                    c["columns: several source columns (one per source table)"] += 1
            c["rows with a criteria cell"] += crit_rows
            if len(srcs) == 1 and crit_rows == 0:
                straight += 1
    for k, v in c.items():
        print(f"{k}: {v}")
    print("tables by number of source tables:",
          {k: sources_per_table[k] for k in ("0", "1", "2", "3-5", "6+")})
    print("tables with ONE source table and no criteria (a straight SELECT):", straight)
    print("source-table cells by name parts:", dict(qualified))
    return 0


def _draft(cfg, blank_words, folder: Path) -> None:
    from codegen.emit.edh_load import KINDS, render_load
    from codegen.layouts.edh_sttm import EdhSttmReadError, read_workbook

    c: collections.Counter = collections.Counter()
    for path in sorted(folder.glob("*.xlsx")):
        try:
            read = read_workbook(path, cfg)
        except EdhSttmReadError:
            c["workbooks not read"] += 1
            continue
        load = render_load(read, cfg.load, workbook="w.xlsx", sha256="0",
                           blank_words=blank_words)
        for kind in KINDS:
            c[f"draft columns: {kind}"] += load.columns.get(kind, 0)
        c["draft tables"] += load.tables
        c["draft straight SELECTs"] += load.straight
        c["draft OPEN markers"] += load.open_lines
        # a quoted criteria line ("--   ...") may end in ; - harmless in a comment; the
        # draft's own lines never may (the statement terminator inside a comment)
        c["draft own -- lines ending in ;"] += sum(
            1 for ln in load.text.splitlines()
            if ln.startswith("--") and not ln.startswith("--   ") and ln.endswith(";"))
        for table in read.tables:
            for _r, cells in table.rows:
                for role in ("source_table", "source_column"):
                    if re.fullmatch(r"n/?a", _t(cells.get(role)), re.I):
                        c[f"bare NA cells: {role}"] += 1
    for k, v in sorted(c.items()):
        print(f"{k}: {v}")


if __name__ == "__main__":
    raise SystemExit(main())

"""Reach of the trailing-role band cut (counts only, no client words).

The 2026-12-03 robustness re-run (s_notes_column): a header added after an STTM's last
band made the reader open a one-column 'rules' band there; the standard band shrank and
a Recycle Flag header that sat as its last column fell out of every band - recycle and
DQ values moved with no flag (pair_02 / pair_15). This scan runs the agent's own
synonym-only discovery (no model) on each workbook and counts, per mapping sheet:

  A trailing_in_band   a recycle_flag / dq_mandatory header placed as a role of a band
                     (the shape at risk when a column is added after it)
  B trailing_unplaced  such a header in the header row that NO band places (lost today)
  C rules_after_target a stage / standard band followed by a 'rules' band

usage: .venv/bin/python -I tools/check/reach/trailing_roles.py <dir with .xlsx>...
(staging uploads: tools/check/staging_repro.sh's App paths; copies in /tmp, deleted after)
"""
import contextlib
import io
import os
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))
os.chdir(REPO)

from codegen.config import load_config  # noqa: E402
from codegen.layout.discover import discover, header_key  # noqa: E402

TRAILING = ("recycle_flag", "dq_mandatory")
DETAIL = os.environ.get("TRAILING_DETAIL") == "1"


def main(dirs):
    cfg = load_config("config/config.yaml")
    ext = cfg.extractor
    roles = ext.discovery.roles
    keys = {}
    for group in roles.values() if isinstance(roles, dict) else []:
        for role, words in (group.items() if isinstance(group, dict) else []):
            if role in TRAILING:
                keys.update({header_key(w): role for w in words})
    totals, per_file = Counter(), []
    files = sorted(p for d in dirs for p in Path(d).rglob("*.xlsx") if not p.name.startswith("~$"))
    for path in files:
        c = Counter()
        try:
            sink = io.StringIO()
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                found = discover(path, ext)
        except Exception as exc:  # noqa: BLE001 - a VDD / unreadable workbook: counted, not named
            totals[f"not read {type(exc).__name__}"] += 1
            continue
        wb = found.workbook
        for sp in found.profile.sheets:
            if sp.kind != "mapping" or sp.header_row is None:
                continue
            c["mapping_sheets"] += 1
            ws = wb[sp.name]
            header = next(ws.iter_rows(min_row=sp.header_row, max_row=sp.header_row,
                                       values_only=True), ())
            placed = {col for b in sp.bands for col in b.roles.values()}
            for col, cell in enumerate(header, 1):
                if keys.get(header_key(cell)) is None:
                    continue
                c["A" if col in placed else "B"] += 1
                if col not in placed and DETAIL:
                    vals = [r[0] for r in ws.iter_rows(min_row=sp.header_row + 1, min_col=col,
                                                       max_col=col, values_only=True)]
                    filled = [str(v).strip() for v in vals if v not in (None, "")]
                    no = {w.lower() for w in ext.discovery.no_values}
                    in_span = any(b.col_start <= col <= b.col_end for b in sp.bands)
                    print(f"    B detail: sheet_index={found.profile.sheets.index(sp)} "
                          f"role={keys[header_key(cell)]} col={col} "
                          f"last_col={ws.max_column} in_band_span={in_span} "
                          f"mapping_prefix={sp.name.startswith(ext.mapping_sheet_prefix)} "
                          f"bands={[(b.layer, b.col_start, b.col_end) for b in sp.bands]} "
                          f"nonblank={len(filled)} no_word={sum(v.lower() in no for v in filled)} "
                          f"y_start={sum(v.upper().startswith('Y') for v in filled)}")
            layers = [b.layer for b in sorted(sp.bands, key=lambda b: b.col_start)]
            if any(a in ("stage", "standard") and b == "rules"
                   for a, b in zip(layers, layers[1:], strict=False)):
                c["C"] += 1
        if c["mapping_sheets"]:
            totals["workbooks_with_mapping"] += 1
            pair = next((f"pair {q.name[5:]}" for q in path.parents
                         if re.fullmatch(r"pair_\d+", q.name)), "")
            per_file.append((pair, c))
            for k, v in c.items():
                totals[k] += v
            for k in ("A", "B", "C"):
                if c[k]:
                    totals[f"workbooks {k}"] += 1
    print(f"workbooks scanned: {len(files)}   (A = trailing_in_band, B = trailing_unplaced, "
          "C = rules_after_target)")
    for k in sorted(totals):
        print(f"  {k}: {totals[k]}")
    for i, (pair, c) in enumerate(per_file, 1):
        print(f"  [{i}] {pair} " + " ".join(f"{k}={c[k]}" for k in
              ("mapping_sheets", "A", "B", "C")))


if __name__ == "__main__":
    main(sys.argv[1:])

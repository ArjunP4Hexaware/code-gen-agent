"""One pair's layout step (mock) and its bands per sheet - layer, columns, roles - plus the
unresolved roles. Coordinates and repo vocabulary only; pipe through tools/check/mask.py.
Used 2026-12-04 to trace s_col_on_left (stale index answers) and s_notes_column (the band
cut, post233). usage: layout_bands.py <pair dir> <work dir>   (run by layout_bands.sh)
"""
import contextlib
import io
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [p for p in os.environ.get("PYTHONPATH", "").split(":") if p]
os.chdir(REPO)

from container_harness import discover  # noqa: E402

import codegen.cli as cli  # noqa: E402

pair, work = Path(sys.argv[1]), Path(sys.argv[2])
docs = discover(pair, work / "state")
argv = ["layout", "--workbook", str(docs["sttm"]), "--frd", str(docs["frd"]),
        *(["--vdd", str(docs["vdd"])] if docs["vdd"] else []),
        "--profile-out", str(work / "sttm.layout.json"),
        "--report-unresolved", str(work / "unres.md"),
        "--frd-contract-out", str(work / "frd.json"), "--dry-run",
        *(["--answers", str(docs["answers"])] if docs["answers"] else [])]
sink = io.StringIO()
with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
    try:
        code = cli.main(argv)
    except SystemExit as e:
        code = e.code
print("exit", code)
prof = json.loads((work / "sttm.layout.json").read_text())
print("profile source:", prof.get("source"))
for i, sp in enumerate(prof["sheets"]):
    for b in sp.get("bands", []):
        roles = sorted(b["roles"].items(), key=lambda kv: kv[1])
        print(f"sheets[{i}] kind={sp.get('kind')} hdr={sp.get('header_row')} {b['layer']} "
              f"cols {b['col_start']}-{b['col_end']} roles={roles}")
for u in prof.get("unresolved", []):
    print("unresolved", u.get("layer"), u.get("role"), "|", u.get("reason", "")[:120],
          "| cands", u.get("candidates"))

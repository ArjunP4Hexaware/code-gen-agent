"""Counts-only shape of one FRD + several STTMs (the multi-STTM run, post244/245) - for a
tester's real set before it becomes a Workspace pair. Client documents: nothing is
printed but counts and short hashes (a table / sheet / feed name -> 6 hex of its sha256,
upper-cased, so the same name matches across documents); STTMs by their position only.

    .venv/bin/python -I tools/check/msttm_shape.py <frd.docx> <sttm.xlsx> [<sttm.xlsx> ...]

Read the copies in /tmp and delete them after (AGENTS.md "Client documents")."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from openpyxl import load_workbook  # noqa: E402

TABLE_HEADERS = ("tablename", "targettable", "targettablename")


def h(value) -> str:
    return hashlib.sha256(str(value).strip().upper().encode()).hexdigest()[:6]


def frd_shape(frd: Path) -> set[str]:
    from codegen.config import load_config
    from codegen.extract.frd_docx import extract_frd_contract

    try:
        contract, _ = extract_frd_contract(frd, load_config(REPO / "config" / "config.yaml"),
                                           generated_date="2026-01-01")
    except Exception as exc:  # noqa: BLE001 - say which kind, never the text
        print("FRD read failed:", type(exc).__name__)
        return set()
    named = set()
    print("FRD feeds:", len(contract.feeds))
    for i, feed in enumerate(contract.feeds):
        stage = [h(t) for t in feed.stage_target.tables]
        standard = [h(t) for t in feed.standard_target.tables]
        named.update(stage + standard)
        print(f"  feed[{i}] name#{h(feed.feed_name)} stage#{stage} standard#{standard}")
    return named


def sttm_tables(path: Path) -> tuple[int, list[str], set[str]]:
    """Sheets, their hashes, and every non-blank cell under a table-name header."""
    wb = load_workbook(path, read_only=True, data_only=True)
    tables: set[str] = set()
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(min_row=1, max_row=200, values_only=True))
        for r_i, row in enumerate(rows):
            for c_i, v in enumerate(row or ()):
                if isinstance(v, str) and v.replace(" ", "").lower() in TABLE_HEADERS:
                    for below in rows[r_i + 1:]:
                        if below and c_i < len(below) and isinstance(below[c_i], str) \
                                and below[c_i].strip():
                            tables.add(h(below[c_i]))
    return len(wb.sheetnames), [h(n) for n in wb.sheetnames], tables


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    named = frd_shape(Path(argv[0]))
    seen: set[str] = set()
    for i, p in enumerate(argv[1:], start=1):
        count, sheets, tables = sttm_tables(Path(p))
        seen |= tables
        print(f"STTM {i}: sheets {count} sheet#{sheets} tables#{sorted(tables)} "
              f"(FRD names {len(tables & named)} of them)")
    if named:
        print(f"FRD tables no STTM names: {len(named - seen)} | STTM tables the FRD does not "
              f"name: {len(seen - named)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

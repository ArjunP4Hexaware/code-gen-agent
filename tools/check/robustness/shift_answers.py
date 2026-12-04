"""Shift the column answers of saved answers files by N columns (the s_col_on_left edit).

A pair's answers.yaml may place a role by 1-based column index or column letter; the
s_col_on_left edit inserts a column, so those answers would point one column left and
the check would measure the stale answers file, not the agent (2026-12-04: pair_1's
NEEDS_ANSWERS under s_col_on_left was exactly that - the App re-reads a revised STTM,
its layout cache key holds every header cell's position). Header-text answers are left
as they are. Prints counts only.

usage: shift_answers.py <n> <dir>...   (every answers.yaml under each dir, rewritten in place)
"""
import sys
from pathlib import Path

import yaml
from openpyxl.utils import column_index_from_string, get_column_letter


def shift(value, n):
    if isinstance(value, int) and not isinstance(value, bool):
        return value + n, True
    if isinstance(value, str) and value.isalpha() and value.isupper() and len(value) <= 3:
        return get_column_letter(column_index_from_string(value) + n), True
    return value, False


def main(n: int, dirs: list[str]) -> None:
    files = moved = 0
    for d in dirs:
        for path in Path(d).rglob("answers.yaml"):
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            changed = False
            for entry in data.get("answers") or []:
                if "column" in entry and entry.get("role") != "layer":
                    entry["column"], did = shift(entry["column"], n)
                    moved += did
                    changed |= did
            if changed:
                path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
                                encoding="utf-8")
                files += 1
    print(f"shift_answers: {moved} column answer(s) shifted by {n} in {files} file(s)")


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2:])

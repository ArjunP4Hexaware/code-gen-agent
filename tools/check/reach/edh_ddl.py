"""Reach of the STTM-only DDL (codegen edh-ddl) over a folder of workbooks - COUNTS ONLY.

Run it once per code tree (``PYTHONPATH=<tree>/src``) and compare the two printouts:

    cd /tmp && PYTHONPATH=<tree>/src <venv>/bin/python <repo>/tools/check/reach/edh_ddl.py \
        --config <tree>/config/config.yaml <dir of .xlsx>

(never ``python -I`` here: it ignores PYTHONPATH and both sides run the installed tree;
run from /tmp so neither checkout's cwd shadows the other.)

The run-level catalog / schema questions are answered with SYNTHETIC values (``syn_cat`` /
``syn_sch``) so the per-table questions show; nothing from a workbook is printed - only
workbook counts, tables read / written / held, open questions by ROLE, NOTE flags by kind,
one hash over every DDL + log (equal on two trees = no output moved), and whether the
written DDL passes the CLI's own parse gate (check_ddl_parses). Client files stay where
they are read (a /tmp copy); see AGENTS.md "Client documents".
"""

from __future__ import annotations

import argparse
import collections
import hashlib
from pathlib import Path

from codegen.config import load_config
from codegen.emit.edh_ddl import render
from codegen.gate.ddl_parse import check_ddl_parses
from codegen.layouts.edh_sttm import EdhSttmReadError, read_workbook

SYNTHETIC = {"target_catalog": "syn_cat", "target_schema": "syn_sch"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("folder")
    args = ap.parse_args()
    config = load_config(Path(args.config))
    counts: collections.Counter = collections.Counter()
    roles: collections.Counter = collections.Counter()
    notes: collections.Counter = collections.Counter()
    parse_fail = 0
    digest = hashlib.sha256()
    for path in sorted(Path(args.folder).glob("*.xlsx")):
        counts["workbooks"] += 1
        try:
            read = read_workbook(path, config.edh_sttm, answers=SYNTHETIC)
        except EdhSttmReadError:
            counts["workbooks_not_this_family"] += 1
            continue
        result = render(read, config.edh_sttm.ddl, workbook="w.xlsx",
                        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        version="reach", log_name="w_LOG.md")
        counts["tables_read"] += len(read.contract.feeds)
        counts["tables_written"] += len(result.written)
        counts["tables_held"] += len(result.held)
        for feed in read.contract.feeds:
            counts["columns"] += len(feed.columns)
            for q in feed.questions:
                roles[q.role] += 1
            for flag in feed.flags:
                notes[flag.split(":", 1)[0]] += 1
        digest.update((result.ddl or "").encode("utf-8") + result.log.encode("utf-8"))
        if result.ddl and config.gate.ddl_parse_dialect:
            check = check_ddl_parses(
                [("w_DDL.txt", result.ddl)], config.gate.ddl_parse_dialect,
                expected_tables=[f"{f.target.catalog}.{f.target.schema_name}.{f.target.table}"
                                 for f in result.written])
            parse_fail += not check.passed
    for key in ("workbooks", "workbooks_not_this_family", "tables_read", "tables_written",
                "tables_held", "columns"):
        print(f"{key} {counts[key]}")
    print(f"ddl_parse_failures {parse_fail}")
    print(f"ddl_and_log_sha256 {digest.hexdigest()[:16]} (equal = no output moved)")
    print("questions by role: " + ", ".join(f"{k} {v}" for k, v in sorted(roles.items())))
    print("flags by kind: " + ", ".join(f"{k} {v}" for k, v in sorted(notes.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

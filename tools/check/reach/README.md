# Reach scans

Count how many real pairs a candidate change or bug would touch BEFORE building it
(AGENTS.md: "a generic reader is built only after measuring what it would reach").
Each scan reads the work dir of a mock harness run (the robustness baseline is one:
`tools/check/robustness/run.sh one base`) and prints counts, pair numbers and repo
vocabulary only - anything else goes through `tools/check/mask.py`. Delete the client
copies after (`tools/check/robustness/run.sh cleanup`).

- `dq_rules.py` - the DATA_QUALITY_RULES codeflow (NullCheckRule / MandatoryColumnCheckRule,
  MANDATORY_FIELD_LIST, error codes). 2026-12-01.
- `trailing_roles.py` - recycle / DQ-mandatory headers placed inside a band (the shape a
  column added after them could cut) or placed by no band; reads WORKBOOKS (a pairs dir or
  the staging uploads), not a harness run. `TRAILING_DETAIL=1` prints counts and
  coordinates per unplaced header - read its hits as false alarms first (an answered
  layout or an open band-layer question explains them). 2026-12-04 (post233).
- `statement_coverage.py` - READER_GENERALIZATION Phase 1: every contract value today's
  reader wrote (a harness work dir: `pair_check.sh run` keeps `$RP/work_new`) looked up
  among the statements of the pair's FRD + STTM (`codegen.statements`), summed per
  contract field (exact / labelled / contained / missing), every line masked. 2026-12-10.
- `shadow_diff.py` - READER_GENERALIZATION Phase 2: the shadow resolver (`codegen.shadow`) vs
  today's FRD contract (a harness work dir, as above), per field: equal / both_none / differ /
  old_only (by origin) / shadow_only (does the other document agree) / conflict / unbound;
  `--detail` adds today's label + flags and the shadow's label paths per difference, masked,
  never a value. 2026-12-14 (post254).
- `edh_ddl.py` - the STTM-only DDL (`codegen edh-ddl`) over a folder of workbooks, per code
  tree (`PYTHONPATH=<tree>/src`, never `python -I`, run from /tmp): tables read / written /
  held, questions by role, flags by kind, parse-gate failures - counts only, the run-level
  catalog / schema answered with synthetic values; a hash over every DDL + log shows whether
  output moved. 2026-12-21 (post265; used for post266 too).
- `edh_load_signals.py` - what an EDH / BSL STTM folder states for its LOAD (SCD columns
  and values, Notes headers naming a type, SK / date / flag columns by name with their types,
  join / filter words in the criteria, `No mapping` rows) - counts, masked. GOLD_STTM_SHAPE
  §10. 2026-12-21.

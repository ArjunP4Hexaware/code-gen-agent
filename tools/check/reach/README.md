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
  contract field (exact / labelled / contained / missing), every line masked. 2026-12-11.

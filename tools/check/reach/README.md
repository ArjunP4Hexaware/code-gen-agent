# Reach scans

Count how many real pairs a candidate change or bug would touch BEFORE building it
(AGENTS.md: "a generic reader is built only after measuring what it would reach").
Each scan reads the work dir of a mock harness run (the robustness baseline is one:
`tools/check/robustness/run.sh one base`) and prints counts, pair numbers and repo
vocabulary only - anything else goes through `tools/check/mask.py`. Delete the client
copies after (`tools/check/robustness/run.sh cleanup`).

- `dq_rules.py` - the DATA_QUALITY_RULES codeflow (NullCheckRule / MandatoryColumnCheckRule,
  MANDATORY_FIELD_LIST, error codes). 2026-12-01.

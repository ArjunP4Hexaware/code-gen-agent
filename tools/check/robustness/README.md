# The robustness check

Meaning-preserving edits of every real pair, each run through the container harness
(mock, framework mode) and compared with the unedited baseline - outcomes, IIG values,
DDL lines; counts only. Usage and the edit sets: the header of `run.sh`. Run it ALONE.

- `mutate.py` - the edits (`s_*` STTM, `f_*` FRD). `s_notes_column` writes "Notes" into
  every row of 3+ labels, the band-title row included (a new TITLE, not only a header).
- `shift_answers.py` - `s_col_on_left` shifts a pair's saved column answers (index /
  letter) with the inserted column, so the check measures the agent, not a stale
  answers file (2026-12-04).
- `compare.py`, `errors.py` - outcomes / values vs base; the masked first error.
- `layout_bands.sh` / `.py` - one pair's bands per sheet (layer, columns, roles) base vs edits.
- `diag.py` - which code frame raised (located() / TemplateGapError) for one pair.
- `coldiff.py` - which IIG template columns / DDL line shapes moved for one pair.

Known noise: pair_01 / pair_13 FAIL under every STTM edit (the tool's openpyxl re-save
drops formula results -> post227's FixedWidthStartError); ACTIVE_START_DATE moves when
base and edit ran on different days (it is the run date).

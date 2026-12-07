# Restart here — current state

Where the work is now. Update this file at the end of a session; when a block stops
being current, move it to `docs/CLAUDE_HISTORY.md` (rules still in force go to
`AGENTS.md`, the rules file - `CLAUDE.md` until 2026-11-03). What each version did: `CHANGELOG_ACFC.md`.

## Start here (2026-12-07 - feature = post239; staging = post239 (main 31ceafd); dev STOPPED on post232)

**Who uses the agent: a data engineer, not a BSA** (the CodeGen Data Engineer Agent;
AGENTS.md "Purpose") - write App text, review notes and manuals for that reader.

**First check:** after a reset: `~/bootstrap` (clones `feature/multi-table`), then the
OAuth login (recipe below; a login code expires in minutes - paste the `localhost:8020`
URL back at once). A restored checkout comes back on `main`: read RESTART AFTER the
bootstrap. `git fetch` - `origin/feature/multi-table` = post239 (2026-12-07: post235 = a tester's one-block, two-file
FRD, FAIL -> PASS_WITH_OPEN_INPUTS, on staging (2b7b994, health + smoke green, dev skipped on
Soham's word); post236 = item -13, per-file FRD lines, on staging (66dd48d, health + smoke green); post237 =
config YAML parsed once with libyaml (suites 20 -> 14 min, no output change; staging 60fb3b2); post238 = a document workbook opened once per process, post239 = a sheet's dead rows cut from its XML before the load (pair 3: 142 -> 61 -> 15 s, no output change; both on staging 31ceafd, health + smoke green) + docs. **THREE wip branches wait (2026-12-04 evening, D3 / D4 / D5 - read
"Parked on wip" below FIRST)** (formerly: no wip branches,
no worktrees).
- **staging `codegen-agent-staging` = post239** (31ceafd, 2026-12-07, health + smoke green; dev still post232, stopped). Before: post237 (60fb3b2), post236 (66dd48d), post235 (2b7b994), all 2026-12-07; post233 (795ac72, 2026-12-04). Before that: post232 (`main` = c46686f, 2026-12-02, identical-tree
  merge; health + smoke green). **dev `codegen-agent`:** post232 (9174559, 2026-12-02, health
  + smoke + `ui_run` / `ui_walk` green), STOPPED 2026-12-02 on Soham's word (starting it bills compute - Soham's call too; right after `apps start` the API needs
  ~1 min before `ship.sh` sees it - retry, never route around).
- **Shipped 2026-12-02: post225-post232** - the robustness fixes (post225 MAPPING- helper
  sheets by content, post226 LOB-table headers by the shared key, post227 a fixed-width STTM
  with no starts = that feed FAIL with a clear message, post228 side sheets at their headers'
  columns, post229 the segmented metadata block wherever it starts, post230 the fallback flag
  `segmented_family_fallback:`, post231 segmented headers by the shared key + the flag
  narrowed) and post232 (a typed load strategy read by the one reader; an unreadable one
  asked again - it crashed the run). Each: BUG_FIX_LOG entry (reach, revert).
- **Shipped 2026-12-04: post233** (staging only; dev stopped on post232) - a column between
  two band titles is a rules band (the robustness Notes-column case; pair_06 now reads a
  load-rule column there, no artefact change) + the dialog note that blanks come back.
- **Item -13 DONE in post236 (2026-12-07):** per-file "[n)] <file> - <value>" FRD lines give
  each derived feed its own frequency / load strategy / key statement. The tester's pair is
  Workspace `frd_sttm_pairs/pair_18` (README) and in the default pair check (pairs 1-18).
  post236 is on staging: the tester can re-run (both strategies + the Upsert key now written).
- **Open item -12 (2026-12-02):** the DAB request (-11, the re-ask note, built in post233).
  `tools/check/staging_repro.sh fetch /tmp/t/rp` re-runs a tester's staging case locally.
- **The last session (2026-12-04, CLAUDE_HISTORY §[H38]): the WSR's CodeGen panels + a
  CodeGen Copilot plug-in slide (Workspace), robustness (b) traced to the TOOL, the
  Notes-column cut fixed (post233) + its reach scan, the dialog note, post233 on staging.**
- **The session before (2026-12-03, CLAUDE_HISTORY §[H37]): CodeGen one-slide decks (Workspace
  `presentations/codegen_agent/`, builder `tools/deck/`), Rama's DAB direction (item -12), the
  D1 drift jobs named in the state notes, the robustness re-run (item -10), main merged
  (d2f115e), the model calls listed, repo-private answered (needs Arjun: admin).**
- **2026-12-02: post225-post232 shipped to dev + staging, the browser
  checks, the tester's abandoned staging run traced (post232's crash fixed; the re-ask is by
  design), the DAB request assessed with Genie Code in D1 / A2 / PR** - what it did:
  CHANGELOG_ACFC; why / decisions: CLAUDE_HISTORY §[H36] (before: §[H35], §[H34]).
- **Every shipped version:** both suites green on the pushed tree (2026-12-04 post233: 2904 /
  2537), the pair check alone where output can move. Pairs 1-17 by default: 7
  PASS_WITH_OPEN_INPUTS, 6 NEEDS_ANSWERS, 2 GATE_FAIL, 2 FAIL (unchanged by post226-233).
- **Other workspaces (A2 / PR): Genie Code**, run by Soham there, read-only prompts (the
  2026-12-02 ones: CLAUDE_HISTORY §[H36]); client values it returns go to the STATE
  folder's `codegen-state/notes/`, never git.
- **Browser checks of a deployed App (2026-12-02):** `tools/check/ui_walk.cjs` (read-only: every page, feed and tab, light + dark) and `tools/check/ui_run.cjs` (one UI run of the App's current selection, then Results); `CODEGEN_BEARER` + the Chromium env from "Browser checks" below; pipe through `mask.py`. Dev post231 and post232: run PASS_WITH_OPEN_INPUTS, 0 model calls, walk 18 views clean.
- **The tools (2026-12-01):** `tools/check/mask.py` for EVERY diagnostic over client files
  (AGENTS.md); `tools/check/robustness/run.sh` (prepare / one / all / compare / errors /
  cleanup; `diag.py` names the raising frame, `coldiff.py` the moved columns);
  `tools/check/reach/` (counts-only reach scans; `dq_rules.py`). A check script used twice
  goes there (AGENTS.md).
- **The efficiency sheet** = Workspace `STTM_to_Artefacts_Agent_Delegation (1).xlsx` (the
  first data engineer's estimate as notes, 2026-11-30; hours columns unchanged until
  timed). 2026-12-07: "Built today?" refreshed to post237 + a "Measured 2026-12-07" tab
  (`tools/check/measure_artefacts.py`; backup `..._backup_2026-12-07.xlsx`). The time-savings deck (69 / 49 / 40 h) unchanged until timed hours arrive.
- **Testers' documents** (staging uploads, `/Workspace/Users/<me>/codegen/inputs/
  codegen-agent-staging/uploads`): mock only, /tmp, delete after. pairs 13-17 =
  Workspace `frd_sttm_pairs/pair_13..17`.
- **Tracker:** `tools/tracker/` (update scripts quote client text - chat + /tmp only).
- **Docs out:** the user manual = Workspace `code-gen-agent-documentation.docx`; model
  comparisons = `docs/MODEL_COMPARISON.md`. One-slide decks = Workspace `presentations/codegen_agent/`; the CodeGen Copilot plug-in
  slide = Workspace `CodeGen_Agent_Copilot_Plugin.pptx` (rebuild: `tools/deck/swap_text.py
  <STTM_Agent_Copilot_Plugin.pptx> tools/deck/codegen_copilot_edits.json <out>`); a weekly
  status report's CodeGen panels: `tools/deck/swap_text.py` with an edits file in /tmp;
  rebuild: `tools/deck/build_codegen_onepagers.py <STTM arch pptx> <STTM conn pptx> <out>` (python-pptx
  in a /tmp venv), fit: `tools/deck/mock_render.py` (Carlito from the `fonts-crosextra-carlito` deb). Text Soham pastes: plain paragraphs, his voice;
  his daily update = "MM/DD/YYYY Updates:" (what he did TODAY) + "MM/DD/YYYY Action
  Items:" (what he does on the NEXT WORKING DAY - a Friday's are the Monday's, 2026-12-04)
  lines, no container / VM chatter (2026-12-01); HIS work only - a report he pastes may be a
  colleague's (2026-12-02: Arjun's STTM-agent lines).

**Decisions for Soham (the Friday list, 2026-12-04; /handoff replaces it each Friday).**
Each: what - my recommendation - age. Older than two weeks: re-ask or drop.
- D1 Re-ask Lokesh: the Abbreviation List v28 + standards docs (item 5) - only notebook-mode
  names wait on it; recommend re-ask once, else drop - 21 days.
- D2 Venu's DDL-tests pick (item 0) - recommend option 1 ("Open in Databricks", no rule
  change); re-ask Venu - ~16 days.
- D3 READER_GENERALIZATION phases 0-1 (item 2; no output change) - **YES (2026-12-04)**; Phase 0
  started on `wip/d3-corpus` ("Parked on wip").
- D4 Health review (item 1): (c) private imports -> a public module YES; (d) remove
  `emit/rfc.py` + the `dml:` section YES; (e) the header-key merge LATER (moves matches) -
  **(c) and (d) BUILT 2026-12-04, on `wip/d4c` / `wip/post235`, checks to finish.**
- D5 Tracker calls (item 3): #12 drop the STGDELTA precision YES (tester's ask); #9/#10
  fixed-width -> CSV + `|` as a cited constant YES; #14 / #16 / #3 / #2 wait on ACFC -
  **#12 / #9 / #10 BUILT 2026-12-04 on `wip/d4c` (post236 to be), checks to finish.**
- D6 DL-006 (item 6): ask ACFC abfss vs a UC volume - recommend ASK (with Lokesh's two) - 3+ weeks.
- D7 Lokesh's two confirmations (item -9) - re-send with D1 / D6 as one message - 11 days.
- D8 Testers' re-runs of post217-221 + post233 (item -8) - one nudge Monday - 11 days.
- D9 Feedback admins (item -4): the addresses for `feedback_admins.txt` - 11 days.
- D10 PY-006 on pair_12 (item 8), NO_OF_CYCLE_PER_DAY "1" on pairs 11 / 12 (item 11) -
  recommend LEAVE AS IS until a tester reports it - 3+ weeks.
- D11 Dev App: keep STOPPED (staging carries the testers) unless a dev check is needed.
- D12 `codingapp` deploy (item 12) - recommend at the next quiet session end.
- Not Soham's: the DAB files (Rama, item -12).

**Open, in order:**
-12. **DAB for Workflow runs (Nikshit's request, 2026-12-02) - ASSESSED, NOT BUILT** (build on
   Soham's / the framework owner's written yes). **2026-12-03, Rama:** the bundle YAML holds
   the permissions - no whole bundle; a downloadable per-feed template listed as "DAB
   config". Proposed: `<FEED>_DAB_job.yml`, Workflow runs only, job name + project /
   process_name from the feed, the rest cited constants / `${var.*}`. NEXT: the location of
   the files Rama sent Soham + Soham's written yes (CLAUDE_HISTORY §[H37]). The drifted D1
   jobs (names: state `codegen-state/notes/d1_drift_jobs_2026-12-03.md`) are not Soham's. Model = ACFC's vendor-ingestion bundle (same
   in D1 / A2 / PR): one job file per feed, one task calling the shared STG-STD ingestion
   wrapper notebook; per feed only the job name and project = process_name change; targets,
   run_as, permissions, hosts live in the bundle's own databricks.yml. Shape + workspace
   facts: state `codegen-state/notes/` (client terms). Sent (Soham, to Rama / Aruna): (1) is
   that the right bundle, (2) job file vs whole bundle, (3) project / process_name = the
   IIG's PROCESS_NAME?, (4) the WF_<FEED>_DATA_INGESTION <FEED> rule. Likely ~1 version: a
   job-file template + a parse / shape gate check; generated only when the orchestrator is
   workflow. `environments/*.yaml` take no host / run_as keys (extra=forbid) - add with it.
   FYI for ACFC: in D1 two live jobs drift from their YAML, one feed is deployed twice.
-11. **The re-ask of blank layout questions (UX REQUEST, Soham's call):** the tester's
   2026-11-30 staging run was abandoned 11 s after the dialog re-asked the 2 of 4 questions
   left blank (by design; logs + local repro, CLAUDE_HISTORY §[H36]). **BUILT in post233**
   (Soham's yes 2026-12-04): one line above the dialog's buttons - ON STAGING (795ac72).
-10. **The robustness check (2026-11-30; CLAUDE_HISTORY §[H34] / §[H35]):** meaning-preserving
   edits of the 17 pairs (mock, /tmp; `tools/check/robustness/run.sh`). Its fixes post225-231
   are ON STAGING (c46686f, 2026-12-02). **Re-run DONE 2026-12-03** (§[H37]): no crash; FRD
   edits clean; pair_01 / 13 FAIL on the tool's re-save (post227 stop, not a user case). Left:
   (a) a Notes column moves recycle + DQ values SILENTLY on pair_02 / pair_15 (pair_12 flagged)
   = option 2, Soham's call. **Traced 2026-12-04:** a header after the last band opens a
   one-column `rules` band there; the standard band shrinks and a Recycle Flag that sat as
   its last column falls out of every band (`extract.generic._recycle` reads band roles
   only). Reach (`tools/check/reach/trailing_roles.py`, synonym-only discovery): the at-risk
   shape (A, the flag placed inside a band) = 1 of 37 pair workbooks, 1 of 16 staging
   uploads. B (a recycle / DQ-mandatory header no band places) = 2 pair workbooks (pair 7,
   pair 17), 1 upload (= pair 17's document) - BOTH FALSE ALARMS (2026-12-04,
   `TRAILING_DETAIL=1`): pair 7's answered layout places it; pair 17's sheet has an OPEN
   band-layer question (asked, not silent) and once answered the column is placed. So the
   only real case is A + a column added after it: 1 upload today. **FIXED in post233**
   (Soham's "fix what you can", 2026-12-04; BUG_FIX_LOG) - ON STAGING (795ac72, 2026-12-04). (b) DONE 2026-12-04: the TOOL - pair_1's saved
   answers.yaml places roles by column index; s_col_on_left now shifts them
   (`shift_answers.py`); pair_1 then reaches generate (the known re-save stop).
-9. **Soham's two defaults - now two confirmations for Lokesh** (the 2026-11-23 review;
   explained again 2026-12-01, Soham leans to keeping both): post214's
   MandatoryColumnCheckRule on every feed - the tester asked for it as a standard rule on
   every ingestion (the framework checks mandatory fields on all; her answers 2026-11-19 /
   20), INPUT_PARAM open where no FRD error table (all 17 pairs today); 212 #18's standard
   reject table in every ACFC DDL - a bug report (the IIG names `<table>_reject`, the DDL
   created none). Ask Lokesh: (1) does the framework expect the reject table in our DDL or
   create it itself; (2) MandatoryColumnCheckRule beside NullCheckRule or instead (the
   tester's unanswered question; they overlap on required fields - pair_11 carries both on
   1 column). Revert lines in BUG_FIX_LOG post214 / post212. The DQ codeflow bug ranking
   (2026-12-01, reach on pairs 1-17): nothing to fix now; notebook v2 runs the rule as the
   null check (no literal "NULL" reject - only if the notebook is used for loads); the
   error-code reader reads its header in row 1 only (0 of 17 FRDs have an error table).
-8. **post217-post221 testers' re-runs (on staging since 2026-11-23 / 24):** the first tester's
   re-run of her file (post217 COMMENTs, post220 audit-column COMMENTs) and the post221
   note are the check - waiting on her reply; her audit-column wording = config texts only.
   Detail: CLAUDE_HISTORY "Retired RESTART.md block (2026-12-03)".
-5. **The 2026-11-23 review of the week's fixes:** its two calls = item -9; left: fold the two
   archive label lists and post196 / post197's passes into READER_GENERALIZATION Phase 1.
-4. **post215 (Feedback on the App) ON STAGING:** no submissions yet (2026-11-23: no
   `app_feedback/` folder); no admins - the staging state root needs `feedback_admins.txt`
   (one address per line; Soham to give the addresses).
-3. **The first tester (MandatoryColumnCheckRule, post214, on staging):** open: her
   spelling 'STDdelta' vs our 'STDDelta'; the NullCheckRule overlap she did not answer.
0. **Venu's "run the DDL tests from the App" (Soham + Venu):** options sent - (1) an
   "Open in Databricks" button, no rule change; (2) the App runs them - needs the
   EXPLAIN-only rule widened to read-only test statements, an identity (user
   on-behalf-of vs the App's SP), a warehouse (DBU spend), D1 only or more. Waiting on
   Venu's pick. Same rule blocks item 11.
1. **The health review (2026-11-18, Soham's calls):** (a) DONE 2026-11-23 - pairs 13-17 in
   the check by default (item -6; the 9 ambiguous uploads wait on a pairing word); (b) the READER_GENERALIZATION
   decision (item 2); (c) the private cross-module imports (66; `layout/resolve` reads
   `frd_docx` internals) -> a public module; (d) `emit/rfc.py` + the `dml:` config
   section - removal needs his word (AGENTS / pipeline.md keep them); (e) merging
   `discover.header_key` and `frd_docx.label_key` CHANGES what FRD labels match
   (punctuation) - a pair-checked version, not a tidy-up.
2. **DECIDE (Soham): `docs/acfc/READER_GENERALIZATION.md`** - phases 0-3 (0-1 change no
   output). §5 cheap wins DONE: post198 (STTM headers), post199 (load strategy), post200
   (FRD labels), post204 (delimiters), post205 (one "states nothing" list,
   `extractor.blank_words`). Value normalisers DONE: decimal measured, reaches nothing (not
   built, 2026-11-25); file format -> post224 (2026-11-30).
   Pairing is Phase 2 (6 matchers differ on purpose).
3. **Tracker decisions (Soham)** (export: `tools/tracker/export_incident_tracker.ts`; the
   2026-11-19 update script set #5 #7 #11 #13 #18-#22 Resolved, #3 Open - confirm Soham
   ran it): #12 rest (STGDELTA `TGT_DATA_TYPE` precision - the tester: drop; the pair-1
   golden keeps it); #14 (a DataTypeCastRule - reverses post171); #16 (no grand master for
   a Workflow run - changes post166); #9 / #10 (fixed-width -> `SRC_FORMAT = CSV`,
   delimiter `|` - the tester's own solution says so; a cited constant once Soham agrees);
   #3 (stage + stage-reject TBLPROPERTIES - needs ACFC's stage template, Lokesh); #2
   external tables (item 7).
4. **Small, mine:** (c) a source header written only `Field` stays a question (a synonym
   only with more evidence); (e) store pairs A / B / C (+ pair_13) as Workspace
   `frd_sttm_pairs/pair_14-17` with READMEs and add them to the check (item 1a).
5. **The Standard Abbreviation List v28 - ASKED (Lokesh, via Soham, 2026-11-13)** + Data
   Domains SOR SOT.xlsx, the Data Modelling Guidelines, an IIG Framework sample (land in
   the Workspace `standards_docs` folder). Waiting on it: NM-001, NM-004, NM-006.
6. **DL-006 (Soham's call):** raw files by `abfss://` vs a Unity Catalog volume - ask ACFC.
7. **Incident 2 (Lokesh):** external tables - property set, `LOCATION` format, which field
   marks a table external.
8. **PY-006 on feeds with many DATA_QUALITY_RULES rows** (pair_12) - Soham's call.
9. **DECIDED, do not re-raise:** the standard TBLPROPERTIES stay as post185 has them; the
   Naming Standards win for grand master names; pair_12 is a Workflow (WF_). Still open:
   reuse an existing grand master? + the NSP / HVR / DLK-vs-HDS questions (H23 draft).
10. **TDD training** (Venu): two TDDs in `rfc_samples`; training material only.
11. **A second standard table per stage table** (the 820 pair); **rows 3 / 4 of the
    delegation workbook** (need the EXPLAIN-only rule changed); NO_OF_CYCLE_PER_DAY "1"
    on pairs 11 / 12 - Soham's calls.
12. **`codingapp` deploy** (bootstrap patch imported) - on Soham's word, last in a session.
13. The STTM cell locator step 3; BSA questions (pairs 05 / 11 DQ sheet, pair_12 recycle);
    the Apps stop / start schedule (CLAUDE_HISTORY, blocks retired 2026-11-10).
14. **AGENTS.md is ~310 lines** (target ~200, /handoff): move procedures to skills /
    `.claude/rules/` in a quiet session.
15. **Model comparisons** (other vendors vs Opus 5.5): `docs/MODEL_COMPARISON.md` -
    Gemini 4 Neon (2026-11-20) and the GPT-6.2 Astra summary (2026-11-19); verdict both
    times: stay on Opus (the vendor rule). Add every new one there.

### Parked on wip (2026-12-04 evening - Soham: "yes to D3, D4 and D5"; session closed mid-check)

Nothing below is on `feature/multi-table` yet. **Renumbered 2026-12-07:** post235 is now
the tester fix, post236 item -13, post237 the YAML speed-up, post238 the workbook cache and post239 the
XML cut, so D4(d) lands as **post240** (re-bump after the rebase) and D5 as **post241**. Order to land them:
1. **`wip/post235`** (15133c4, one commit on feature's b6491d2 - this docs commit sits
   beside it: `git rebase origin/feature/multi-table` it first) - **D4(d)**: `emit/rfc.py`
   + `test_m5_rfc_package.py` + m7's manifest test deleted; `DmlConfig` / `Config.dml` /
   the profiles' `emit_dml` removed (config.py, config.yaml, conftest `with_dml`,
   `tests/dml_on_overlay.yaml`); `config._drop_retired` lets an overlay that still sets
   `dml:` / `emit_dml` load with one stderr notice (`tests/test_retired_dml_keys_d4d.py`,
   revert-proven). AGENTS.md / pipeline.md / ACFC_DEPLOY.md lines updated in the same
   commit. Version post235 already bumped. **Checks:** ruff clean, the `.venv` suite
   2898 passed (exit 0); the `.venv-d1` suite and the pair check were STOPPED by the
   close - run `tools/check/verify.sh` (expect no output change), then the one docs commit
   (CHANGELOG post235 - not written yet; no BUG_FIX_LOG entry: not a bug fix), push.
2. **`wip/d4c`** (3 commits on 15133c4) - **D4(c)**: 60 private cross-module names made
   public (14 clashing ones qualified: `cell_text`, `norm_text`, `jinja_environment`,
   `label_lookup`, `layout_sttm_facts`, `layout_vdd_facts`, `sheet_cell`,
   `feed_frequency_cell`, `flow_notebook_kind`, `primary_key_columns`,
   `owed_iig_template`, `is_fixed_width_format`, `feed_input_choices`,
   `feed_lob_question`); metadata_template keeps its private `_cell`; `codegen._build`
   stays (a generated module). Guard `tests/test_no_private_cross_imports_d4c.py` (fails
   on the old tree) + `tools/check/private_imports.py`. **D5** on top: #12
   (`tgt_data_type_style: base` - STGDELTA TGT_DATA_TYPE without precision) and #9 / #10
   (`fixed_width_src_format: CSV`, `fixed_width_delimiter: "|"`, `fixed_width_citation`
   required by a validator) - knobs off in config.yaml (the pair-1 golden unchanged), ON
   in `config/overlays/acfc_env.yaml`; `metadata_template :: _stg_tgt_data_type_cell`,
   `_fixed_width_constants`; a stated delimiter is never replaced; a differing extension
   is noted (`iig_fixed_width_format:`). `tests/test_d5_tracker_9_10_12.py` (13; 6 fail
   with only metadata_template.py reverted); `test_iig_cheap_misses` pin updated (post193
   had kept TGT precision). Checked: ruff, 140 related tests. To land as **post236**:
   cherry-pick onto feature after post235, bump, `verify.sh` (pairs - D5 MOVES output:
   expect STGDELTA TGT_DATA_TYPE on decimal feeds + ADLS SRC_FORMAT / delimiter on
   fixed-width feeds, e.g. pair_01 / pair_13) AND `PAIR_CHECK_MODE=notebook
   tools/check/pair_check.sh run` (the notebook reads a fixed-width source with sep '|'
   now), then BUG_FIX_LOG entries (#12, #9/#10 - reach, revert = the overlay lines) +
   CHANGELOG + RESTART in one docs commit. Tell the tracker (#9, #10, #12) once shipped.
3. **`wip/d3-corpus`** (caebabd, tests only, on feature b6491d2) - **D3 Phase 0 started**:
   `tests/shape_corpus.py` (9 replicas: post168 172 175 179 192 196 197 207 233, each
   reusing its own test's builder; readers frd / frd_direct / sttm) +
   `tests/test_shape_corpus.py` (exit test + every catalogued version replicated or in
   `MISSING` with a reason). Next: an STTM-contract reader kind and a pair reader kind,
   then the 14 MISSING shapes (post156 160 161 180 183 189 209 225 228 229 118 57 84
   176); then Phase 1 (the statement extractor + dump tool, coverage per field).
   Version map (23 of 25 have a synthetic replica) from a read-only pass, every pointer
   checked.
- Spiral check 2026-12-04 (hook (a) on ruff during the D4(c) rename): a false trigger,
  logged (`docs/spiral-log.md`, a known cause, a replay scenario).

## Recipes (tracked since 2026-11-10 - `tools/check/`, `/tmp` holds only copies)

- **Question count (P4, 2026-11-24; scripts were /tmp only):** per tree a detached
  worktree + its own copy of the state dir (`environments overlays leakgate`, NO
  `answers`); per pair `codegen.cli layout --config <tree>/config/config.yaml
  --workbook ... --frd ... [--vdd ...] --dry-run --no-cache --json` from cwd /tmp with
  `PYTHONPATH=<tree>/src` (the CLI's default `config/...` is relative - it fails from
  /tmp), `discover()` from the tree's `container_harness.py` for the files, the JSON
  `questions[]` (choices = `candidates`; stdout carries a trailing text line - use
  `raw_decode`); then the harness on a copy of the pairs WITHOUT their `answers.yaml`
  for the blocking keys (the run report's "Needed answers", deduped).
- **verify (2026-12-04):** `tools/check/verify.sh [--old <ref>] [--rob s_x,s_y] [--no-pairs]` on a
  committed version: ruff, frontend (if `ui/frontend/src` moved), both suites, the 17-pair
  check alone, the robustness edits; one masked summary in `/tmp/t/verify/summary.txt` to
  paste into BUG_FIX_LOG / CHANGELOG. Then ONE docs commit, push both (AGENTS.md).
- **The weekly status report:** `.venv/bin/python tools/deck/wsr_codegen.py <WSR.pptx>
  /tmp/<bullets.yaml> <out>` (keys in its docstring; shape names as of the Dec 04 copy -
  `tools/deck/dump_shapes.py` when the deck is reshaped).
- **12-pair check:** `tools/check/pair_check.sh run [<old-sha>]` (skill `/pair-check`):
  copies the pairs + the state volume's `environments overlays leakgate answers` into
  `$PAIR_CHECK_DIR` (default `/tmp/t/pairs`), a worktree of the old sha, warms + runs the
  harness per side, then `outcomes.py` + `classify.py` (sha-only vs REAL, masked line
  shapes, workbook cells by kind). A side whose code tree ran before is CACHED (the next
  version's old side is free). `cleanup` at the end of the session.
- **Deploy + prove:** `tools/check/ship.sh dev` / `staging --approved` (skills
  `/ship-dev`, `/ship-staging`): idle check, staging's identical-tree merge, deploy with
  one retry, restore the last good commit on failure, health = pyproject's version,
  smoke. Refuses a STOPPED App (starting bills compute - Soham's call).
- **The App's API:** `python -I tools/check/app_api.py <app> GET /api/demo/status`
  (OAuth profile `codegen-oaut` in `CODEGEN_OAUTH_CFG`, default `/tmp/cgs/oauth.cfg` -
  recreate it after a reset: "OAuth" under "After a container reset" below; the DEFAULT
  PAT is refused by the API).
- **Smoke / local App:** `tools/check/smoke.cjs <url> <png>` (`CODEGEN_BEARER`,
  `PLAYWRIGHT_BROWSERS_PATH=/tmp/pw`, LD_LIBRARY_PATH = the /tmp/pwlibs lib dirs);
  `tools/check/serve_local.sh [port]` (mock, scratch storage in `/tmp/t/ui`, synthetic
  pair 4; stop it by the PID in `server.pid`, never `pkill -f` a pattern in your own
  command line).
- **The shared spreadsheet (current, since 2026-10-29):** SharePoint
  `amerihealth-agents-update-merged.xlsx`, sheet `codegen_agent`. Graph is refused
  (Conditional Access), so write an Office Script for Soham to run (rules in CLAUDE.md;
  last ones `/tmp/t/graph/update_ui_row_30oct.ts`, `update_ddl_rows.ts`). As of 30 Oct
  bold = the "App look and feel" row only; the D header still reads "from 29 Oct".
- **The old spreadsheet** (`/Workspace/Users/<me>/amerihealth-agents-update.xlsx`,
  sheets `codegen_agent` / `sttm_agent`, Soham's voice — "I", never "Soham"; status
  vocabulary Yes / NYS / WIP; plain wording on purpose): download it, edit IN PLACE with
  a small openpyxl script (`/tmp/xl_work/update_*.py`), check it is unchanged since the
  last upload, upload with `databricks workspace import … --overwrite`, download again
  and compare. `/tmp/t/xl/make_update.py` (rebuilds from scratch) is OBSOLETE — it would
  wipe later edits.

## Layer-2 review: OFF (2026-10-27, post123)

`config/overlays/acfc_env.yaml` → `reasoning: {layer2_app: skip, layer2_cli: skip}`.
To turn it back on: delete that block, bump, push, redeploy. Cost when it was on
(pair_11 live, measured): 4 calls, 5,757 in / 9,860 out tokens = 3.15 DBU. Without it,
a pair_11 run uses 0 model tokens (layout by synonyms; DDL / IIG / log are code); App
hosting is the cost (Medium, 0.5 DBU/h while running). A new pair whose layout the
rules cannot read pays one layout call per document once (STTM + FRD measured offline:
pair 8 ≈ 23k chars of requests, pair 10 ≈ 32k; est. 1.5–4.5 DBU per pair, output side
not measured), then the cache makes it free.

## Driving the App and the container

- **Deploy:** the App builds from GitHub (`feature/multi-table`), not a staged tree; a
  push alone does not redeploy (verified 2026-11-02). Push, then
  `DATABRICKS_CONFIG_FILE=/tmp/cgs/oauth.cfg databricks apps deploy codegen-agent -p
  codegen-oaut --json '{"mode":"SNAPSHOT","git_source":{"branch":"feature/multi-table"}}'`
  (prints the resolved commit). Soham also deploys this way.
- **Token:** `DATABRICKS_CONFIG_FILE=/tmp/cgs/oauth.cfg databricks auth token -p
  codegen-oaut` gives an OAuth token the App's API accepts (a PAT does not). URL
  `https://codegen-agent-4812116803419068.8.azure.databricksapps.com`.
- **Live runs:** the App runs live (`CODEGEN_PROVIDER=live` in app.yaml), so a run sends
  client documents to the model — Soham approves each pair (08 / 10 / 03 / 11 approved
  2026-10-22).
- **Flow:** `POST /api/demo/workbook {name}` (202, poll status `selection_job`) →
  `/api/demo/run-live {confirm: true}` → while paused, `/api/demo/layout-answers
  {answers, proceed | cancel}` or `/api/demo/rerun-with-answers {answers: {gaps},
  confirm: true}`. One run at a time: cancel a paused one first. The combined set:
  `GET /api/combined/<name>`.
- **Container harness:** pairs in `/Workspace/Users/<me>/frd_sttm_pairs/pair_<n>`; for the
  App's own state copy `environments/`, `overlays/`, `leakgate/` and `answers/pair_<n>`
  from `dbfs:/Volumes/d1_dlk/codegen/state/` into a /tmp state dir (`databricks fs cp
  -r`), then `PYTHONUTF8=1 .venv-d1/bin/python scripts/container_harness.py --pairs-dir
  <dir> --state-dir <dir> --out <dir> --work <dir> --pairs 3,8,9,10 --dry-run
  --output-mode framework`. `--pairs` is comma-separated. It is mock: pairs 08 / 10 stop
  at the layout step (no cached layout profile; the live App resolves it). Never run the
  CLI from the repo root with outputs in `out/`.
- **SharePoint:** memory `sharepoint-via-uc-connection` (read_files + `d1_dlk_sharepoint`
  on the Serverless Starter Warehouse). The 9 HEDIS workbooks are in
  `/Volumes/d1_dlk/codegen/state/hedis/stage_to_consumption/`.

## After a container reset

HOME (`/app/python/source_code`) is rebuilt on every restart of the coding App: the clone,
venvs, `/tmp`, the gh login, `~/.claude` (settings, memory) and the OAuth profile are gone.
With the App bootstrap patch deployed (State 2026-11-04), the routine is:
1. `gh auth login` (the wrapper answers the prompts), then `~/bootstrap` - it re-clones
   this repo on `feature/multi-table` (`bootstrap_repos.txt` in the App source), runs
   `gh auth setup-git` and `scripts/dev_bootstrap.sh` (venvs, Chromium + libs, git hooks,
   the work branch from a clean main, push login). The Databricks skills and the skill
   trim are already done by the App's own setup.
2. The Databricks OAuth login (below) when the App's API or SQL is needed.
Without the patch: clone, then `scripts/dev_bootstrap.sh` (idempotent; `--no-d1` /
`--no-browser` / `--no-hooks`), `databricks aitools install`, delete the MLflow Stop hook.
The manual recipe stays here for when it fails.
- **Chromium step stops on a 404** (2026-11-30: a stale apt index): `apt-get update` into
  a private dir (`-o Dir::State::Lists=/tmp/apt/lists -o Dir::Cache=/tmp/apt/cache`),
  `apt-get download` the libs with the same options into /tmp/pwdebs, `dpkg -x` each
  into /tmp/pwlibs, then re-run `scripts/dev_bootstrap.sh` (`set -e` skipped the hooks
  and the branch switch after the failed step).

- **Venvs** via uv (pip's isolated pyspark build failed 2026-10-23):
  - `uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e
    ".[dev,ui,live,databricks]"`;
  - `.venv-d1` the same with `-e ".[dev,databricks]" -c constraints/acfc_d1.txt`.
- **OAuth:** the login's `localhost:8020` callback listens IN the container. Start
  `BROWSER=echo DATABRICKS_CONFIG_FILE=/tmp/cgs/oauth.cfg databricks auth login --host
  <the DEFAULT profile's host, `databricks auth profiles`> --profile codegen-oaut` in the
  background; Soham opens the printed URL and pastes back the `localhost:8020/?code=…`
  URL; `curl` that URL inside the container. A code only works for the login that
  issued it.
- **Git push:** `gh auth setup-git` (git then uses the `gh` login).
- **Browser checks:** Chromium in `/tmp/pw` + libs in `/tmp/pwlibs`, run with
  `LD_LIBRARY_PATH=/tmp/pwlibs/usr/lib/x86_64-linux-gnu:/tmp/pwlibs/lib/x86_64-linux-gnu:/tmp/pwlibs/usr/lib/x86_64-linux-gnu/nss
  PLAYWRIGHT_BROWSERS_PATH=/tmp/pw node <script>` (without the `nss/` dir Chromium exits
  127). Smoke: a script that `require`s `ui/frontend/node_modules/playwright` by path,
  opens the page, waits for the `h1`, screenshots, prints the title + console errors. Stub `/api/feeds` or
  `/api/demo/status` with `page.route`. Rebuild:
  - `cd ui/frontend && npm ci`, then (no `npx` in the container)
    `PLAYWRIGHT_BROWSERS_PATH=/tmp/pw node node_modules/playwright/cli.js install
    chromium-headless-shell`; a script `require`s that `node_modules/playwright` by path.
  - Libs: `apt-get download` + `dpkg -x … /tmp/pwlibs` of libglib2.0-0 libnspr4 libnss3
    libatk1.0-0 libatk-bridge2.0-0 libdbus-1-3 libxcomposite1 libxdamage1 libxfixes3
    libxrandr2 libgbm1 libxkbcommon0 libasound2 libatspi2.0-0 libwayland-server0 libdrm2
    libxi6 libxrender1 libxext6 libx11-6 libxcb1 libxau6 libxdmcp6 libbsd0 libmd0
    libxcb-randr0; `ldd …/chrome-headless-shell | grep "not found"` must print nothing.
  - Against the deployed App: `newContext({extraHTTPHeaders: {Authorization: "Bearer
    <OAuth token>"}})`.
- **The MLflow Stop hook** in `/app/python/source_code/.claude/settings.json` was removed
  2026-10-23 (tracing was disabled and mlflow not installed; its `uv run` wrote
  `uv.lock` into the repo and rebuilt `.venv`). A reprovision may restore it — delete
  `hooks.Stop` again. Cause found 2026-11-04: the App's `setup_mlflow.py` re-adds it on
  every start even with tracing off - fixed by the App patch (State 2026-11-04).
- **SQL on the system tables:** Soham's user has no USE SCHEMA on `system.billing` /
  `system.serving`; spend comes from the EDO Spend Monitor (another workspace - not
  reachable from here, read screenshots). Warehouse `D1-HRR-RO-SQ-S-01` fails to start
  (WORKSPACE_CONFIGURATION_ERROR / PERMISSION_DENIED, an admin issue); the Serverless
  Starter Warehouse starts (ask first, it bills).

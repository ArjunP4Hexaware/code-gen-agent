# Restart here — current state

Where the work is now. Update this file at the end of a session; when a block stops
being current, move it to `docs/CLAUDE_HISTORY.md` (rules still in force go to
`AGENTS.md`, the rules file - `CLAUDE.md` until 2026-11-03). What each version did: `CHANGELOG_ACFC.md`.

## Start here (2026-12-15 close - feature = staging = the unified agent = post257; dev = post252, STOPPED; feature post269 on 2026-12-21)

**Who uses the agent: a data engineer, not a BSA** (AGENTS.md "Purpose").

**2026-12-21, later:** feature = **post269** (NOT deployed) - post268 = the STTM-only LOAD
DRAFT (`<stem>_EDH_LOAD_DRAFT.sql`: each column from its one stated source, every unstated
part `/* OPEN */`, criteria quoted; Soham's "skeleton draft for all"); post269 = the App
header's "User manual" PDF download (as the unified console's STTM agent has it;
`tools/docs/build_user_manual.py` builds the PDF from the Workspace .docx). The manual = post269 edition (Workspace
`code-gen-agent-documentation_post269.docx`, beside the post210 one; section 8 names the
AI Engineering team, no person); after a .docx change: rebuild the PDF + `npm run build`.
Arjun asked (via Soham) to refresh the unified agent's CodeGen to post269. Open for
Soham: (c) the 12-15 tester run stops on
`feeds[n].audit_columns` (a document gap); offering the framework's three audit columns
as a one-click suggestion is a REQUEST (needs a written yes).
**2026-12-21:** feature = **post267** (NOT deployed) - post267 = the App's STTM-only screen
(checkbox on the Documents card; the DDL + log as downloads; `tools/check/ui_sttm_only.cjs`). Soham's calls: digit-first column
names backticked (post265: EDH 94 -> 1 name questions, 177 of 179 tables), tables-only DDL
for BSL (post266: 5 of 7 BSL workbooks read, 18 tables, 5 written; EDH output unchanged).
Inputs (Workspace, Soham's home): EDH 2.0 = `EDH2.0_STTMS/EDH2.0_STTMS` (19 xlsx, Krishna
Veni's ZIP), BSL = `BSL_STTMs/BSL_STTM` (7 xlsx) - client files, /tmp copies only.
GOLD_STTM_SHAPE §1-§8 = ONE workbook of 2026-10-20 (stale); §10 re-checks §7 on the 19:
OPEN = SCD2 / SK mechanics, MERGE keys, default join type, a blank SCD2 cell, the 2,075
`No mapping` rows, structured criteria. Next: (a) the Nikshit message with only those
(Soham sends), (b) DONE post267: the App screen, (c) BSA: the BSL
workbook with only `(View)` names, are hidden sheets in scope (11 BSL / 49 EDH tables).
**2026-12-17, night:** feature = **post264** - STTM only (Krishna Veni's EDH 2.0 ask via
Soham; scope: target DDL first): `codegen edh-ddl` / `codegen run` without `--frd` -> the
gold tables' DDL + a log; questions for catalog / schema (one each per run) and odd cells.
On the 19 EDH 2.0 workbooks: 175 of 179 tables written once catalog + schema are answered.
None of the 19 reads as BSL - ask which files are BSL, and for one BSL STTM. Next asks for
Soham: backtick digit-first column names (93 today = questions)? the load SQL needs
GOLD_STTM_SHAPE §7's SCD2 / SK / join answers; the App screen. NOT deployed.
**2026-12-17, late:** feature = **post263** - `codegen run --sttm A --sttm B`: one FRD +
several STTMs -> one combined set (the App's post245 flow; questions in one template,
column placements by sheet name, `ambiguous_keys` when two STTMs share a sheet name).
Synthetic proof only - re-check on Aruna's real set when it comes (item -15). NOT deployed.
**2026-12-17, evening:** feature = **post262** - `codegen run` (Soham: another program
must drive CodeGen in an automated pipeline): one pair -> `RUN_RESULT.json` + one answers
template; questions go to a person, answers come back with `--answers` (merged).
Design + next steps: `docs/acfc/PIPELINE_ENTRY_DESIGN.md` (step 2 = the Databricks job
task, step 3 = an HTTP endpoint only on a caller's ask; the caller is not chosen yet).
20-pair parity with the harness (`tools/check/run_vs_harness.py`). NOT deployed.
**2026-12-17, later:** feature = **post261** (the pytest cap lifted, xdist >= 3.9) and
AGENTS.md trimmed in place (item 14).
**2026-12-17:** feature = **post260** - the d1 CI flake (item -20) FOUND and fixed: the
document parser's background thread called `ensure_src_first`, which removed duplicate
`src` entries from `sys.path`; an import on the main thread then skipped site-packages.
Seen with a sys.path audit probe (FLAKE_LOG F1, BUG_FIX_LOG post260). NOT deployed (no
behaviour change; ships with the next version). Also: `scripts/dev_bootstrap.sh` built
the venvs BEFORE switching main -> feature, so a restored checkout's venvs came from
main's pyproject (pytest 9.2 + xdist 3.8: the groups off again) - the branch step now
runs first; it takes effect after a reset only once `main` carries it (the restored
checkout runs main's copy) - until then re-run the two `uv pip install` lines after the
bootstrap.
**2026-12-16, later:** feature = **post259** - the test suite: the xdist groups never took
effect (conftest hook order + pytest 9.2 vs xdist 3.8, #1386); fixed, the shared group =
11 modules by trace (`tests/shared_state_modules.txt`, CI checks it), `-n 3`: suites 16 ->
13 min. **DONE post261 (2026-12-17): the cap lifted - `pytest-xdist>=3.9`** (installed a day
early, xdist only, `--exclude-newer-package`; a fresh venv build before 2026-12-18 needs
the same flag). The d1 flake (item -20):
both CI hits on xdist 3.9; with CI's exact versions 0 hits in 10 local runs
(`docs/acfc/FLAKE_LOG.md`; the conftest diagnostics wait for CI's next hit).
`flake_hunt.sh` had built its venv outside the uv cooldown (got xdist 3.9) - it passes
the cooldown on now.
**2026-12-16:** feature = **post258** (CI green again - ruff 0.17.7's new shadowing rule
had kept CI's full job red since at least 12-11; `verify.sh` now lints with the newest ruff
and prints the last CI result); NOT deployed (no behaviour change - ships with the next
version). The unified agent's CodeGen: 1 new user (1 live run 2026-12-15, post256,
NEEDS_ANSWERS with 4 questions open, never answered); feedback still the 2 of 2026-12-08.

**2026-12-15 (this session):** staging went DOWN after the 12-14 close: a second deploy of
8ad2fb6 at 21:43 UTC failed at package install (the build's DNS to the package mirror
failed - "Name or service not known"; the coding App crashed around then, so no restore
ran). Restored 2026-12-15 by deploying commit 8ad2fb6 again: health post255, smoke green.
Feature = **post256** (View results after a Proceed with unresolved - Soham's report from
the unified agent, pair_12); NOT deployed. post257 (a restart serves the
live run it served before - a tester's downloads all failed after the unified agent was
redeployed a minute after her run; her run's files were intact: Results -> Past live runs
-> Load). **staging = post257** (main 21fcc60, 2026-12-15 ~18:00 UTC; the first try failed at package install - the mirror DNS again - staging restored to 5d79058, then deployed on a retry; health post257, smoke green). `ship.sh` now survives a failed deploy (it exited under set -e before its retry / restore - BUG_FIX_LOG). The unified agent = post257 (Arjun refreshed from main 21fcc60, 2026-12-15; src tree = main) and its D1 profile now has the storage account. OPEN: the D1 storage_account is still the 2026-10-21 placeholder (a container-shaped name, hyphens invalid for an account) - asked of Nikshit via Soham; fine for demos, not for deployment; when it comes: both state copies + the acfc_env.yaml provenance text + tell Arjun. The unified agent: runs post252, redeployed by
Arjun 2026-12-15 08:32 UTC; its D1 profile states NO storage_account, so every run there
asks it before generating - Arjun's profile to fill (asked of Soham to relay). Its logs
answer our token 403.

**First check:** after a reset: `~/bootstrap` (clones `feature/multi-table`; since ea2617c
it refreshes its own apt index under `/tmp/apt`, so Chromium installs from cold), then the
OAuth login (recipe below: Claude starts it IN THE BACKGROUND, Soham pastes back the
`localhost:8020` URL at once). A restored checkout comes back on `main`: read RESTART AFTER
the bootstrap. `git fetch` - `origin/feature/multi-table` = **post255** + docs; no wip branches.
`npx` is missing here: `node node_modules/typescript/bin/tsc -b` /
`node node_modules/vitest/vitest.mjs run` (verify.sh does it right).
- **staging `codegen-agent-staging` = post255** (main 8ad2fb6, 2026-12-14, the identical-tree
  merge of feature; health 0.5.8.post255, smoke green). New for testers since post252: no
  sideways scroll at 390 px (post253), the one-question card after a Proceed (post255);
  post254 changes nothing they see.
- **dev `codegen-agent` = post252** (43a86f9, 2026-12-11), STOPPED - starting it bills
  compute (Soham's call); post253-255 never ran there.
- **The unified agent** runs post252 (src tree = main 79d4a41; Arjun redeployed 2026-12-14
  18:52 UTC). Our OAuth token (Soham's identity) now reaches its API (200) and Soham is a
  usage admin there (scope "all"); its `/codegen/usage` page holds 1 run (our test run, a
  LIVE App - its status `mode` reads mock, ui/AGENTS.md - 0 model calls, NEEDS_ANSWERS).
- **What 2026-12-14 did (CLAUDE_HISTORY §[H46]):** the bootstrap fix, post253 (390 px),
  post254 (READER_GENERALIZATION Phase 2 step 1, the shadow resolver; 20-pair table in the
  doc's §5b), post255 (asked once), staging post255.
- **Pair check = pairs 1-20** since 2026-12-09 (pair_19 / pair_20 = the unified agent's two
  Feedback pairs, Workspace `frd_sttm_pairs/` + READMEs). The 20-pair check (post249+): 8 PASS_WITH_OPEN_INPUTS, 10 NEEDS_ANSWERS, 2 FAIL (pair_03 /
  pair_11 moved GATE_FAIL -> NEEDS_ANSWERS on the column-name choice).
- **The unified agent `acfc-unified-agent`** (Arjun's): Soham has Can Manage on its Workspace
  folder (`/Workspace/Users/<arjun>/acfc-unified-agent`, 2026-12-09) - its CodeGen Feedback is
  under `acfc_unified_agent_data/codegen/outputs/app_feedback/` (client text: chat + /tmp).
  It serves its OWN copy of CodeGen (post247 since 2026-12-10), refreshed by its `unified/refresh.py codegen`
  (clones our `main`, or `--ref <sha>`; mirrors it in, builds, smoke-tests; Arjun commits +
  deploys). The App UI / API still answers our OAuth token with sign-in / 401. Its Usage
  pages (STTM C24, Code Review C25, scoped per user by its C26: `ACFC_USAGE_ADMINS` in its
  `app.overrides.yaml`) are what post252 matches; CodeGen's needs no patch there.
- **Feedback pages:** staging `app_feedback/` (the clustering suggestion: built as post241);
  the unified agent's (2 items, answered in chat 2026-12-09). Neither page has a reply
  field; staging has no feedback admins (D9).
- **Other workspaces (A2 / PR): Genie Code**, run by Soham there, read-only prompts
  (CLAUDE_HISTORY §[H36]); client values go to the STATE folder's `codegen-state/notes/`.
- **Browser checks of a deployed App:** `tools/check/ui_walk.cjs` / `ui_run.cjs`, and `tools/check/app_gate.py <app>` (each feed's failed gate checks, masked)
  (`CODEGEN_BEARER` + the Chromium env from "Browser checks" below; pipe through `mask.py`).
  Local mock App: `tools/check/serve_local.sh` (stop: kill its server.pid); the 390 px
  no-sideways-scroll check on it: `tools/check/ui_overflow.cjs` (folds closed and open).
- **The tools:** `tools/check/mask.py` for EVERY diagnostic over client files (run it with
  `.venv/bin/python -I` - mode 644, no shebang); `tools/check/msttm_shape.py` (one FRD +
  several STTMs, counts / hashes only - pair_21); `tools/check/tree_variants.py` (which
  tree a deployed copy's `src_tree` is: `--scan`, or a ref's copy-step variants);
  `tools/check/robustness/run.sh`; `tools/check/reach/`; a check script used twice goes
  into `tools/check/` (AGENTS.md).
- **The efficiency sheet** = Workspace `STTM_to_Artefacts_Agent_Delegation (1).xlsx`; the
  time survey = Workspace `codegen_time_survey/CodeGen_time_survey.xlsx` (builder
  `tools/check/build_time_survey.py`; names only as tab names).
- **Testers' documents** (staging uploads, `/Workspace/Users/<me>/codegen/inputs/
  codegen-agent-staging/uploads`): mock only, /tmp, delete after. Tracker: `tools/tracker/`.
- **Docs out:** the user manual = Workspace `code-gen-agent-documentation_post269.docx` (the App ships its PDF: `tools/docs/build_user_manual.py`); decks =
  Workspace `presentations/codegen_agent/` (`tools/deck/`); the weekly status report's CodeGen
  lines: `tools/deck/wsr_codegen.py` (slide 6's "Demo Construction" CodeGen line `Text 37` is
  not in its SLOTS - `swap_text.py` with an edits file, 2026-12-11); model comparisons =
  `docs/MODEL_COMPARISON.md`. Soham's daily update = "MM/DD/YYYY Updates:" (what he did
  TODAY) + "MM/DD/YYYY Action Items:" (the NEXT WORKING DAY; a Friday's are the Monday's),
  his voice, plain lines, HIS work only.

**Decisions for Soham (the Friday list, 2026-12-11; /handoff replaces it each Friday).**
Each: what - my recommendation - age. Older than two weeks: re-ask or drop (Soham's call).
- D14 DONE 2026-12-11: Soham told Arjun `main` = 79d4a41 (post252).
- D9 Feedback admins on staging: now also who sees everyone's Usage there (staging
  has no `ACFC_USAGE_ADMINS`) - recommend your own address in `feedback_admins.txt` (state
  root, never git) - 3+ weeks: re-ask or drop.
- D1 / D6 / D7 Lokesh: the Abbreviation List v28 (item 5), abfss vs a UC volume (item 6),
  the two framework confirmations (item -9) - recommend ONE re-send with all three, else
  drop D1 - 4 weeks / 4+ weeks / 18 days.
- D8 Testers' re-runs of post217-221 + post233 (item -8) - recommend one last nudge, then
  drop - 17 days.
- D10 PY-006 on pair_12 (item 8), NO_OF_CYCLE_PER_DAY "1" on pairs 11 / 12 (item 11) -
  recommend DROP (leave as is until a tester reports it) - 4+ weeks.
- D12 `codingapp` deploy (item 12) - recommend at the next quiet session end - 2+ weeks.
- D15 Send the two drafted messages (items -17 / -14: two testers) - recommend send - 1 / 2 days.
- Not Soham's: the DAB examples' access (service request; item -12); Aruna's multi-STTM set
  and pair_20 re-run (items -15 / -16); Arjun's refresh.

**Open, in order:**
-20. **DONE post260 (2026-12-17): the intermittent d1 CI failure** (FLAKE_LOG F1 - watch CI for a recurrence): `test_live_run_history.py ::
   test_fmapi_chat_reports_the_response_tokens` - "No module named 'databricks'" though CI
   installed databricks-sdk 0.30.0. Passes alone and beside test_databricks.py (skipped in
   d1 anyway); no test found that patches `sys.modules['databricks']`, `sys.path` or the
   import system. Next: the d1 suite as CI runs it (`-n auto --dist loadgroup -v`), in a
   worktree, repeated until it fails; the failing worker's earlier tests, bisected.
-19. **DONE post253 (2026-12-14, not deployed): no sideways scroll at 390 px** - Generate
   (hint-list `<code>` keys wrap) + Results with folds open (feed-card grid floor, found the
   same day); BUG_FIX_LOG post253. Next: ship to dev / staging on Soham's word.
-18. **DONE 2026-12-14: CodeGen's Usage page works in the unified agent** - Arjun refreshed to
   post252 (src tree = main), the page answers, a test run there left its record (1 run).
   Still to see: staging's first real run's record (counts only).
-17. **Tell the staging tester of the 2026-12-10 GATE_FAIL** (spaced ColumnName cells) that
   post249's "(use underscores)" choice is on staging - Soham, by message (drafted 12-10).
-16. **The unified agent runs post252 since 2026-12-14** (src tree = main 79d4a41). Aruna's rerun of pair_20's
   documents - WAITING; on a failure: the run card's error line + time, reproduce on her
   documents (mock, /tmp) first (§[H44]). The post243 tree 84adb718ffcb is unexplained.
-15. **One FRD + several STTMs -> ONE IIG + ONE DDL (Aruna via Soham, 2026-12-09) - ON
   STAGING (post245+).** `docs/acfc/MULTI_STTM_DESIGN.md`. App: "More STTMs for this FRD";
   CLI: `extract-sttm --frd-feeds-elsewhere` per STTM, then `generate --sttm A --sttm B`. A
   feed two STTMs map (shape b) is refused until a real example shows it. Next: Aruna's
   real FRD + STTMs set (Soham asks) -> Workspace `frd_sttm_pairs/pair_21` and a run.
-14. **Tell the clustering submitter (staging Feedback fb_20261208_212829) it is built
   (post241)** - Soham, by message (text drafted 2026-12-09); the page has no reply field.
-12. **DAB for Workflow runs (Nikshit, 2026-12-02) - ASSESSED, NOT BUILT** (on Soham's / the
   framework owner's written yes; design §[H37]): a per-feed `<FEED>_DAB_job.yml` template
   (Workflow runs only; the bundle YAML's permissions stay ACFC's). NEXT: access to the DAB
   examples (service request, 2026-12-11 WSR) + the written yes. Facts: state
   `codegen-state/notes/`. `environments/*.yaml` take no host / run_as keys yet.
-9. **Two confirmations for Lokesh** (the 2026-11-23 review): (1) does the framework expect
   the standard reject table in our DDL (post212 #18) or create it itself; (2)
   MandatoryColumnCheckRule (post214) beside NullCheckRule or instead. Revert lines in
   BUG_FIX_LOG post214 / post212.
-8. **Testers' re-runs, waiting:** post217-221 (on staging since 2026-11-23 / 24; the first
   tester - CLAUDE_HISTORY "Retired RESTART.md block (2026-12-03)"); pair_18's of post235 / 236.
-5. The 2026-11-23 review's leftover: fold the two archive label lists and post196 / 197's
   passes into READER_GENERALIZATION Phase 1.
-3. **The first tester (post214):** her 'STDdelta' vs our 'STDDelta'; the NullCheckRule overlap.
1. **The health review (2026-11-18):** (a) (c) (d) DONE; (e) merging `discover.header_key`
   and `frd_docx.label_key` CHANGES what FRD labels match - a pair-checked version, LATER.
2. **READER_GENERALIZATION (`docs/acfc/READER_GENERALIZATION.md`):** Phase 0 (27 replicas)
   and Phase 1 (post251) DONE - §[H44]. **Phase 2 step 1 BUILT post254 (2026-12-14):** the
   shadow for format / delimiter / frequency (`codegen.shadow`, off the run path; the doc's
   §5b has the 20-pair table). No output moved (20-pair check). WAITING on Soham: decisions
   4 (unbound section-wide cells) and 5 (strategy next, or cross-document) in §6; his review
   of the "shadow reads more" rows before any Phase 3 cut-over. No output change until Phase 3.
3. **Tracker:** #12 / #9 / #10 BUILT (post243 - tell the tracker); #14 (a DataTypeCastRule -
   reverses post171), #16 (no grand master for a Workflow run - changes post166), #3 (stage
   TBLPROPERTIES - Lokesh), #2 external tables (item 7) wait on ACFC.
4. **Small, mine:** a source header written only `Field` stays a question (a synonym only
   with more evidence).
5. **The Standard Abbreviation List v28 - ASKED (Lokesh, 2026-11-13)** + the standards docs
   (Workspace `standards_docs`). Waiting on it: NM-001, NM-004, NM-006.
6. **DL-006 (Soham's call):** raw files by `abfss://` vs a Unity Catalog volume - ask ACFC.
7. **Incident 2 (Lokesh):** external tables - property set, `LOCATION` format, which field
   marks a table external.
8. **PY-006 on feeds with many DATA_QUALITY_RULES rows** (pair_12) - Soham's call.
9. **DECIDED, do not re-raise:** the standard TBLPROPERTIES stay as post185 has them; the
   Naming Standards win for grand master names; pair_12 is a Workflow (WF_). Still open:
   reuse an existing grand master? + the NSP / HVR / DLK-vs-HDS questions (H23 draft).
10. **TDD training** (Venu): two TDDs in `rfc_samples`; training material only. Model
   comparisons: `docs/MODEL_COMPARISON.md` - stay on Opus (the vendor rule).
11. **A second standard table per stage table** (the 820 pair); rows 3 / 4 of the
   delegation workbook (need the EXPLAIN-only rule changed); NO_OF_CYCLE_PER_DAY "1" on
   pairs 11 / 12 - Soham's calls.
12. **`codingapp` deploy** (bootstrap patch imported) - on Soham's word, last in a session.
13. The STTM cell locator step 3; BSA questions (pairs 05 / 11 DQ sheet, pair_12 recycle);
   the Apps stop / start schedule.
14. **DONE 2026-12-17: AGENTS.md trimmed in place** (Soham's choice - every rule kept, the
   November split test's reasoning stands): 340 -> 325 lines, -8% words; the 42 removed
   back-stories verbatim in CLAUDE_HISTORY "AGENTS.md trim 2026-12-17". ~200 is not
   reachable without moving rules out - not to be re-raised without a new reason.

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
- **Chromium step stops on a 404** (2026-11-30, 2026-12-14: the image's apt index goes
  stale): automatic since ea2617c (2026-12-14) - `dev_bootstrap.sh` points `APT_CONFIG` at a
  user-owned index under `/tmp/apt` and refreshes it once per reset. If it still 404s:
  `rm -rf /tmp/apt` and re-run `scripts/dev_bootstrap.sh` (`set -e` skips the hooks and the
  branch switch after a failed step).

- **Venvs** via uv (pip's isolated pyspark build failed 2026-10-23):
  - `uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e
    ".[dev,ui,live,databricks]"`;
  - `.venv-d1` the same with `-e ".[dev,databricks]" -c constraints/acfc_d1.txt`.
- **OAuth:** the login's `localhost:8020` callback listens IN the container, so CLAUDE
  starts the login with Bash `run_in_background` - never hand Soham a command to type
  with `!` (it blocks, and a `<host>` placeholder pasted into a shell is a redirect: it
  failed that way 2026-12-07 and 2026-12-08). `scripts/dev_bootstrap.sh` prints the
  command with the DEFAULT profile's host filled in (`mkdir -p /tmp/cgs` first). Soham
  opens the printed URL and pastes back the `localhost:8020/?code=…` URL; Claude `curl`s
  it inside the container. A code only works for the login that issued it.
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

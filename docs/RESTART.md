# Restart here — current state

Where the work is now. Update this file at the end of a session; when a block stops
being current, move it to `docs/CLAUDE_HISTORY.md` (rules still in force go to
`AGENTS.md`, the rules file - `CLAUDE.md` until 2026-11-03). What each version did: `CHANGELOG_ACFC.md`.

## Open now (2026-12-30): the unified agent's one PR into its Azure DevOps `main`

The unified agent's source now lives in ACFC's Azure DevOps repo (Rama owns it; Arjun handed it over). Its
CodeGen part was worked on branch `soham_dev` there (not in this repo): C49-C53 of that repo's own
change list, renumbered C52-C56 when Arjun's `arjun_dev` (his C48-C51: the data root moved to a Shared
Workspace folder, the audit job in the bundle) was merged in - ONE PR, `soham_dev` -> `main` (#19183),
Arjun's own PR abandoned. State at close: PR open, waiting for approvals; nothing deployed by it yet.
- **Read first in a new session:** `soham_merge_pack/after_deploy/README.md` in Soham's Workspace home
  (the client-side detail: branch heads, the backup, the four steps after the pipeline deploys, what is
  still open for Rama / an admin). The same folder holds `catchup.py` and the data check's listing.
- **Once Soham says the PR is merged:** run that README's steps (catch-up copy old data folder ->
  Shared, `datacheck.py after`, the live checks), then record the deploy in that repo's HISTORY.
- **Gotchas learned:** that `main` was SQUASH-merged once, so a branch cut from the squashed branch
  showed 30 false conflicts - fixed with `git merge -s ours origin/main` after proving `main`'s tree
  equals the branch's starting commit. That `main` allows ONLY squash merges (its admin's rule): after a
  merge the branch is deleted and new work is cut fresh from `main` - never keep building on a merged
  branch. A `git merge ... || true` in a script hides a merge that never started: check `MERGE_HEAD`
  (and the whole tree's hashes) before committing.
- In this repo: `59910f4` (a test's temp path named a developer's account) is pushed on feature; the
  mirror there loses its last pointer to Soham's account at the next `main` merge + refresh.

## Close 2026-12-31: post270 on main; CodeGen now lives in the unified repo (from its C57)

- **post270** (a finished run's held-back feed no longer reads as a dead end; UI copy only,
  BUG_FIX_LOG post270): feature `f4c1ea0`, main `e7c6a2f` (identical-tree merge, 2026-12-31).
  Staging NOT redeployed (still post269, STOPPED); dev STOPPED (post252).
- **Unified repo (Azure DevOps, Rama's): CodeGen's home from its C57 on** (agreed 2026-12-31 with
  Arjun's Claude; Soham hands CodeGen over to the people working there). Its `code-gen-agent/`
  is its own source, edited there; `refresh.py` retired (their C59); this repo = the reference.
  CodeGen's suites (both venvs, run from INSIDE `code-gen-agent/`) + vitest are required before a
  PR touching it (their docs; not in their pipeline - it only deploys via a shared template).
  Checked on a copy with C57: .venv 3217 passed / 63 skipped, .venv-d1 2802 / 148, vitest 326;
  4 tests skip only there (need `code-gen-agent/` as its own git checkout - expected).
- **Their C57** = CodeGen post270 (PR `soham_c57_codegen_post270` -> main, auto-complete, waiting
  for approval at close; base main `3f568e0`). Built OUTSIDE the Git folder (its web terminal has
  no node / gh / app deps): a copy of the folder (export-dir, `.git` included - a partial clone:
  `GIT_NO_LAZY_FETCH=1`, blobs only once fetched there), `refresh.py codegen`, build + smoke 84/84,
  applied in the web terminal as a pre-image-checked patch (Workspace `soham_merge_pack/post270/`).
  After it deploys: `/codegen/api/health` = post270, then record the deploy in their HISTORY.
- **#19183 deployed** (2026-12-30 19:58 UTC): its after-deploy steps run 2026-12-31 - catch-up:
  nothing to copy (old folder unchanged since 12-30 16:57 UTC); `datacheck.py after`: nothing lost
  (582 records); live checks pass (pages 200, Shared data root, five usage admins).
- **Queue in their repo:** Arjun's C58 (Code Review scopes) + C59 (agent folders are own source),
  fresh branch from main after C57; then **C60 = ours: the `dev` (sandbox) target's own data_root**
  (Rama and Arjun said yes: today the sandbox's Code Review writes into production's
  `codereview/app_data/`). `databricks.yml` allows one data_root on purpose (the build rejects a
  per-target value): C60 changes `build.py` / `datafolder.py` / smoke for it; the sandbox's service
  principal needs CAN_MANAGE on the new folder (an admin, Share dialog). Sandbox test: `bundle
  deploy -t dev` + `bundle run acfc_unified_agent -t dev` in `acfc-unified-agent/`, stop it after.
- Gotchas: a command pasted into the web terminal breaks on a long line (give a script in the
  Workspace + one short paste line); the web terminal's cluster stops after 60 min idle.

## Start here (2026-12-23 close - feature = post269 + docs; staging = post269; the unified agent = post269; dev = post252, STOPPED)

**Who uses the agent: a data engineer, not a BSA** (AGENTS.md "Purpose").

- **staging `codegen-agent-staging` = post269** - `main` 25e8d89 (the identical-tree merge of
  feature, 2026-12-21 20:01 UTC), deployed 2026-12-21 20:02 UTC by the session that merged it
  and not recorded (found 2026-12-22 by `apps list-deployments` + `/api/health`). Every App
  is also REDEPLOYED each morning ~08:40 UTC (same commit; staging and the unified agent,
  2026-12-16..22) - `apps get`'s deploy time is that restart: `tools/check/status.sh` shows
  when the commit first went live. New for testers since post257: `codegen run` (post262-263), STTM only - DDL +
  log, the App's checkbox, the load draft (post264-268), the User manual PDF (post269).
- **dev `codegen-agent` = post252** (43a86f9, 2026-12-11), STOPPED - starting it bills
  compute (Soham's call).
- **The unified agent `acfc-unified-agent`** (Arjun's) = **post269** - its CodeGen copy
  refreshed 2026-12-23 19:27 UTC, deployed 19:30 UTC (SUCCEEDED; version read from the copy's
  pyproject, status.sh shows no health there). Its Usage records (post252 on): 4 runs, 2 users
  (Soham + one other), the last 2026-12-15 - none on post269 yet.
- **feature `feature/multi-table`** = post269 + ca362ed (AGENTS.md -> pipeline.md: the code /
  test gotchas moved verbatim) + the hand-off + the workflow tools (status.sh, live_since.py,
  oauth_login.sh, ship.sh's no-redeploy + "Deployed:" line, the pre-push suites guard, the
  `pgrep -f` / `pkill -f` PreToolUse guard). Suites on ca362ed: `.venv` 3187 / `.venv-d1`
  2772, frontend 325, ruff clean. No wip branches.
- **First check after a reset:** `~/bootstrap`, then `tools/check/oauth_login.sh start`
  (Soham opens the URL, pastes back the `localhost:8020` one, `... finish '<url>'`), then
  `tools/check/status.sh` (what each App runs and since when, branches, CI). Every session:
  status.sh before saying what runs where.
  `npx` is missing here: `node node_modules/typescript/bin/tsc -b` /
  `node node_modules/vitest/vitest.mjs run` (verify.sh does it right).
- **Pair check = pairs 1-20** (pair_19 / pair_20 = the unified agent's two Feedback pairs,
  Workspace `frd_sttm_pairs/` + READMEs): 8 PASS_WITH_OPEN_INPUTS, 10 NEEDS_ANSWERS, 2 FAIL.
- **STTM only (EDH 2.0 / BSL, post264-268):** inputs (Workspace, Soham's home): EDH 2.0 =
  `EDH2.0_STTMS/EDH2.0_STTMS` (19 xlsx), BSL = `BSL_STTMs/BSL_STTM` (7 xlsx) - client files,
  /tmp copies only. GOLD_STTM_SHAPE §1-§8 = ONE workbook of 2026-10-20 (stale); §10 re-checks
  §7 on the 19. The manual = Workspace `code-gen-agent-documentation_post269.docx`; after a
  .docx change: rebuild the PDF (`tools/docs/build_user_manual.py`) + `npm run build`.
- **Pipeline entry (`codegen run`, post262):** `docs/acfc/PIPELINE_ENTRY_DESIGN.md` (step 2 =
  the Databricks job task, step 3 = an HTTP endpoint only on a caller's ask; no caller yet).
- **The unified agent's folder:** Soham has Can Manage on `/Workspace/Users/<arjun>/
  acfc-unified-agent`; its CodeGen Feedback is under `acfc_unified_agent_data/codegen/outputs/
  app_feedback/` (client text: chat + /tmp). It serves its OWN copy of CodeGen, refreshed by
  its `unified/refresh.py codegen` (clones our `main`, or `--ref <sha>`; Arjun commits +
  deploys). Its Usage page: CodeGen's needs no patch there.
- **Feedback pages:** staging `app_feedback/`; the unified agent's. Neither has a reply
  field; staging has no feedback admins (D9).
- **Other workspaces (A2 / PR): Genie Code**, run by Soham there, read-only prompts
  (CLAUDE_HISTORY §[H36]); client values go to the STATE folder's `codegen-state/notes/`.
- **Browser checks of a deployed App:** `tools/check/ui_walk.cjs` / `ui_run.cjs`, and
  `tools/check/app_gate.py <app>` (`CODEGEN_BEARER` + the Chromium env from "Browser checks"
  below; pipe through `mask.py`). Local mock App: `tools/check/serve_local.sh`; 390 px:
  `tools/check/ui_overflow.cjs`; STTM-only screen: `tools/check/ui_sttm_only.cjs`.
- **The tools:** `tools/check/mask.py` for EVERY diagnostic over client files (run it with
  `.venv/bin/python -I`); `tools/check/msttm_shape.py`; `tools/check/tree_variants.py`;
  `tools/check/run_vs_harness.py`; `tools/check/robustness/run.sh`; `tools/check/reach/`.
- **The efficiency sheet** = Workspace `STTM_to_Artefacts_Agent_Delegation (1).xlsx`; the
  time survey = Workspace `codegen_time_survey/CodeGen_time_survey.xlsx`.
- **Testers' documents** (staging uploads, `/Workspace/Users/<me>/codegen/inputs/
  codegen-agent-staging/uploads`): mock only, /tmp, delete after. Tracker: `tools/tracker/`.
- **Docs out:** decks = Workspace `presentations/codegen_agent/` (`tools/deck/`); the WSR's
  CodeGen lines: `tools/deck/wsr_codegen.py`; model comparisons = `docs/MODEL_COMPARISON.md`.
  Soham's daily update = "MM/DD/YYYY Updates:" (what he did TODAY) + "MM/DD/YYYY Action
  Items:" (the NEXT WORKING DAY; a Friday's are the Monday's), his voice, plain lines, HIS
  work only.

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
-23. **DONE 2026-12-23: the unified agent = post269** (Arjun refreshed + deployed).
-26. **The rest of the repo vs the static denylist:** prose, skills, README, AGENTS.md
   and the scrub tools done 2026-12-22 (700ee82 + d24b5c7). Left: `app.yaml` (25 hits, functional -
   decision owed), 12 test files (136) + 2 fixture contracts (8), byte-pinned - alias them
   test by test (`tools/check/alias_terms.py`, a deliberate snapshot change), then widen
   the scrub test's roots? Soham's call. 9 hits in 3 docs are resource names, kept.
-25. **DONE 2026-12-22 (Soham: "Triage"): the scrub ledger caught up with the volume's
   denylist.** Of 72 new hits in 24 tracked files: 11 files deleted (the 10-08 review
   deliverables, the retired insert SQL, a stray table-creation .txt), the two pair-group
   index .csv files MOVED to the state volume + the Workspace state copy (`iig_goldens/`,
   byte-checked; `tools/iig_keys.yaml` `state:` entries, `build_goldens.py` defaults), 2
   prose terms aliased `<client-term>`, the root `IIG test cells.xlsx` untracked (kept
   local); the rest (23 pairs, all terms tracked src/ config/ tools/check already spell)
   rebaselined - 29 ledger rows. `verify.sh` now loads the list when the copy exists and
   says so. Still Soham's: git HISTORY keeps every removed file (a purge = a history
   rewrite + force-push, against the branch rules); a D1 checkout that scores IIGs needs
   the index on its state root (it is there now).
-24. **Workflow review (2026-12-22): 1, 2, 3, 4, 5, 6 built.** (3) =
   `.claude/hooks/client_term_warn.py` (PostToolUse, Bash: a denylist term in the output
   -> a warning naming only counts / line numbers); (6) = `tools/check/drafts.py`
   (Workspace `codegen-state/notes/drafts/`, /handoff lists them). The daily ~08:40 UTC
   redeploy of every App is Soham's (2026-12-22: "me").
-22. **STTM only, open asks (2026-12-21):** (a) the Nikshit message with only GOLD_STTM_SHAPE
   §10's OPEN items (SCD2 / SK mechanics, MERGE keys, default join type, a blank SCD2 cell,
   the 2,075 `No mapping` rows, structured criteria) - Soham sends; (c) BSA: the BSL
   workbook with only `(View)` names, and are hidden sheets in scope (11 BSL / 49 EDH
   tables). Re-check post263 (several STTMs) on Aruna's real set when it comes (item -15).
-21. **The 12-15 tester run stops on `feeds[n].audit_columns`** (a document gap); offering
   the framework's three audit columns as a one-click suggestion is a REQUEST (needs a
   written yes).
-17. **Tell the staging tester of the 2026-12-10 GATE_FAIL** (spaced ColumnName cells) that
   post249's "(use underscores)" choice is on staging - Soham, by message (drafted 12-10).
-16. **The unified agent runs post269 since 2026-12-23** (Arjun). Aruna's rerun of pair_20's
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
14. **AGENTS.md:** trimmed in place 2026-12-17 and its code / test gotchas moved verbatim to
   `.claude/rules/pipeline.md` 2026-12-22 (324 -> 312 lines). Left for Soham: move the suite /
   pair-check MECHANICS (what verify.sh / pair_check.sh already do) to PROCEDURES.md
   (~15-20% more; the rules stay) - his call. ~200 is not reachable without moving rules out.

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

- **Venvs** via uv (pip's isolated pyspark build failed 2026-10-23): `scripts/dev_bootstrap.sh`
  builds both (`.venv` = `dev,ui,live,databricks,deck`; `.venv-d1` = `dev,databricks` with
  `-c constraints/acfc_d1.txt`) - re-run it rather than installing by hand.
- **The OAuth login installs Databricks skills** unless `aitools` auto-install is off
  (2026-12-22: 18 `databricks-*` skills, their descriptions on every request).
  `scripts/dev_bootstrap.sh` turns it off BEFORE the login (the setting is in HOME, so
  every reset). If it says it failed: after the login, delete the skill dirs whose mtime
  is the login's minute (keep the bootstrap's 14 and the template's).
- **OAuth:** the login's `localhost:8020` callback listens IN the container. Claude runs
  `tools/check/oauth_login.sh start` (detached; host from the DEFAULT profile - a typed
  `<host>` placeholder is a redirect, 2026-12-07 / -08) and gives Soham the URL it
  prints - never a command to type with `!`. Soham pastes back the `localhost:8020/?code=…`
  URL; Claude runs `tools/check/oauth_login.sh finish '<url>'` (delivers it, waits, checks
  `current-user me`). A code only works for the login that issued it: after a failed
  finish, `start` again. `oauth_login.sh check` = is the profile usable.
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

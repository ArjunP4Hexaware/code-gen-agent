# Restart here — current state

Where the work is now. Update this file at the end of a session; when a block stops
being current, move it to `docs/CLAUDE_HISTORY.md` (rules still in force go to
`AGENTS.md`, the rules file - `CLAUDE.md` until 2026-11-03). What each version did: `CHANGELOG_ACFC.md`.

## Start here (2026-12-10 close - dev + feature = post248, staging = post247; dev STOPPED)

**Who uses the agent: a data engineer, not a BSA** (AGENTS.md "Purpose").

**First check:** after a reset: `~/bootstrap` (clones `feature/multi-table`), then the
OAuth login (recipe below: Claude starts it IN THE BACKGROUND, Soham pastes back the
`localhost:8020` URL at once). A restored checkout comes back on `main`: read RESTART AFTER
the bootstrap. `git fetch` - `origin/feature/multi-table` = **post251** + docs (2026-12-10: post249 the
column-name choice, post250 App cell answers - both on staging; 2026-12-11: post251 the
statement extractor, measuring only, deployed: not yet);
no wip branches.
- **staging `codegen-agent-staging` = post247** (main 2119149, 2026-12-09, the identical-tree
  merge; health 0.5.8.post247, smoke green) - post248 is CLI-only, no staging rush.
  **dev `codegen-agent` = post248** (dafbdc5, 2026-12-10, health 0.5.8.post248, smoke
  green), STOPPED after the ship (Soham's word; starting it bills compute - right after
  `apps start` the API needs ~1 min before `ship.sh` sees it).
- **What 2026-12-10 shipped (CLAUDE_HISTORY §[H44]):** post248 = the CLI's `--config`
  default works outside the checkout root (reach 0); tests only: the shape corpus's `pair`
  / `chain` reader kinds + 6 replicas (15 in all). Suites 3027 / 2647.
- **Pair check = pairs 1-20** since 2026-12-09 (pair_19 / pair_20 = the unified agent's two
  Feedback pairs, Workspace `frd_sttm_pairs/` + READMEs). The 20-pair check (post244+): 8 PASS_WITH_OPEN_INPUTS, 8 NEEDS_ANSWERS, 2 GATE_FAIL, 2 FAIL.
- **The unified agent `acfc-unified-agent`** (Arjun's): Soham has Can Manage on its Workspace
  folder (`/Workspace/Users/<arjun>/acfc-unified-agent`, 2026-12-09) - its CodeGen Feedback is
  under `acfc_unified_agent_data/codegen/outputs/app_feedback/` (client text: chat + /tmp).
  It serves its OWN copy of CodeGen (post232), refreshed by its `unified/refresh.py codegen`
  (clones our `main`, mirrors it in, builds, smoke-tests; Arjun commits + deploys). The App
  UI / API still answers our OAuth token with sign-in / 401.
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
- **Docs out:** the user manual = Workspace `code-gen-agent-documentation.docx`; decks =
  Workspace `presentations/codegen_agent/` (`tools/deck/`); model comparisons =
  `docs/MODEL_COMPARISON.md`. Soham's daily update = "MM/DD/YYYY Updates:" (what he did
  TODAY) + "MM/DD/YYYY Action Items:" (the NEXT WORKING DAY; a Friday's are the Monday's),
  his voice, plain lines, HIS work only.

**Decisions for Soham (the Friday list, 2026-12-04, updated 2026-12-09; /handoff replaces it
each Friday).** Each: what - my recommendation - age. Older than two weeks: re-ask or drop.
- D1 Re-ask Lokesh: the Abbreviation List v28 + standards docs (item 5) - re-ask once, else
  drop - 26 days.
- D6 DL-006 (item 6): ask ACFC abfss vs a UC volume - recommend ASK (with Lokesh's two) - 3+ weeks.
- D7 Lokesh's two confirmations (item -9) - re-send with D1 / D6 as one message - 16 days.
- D8 Testers' re-runs of post217-221 + post233 (item -8) - one nudge - 16 days.
- D9 Feedback admins (item -4): the addresses for `feedback_admins.txt` - 16 days.
- D10 PY-006 on pair_12 (item 8), NO_OF_CYCLE_PER_DAY "1" on pairs 11 / 12 (item 11) -
  recommend LEAVE AS IS until a tester reports it - 3+ weeks.
- D12 `codingapp` deploy (item 12) - recommend at the next quiet session end.
- D13 DECIDED 2026-12-09: the multi-STTM combined set is named after the FRD.
- DONE 2026-12-09: D2 (post240), D3 Phase 0 / D4(c)(d) / D5 (post242 / 243), D11 (dev stopped).
- Not Soham's: the DAB files (Rama, item -12); the unified agent's refresh (Arjun, item -16).

**Open, in order:**
-17. **A staging GATE_FAIL, 2026-12-10 13:40 UTC (live, `demo_20261210_133935`; the run
   was cleared after, no Feedback filed).** Reproduced mock on the uploads (the 13:39 FRD +
   STTM, feed 3's file format answered csv): GATE_FAIL, feed 3 of 3, `ddl_identifiers` 60
   + `ddl_parses`. Cause: the STTM's third mapping sheet states 30 of 35 ColumnName cells
   WITH SPACES in both layers (the layout is right: every role on a `ColumnName` header;
   all 30 are identifiers once spaces -> `_`). By design (the agent never rewrites a name):
   back to the BSA. BUILT as post249 (Soham's yes: one choice per feed, "(use
   underscores)"); post250 fixed the App dropping inline cell answers (found building it).
   Next: ship (dev, then staging on Soham's word); tell the tester (text drafted).
-16. **The unified agent runs post247 (Arjun deployed it 2026-12-10;** health src_tree
   ad44723a2ea8 = post247's / main's `src` tree exactly). Aruna asked to rerun pair_20's
   documents (Soham, 2026-12-10) - WAITING; on a failure: the run card's error line + time,
   reproduce on her documents (mock, /tmp) first. Arjun's three "demo FRD contract not
   found" strings: only `metadata_sheet.py`'s is on the run path (post247's fix); the
   `demo_sources.py` one is the offline `demo-source-files` CLI, the `input_requirements.py`
   one a non-raising info-endpoint reason. The post243 tree 84adb718ffcb is still
   unexplained (BUG_FIX_LOG post243; `tools/check/tree_variants.py 84adb718ffcb <ref>`).
-15. **One FRD + several STTMs -> ONE IIG + ONE DDL (Aruna via Soham, 2026-12-09) - ON
   STAGING (post245+).** `docs/acfc/MULTI_STTM_DESIGN.md`. App: "More STTMs for this FRD";
   CLI: `extract-sttm --frd-feeds-elsewhere` per STTM, then `generate --sttm A --sttm B`. A
   feed two STTMs map (shape b) is refused until a real example shows it. Next: Aruna's
   real FRD + STTMs set (Soham asks) -> Workspace `frd_sttm_pairs/pair_21` and a run.
-14. **Tell the clustering submitter (staging Feedback fb_20261208_212829) it is built
   (post241)** - Soham, by message (text drafted 2026-12-09); the page has no reply field.
-12. **DAB for Workflow runs (Nikshit's request, 2026-12-02) - ASSESSED, NOT BUILT** (build on
   Soham's / the framework owner's written yes). **2026-12-03, Rama:** the bundle YAML holds
   the permissions - no whole bundle; a downloadable per-feed template listed as "DAB
   config". Proposed: `<FEED>_DAB_job.yml`, Workflow runs only, job name + project /
   process_name from the feed, the rest cited constants / `${var.*}`. NEXT: the location of
   the files Rama sent Soham + Soham's written yes (CLAUDE_HISTORY §[H37]). Shape + workspace
   facts: state `codegen-state/notes/` (client terms). Likely ~1 version: a job-file
   template + a parse / shape gate check; generated only when the orchestrator is
   workflow. `environments/*.yaml` take no host / run_as keys (extra=forbid) - add with it.
-9. **Two confirmations for Lokesh** (the 2026-11-23 review): (1) does the framework expect
   the standard reject table in our DDL (post212 #18) or create it itself; (2)
   MandatoryColumnCheckRule (post214) beside NullCheckRule or instead. Revert lines in
   BUG_FIX_LOG post214 / post212.
-8. **post217-post221 testers' re-runs** (on staging since 2026-11-23 / 24) - waiting on the
   first tester's reply (CLAUDE_HISTORY "Retired RESTART.md block (2026-12-03)").
-13. **The pair_18 tester's re-run** of post235 / 236 on staging - waiting.
-5. The 2026-11-23 review's leftover: fold the two archive label lists and post196 / 197's
   passes into READER_GENERALIZATION Phase 1.
-4. **Feedback admins on staging:** `feedback_admins.txt` in the staging state root (D9).
-3. **The first tester (post214):** her 'STDdelta' vs our 'STDDelta'; the NullCheckRule overlap.
1. **The health review (2026-11-18):** (a) (c) (d) DONE; (e) merging `discover.header_key`
   and `frd_docx.label_key` CHANGES what FRD labels match - a pair-checked version, LATER.
2. **READER_GENERALIZATION (`docs/acfc/READER_GENERALIZATION.md`):** Phase 0 started
   (post243: `tests/shape_corpus.py`, 9 replicas + the catalogue check; 2026-12-10: + the
   `pair` and `chain` reader kinds and 6 replicas - post156 180 183 189x2 209; 7d4c75d: +
   reader kinds workbook / sttm_ir / sttm_contract / stated / frd_content and 7 replicas -
   post225 228 229 118 57x2 84; dff29aa: + post160 161 176 227 - Phase 0 COMPLETE, 27
   replicas, MISSING = post174 only, no document shape). **Phase 1 DONE (post251,
   2026-12-11):** `codegen.statements` (not on the run path) + `tools/check/statements.py`
   + `tools/check/reach/statement_coverage.py`; corpus: every stated value a statement (9
   derived values pinned, `tests/test_statement_coverage.py`); 20 real pairs: 99% (48557 /
   48707; 150 missing - top fields: naming quotes, file patterns, source system, delimiter,
   precision, field_count: derived / normalised values). Next: Phase 2 (shadow resolver:
   field vocabulary in config + one binding + one conflict policy -> a second contract,
   diffed field by field on the 12-pair check) - its first step is the field vocabulary
   for the single-value FRD fields (format, delimiter, frequency, strategy). Changes no
   output until Phase 3.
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
10. **TDD training** (Venu): two TDDs in `rfc_samples`; training material only.
11. **A second standard table per stage table** (the 820 pair); rows 3 / 4 of the
   delegation workbook (need the EXPLAIN-only rule changed); NO_OF_CYCLE_PER_DAY "1" on
   pairs 11 / 12 - Soham's calls.
12. **`codingapp` deploy** (bootstrap patch imported) - on Soham's word, last in a session.
13. The STTM cell locator step 3; BSA questions (pairs 05 / 11 DQ sheet, pair_12 recycle);
   the Apps stop / start schedule.
14. **AGENTS.md is ~330 lines** (target ~200): move procedures to skills / `.claude/rules/`
   in a quiet session.
15. **Model comparisons:** `docs/MODEL_COMPARISON.md` - stay on Opus (the vendor rule).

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

# CodeGen / Data Engineer Agent — working notes

**This file holds rules and orientation only — keep it that way.** It is the rules file
for every coding agent on this repo (Claude Code, Codex, ...): it was `CLAUDE.md` until
2026-11-03, renamed so Codex reads it; older notes that say "CLAUDE.md" mean this file.
Session state goes elsewhere:
- **Where the work is now** (state, next up, open items, container recipes):
  `docs/RESTART.md` — read it first, update it at the end of a session.
- **What each version did:** `CHANGELOG_ACFC.md`.
- **Older notes, verbatim:** `docs/CLAUDE_HISTORY.md` (§[H2]–§[H35], one per session; §[H9] = everything
  this file carried before the 2026-10-23 clean-up, §[H10] = retired RESTART.md blocks).
  The pre-clean-up file itself: `git show fa79a28:CLAUDE.md`.

**Who you work with:** Soham (GitHub `SohamBHexaware`) leads the project, decides,
deploys and is the dev App's only user. Talk to him directly ("you"), keep answers short
and plain, and give ELI5 versions of things he relays to PMs. Text he will send on to
others (Venu, Nikshit, the BSA ...) is written in his voice, as plain paragraphs he can
paste into Teams as is - never `>`-quoted (2026-11-18: he had to strip each `>` by hand).

A new rule earns a line here only if it stays true across sessions; a dated "after postNN"
note goes in RESTART.md and then into the history, never here.

## Purpose & pipeline position

Generates Databricks ingestion artefacts (DDL, the IIG metadata workbook + its insert SQL,
optionally a PySpark + Delta notebook) from an FRD + STTM pair, optionally with a Vendor
Data Dictionary. It is the **second agent** of the three-agent AI-in-Engineering program at
AmeriHealth Caritas (ACFC): FRD→STTM → **CodeGen** → Code Review. BRD→FRD and SQL
Optimization were dropped (2026-08-21) — do not build them or depend on them.

**Who uses it: a DATA ENGINEER, not a BSA** (Soham, 2026-11-19) - hence its name, the
CodeGen Data Engineer Agent ("codegen agent" for short). The data engineer runs it on an
approved FRD + STTM, answers its questions, reviews its outputs (the IIG review copy
included) and takes them on to deployment. Write questions, review notes, docs and
manuals for that reader; the BSA owns the documents (a question about what a document
means goes to them), not the App.

**Where this runs:** Hexaware builds, ACFC rebuilds. This repo is the reference
implementation; the production agent is rebuilt inside ACFC from the contracts, config and
docs — anything not re-derivable from those does not survive the hand-off. ACFC runs it
as the Databricks App `codegen-agent` and through the container harness (`docs/RESTART.md`).

## Rules that never bend

- **Two-layer trust.** Layer 1 is deterministic Jinja2: everything derivable from the
  inputs, byte-stable, every file stamped with a provenance banner (input names +
  sha256). Layer 2 is the LLM: only free-text `validation_rules` the compiler classifies
  as `unmapped` reach a model; its output lands in a review artefact
  (`<feed>/candidates/candidates.json`), never in generated code, and every citation
  must appear verbatim in the input text. Candidates never affect the verdict.
- **A value not transcribed from an input is a bug, however plausible.** Every cell /
  column / DDL value comes from an input document, a cited config constant, or an answer
  the user gave; the rest stays blank AND flagged. Never synthesize a mapping to make a
  diff close (the 2026-09 Genie episode: the documents answered it). **A production
  IIG is training and scoring material, never a value source** (Soham, 2026-11-05: users
  bring an FRD + STTM, not a prod IIG): a convention may be LEARNED from the corpus and
  proven on pairs it was not learned from; a constant copied from one pair's prod IIG is
  this bug (post177 removed post102's Daily masters). **A TDD (the RFC's technical design
  document) is the same: training material, never a value source** - the agent's inputs
  are the FRD, the STTM and a VDD (2026-11-09: only two TDDs exist in `rfc_samples`).
- **Citation rule:** every conflict / assumption / confirm item and provenance note quotes
  the exact FRD field or STTM cell it rests on (models enforce non-empty citations; tests
  assert them). Layer scope comes from Load Strategy, never from which schemas a Target
  Schema block names.
- **Never invent IDs.** PIPELINE_ID, PARENT_PIPELINE_ID, GROUP_ID and the other
  framework-assigned IDs (`always_blank` columns; the run's `_LOG.md` lists them) are
  assigned by the client's framework or by client instruction — the agent leaves them
  blank. The one exception (Soham, 2026-11-04, post166): under
  `placeholder_pipeline_ids` the IIG WORKBOOK shows placeholder PIPELINE_IDs that only
  show the flow (grand master 0 with a blank parent - NULL, Soham's decision, not 0 - master 1, children on, parent =
  their master), flagged `iig_placeholder_id`; no other artefact carries them
  (`metadata_inserts.sql` is retired, post194). Connection IDs come from the environment profile, never guessed. A `SYN_`
  template is never written.
- **The agent never creates tables, never runs jobs, never writes back** beyond the
  confirm-gated artefact publish. The only SQL the Databricks seam may send is `EXPLAIN`
  (`codegen.databricks.explain` enforces the prefix; it wakes the warehouse = DBU spend).
  Job parameters carry IDs the wrapper resolves, never inline SQL.
- **Client documents.** A live run sends document content to the model API. Runs on
  the deployed App are allowed without a per-run ask (Soham, 2026-11-02) - report the
  pair, outcome and counts only; a live CLI / harness run on client pairs outside the App
  still follows the client-document process; mock runs need none. Real client documents (and `IIG test cells.xlsx`) are read in place,
  outputs go to a scratch dir, and only SCORES are reported — never copy client names or
  values into the repo, commits or replies. A diagnostic over client files - or workspace metadata: job / bundle / notebook names, 2026-12-02 - masks WHOLE names
  (`s/[A-Za-z0-9_]+/w/g`), never prints profile keys or file names raw - client file names
  contain SPACES, so a mask on `[^ ]+\.docx` leaks them (2026-11-23): mask every word of the
  line (or every word not found in the repo's own `src/` / `config/` / `tools/check/` -
  those are already public; 2026-11-24, tools/check 2026-12-04), or print counts only. An answer KEY is client text too
  (`<sheet>/<layer>/<role>` and `sheets[...]` keys carry the STTM's sheet name): print
  its pattern (`[n]` for indices, the sheet masked), never the key raw (2026-11-24). Pipe
  such output through `tools/check/mask.py` (`mask_line` in a script) - never a hand-written
  `sed` mask (2026-12-01). `scripts/scrub_check.py` must report zero NEW
  hits over tracked files (`docs/acfc/LEAK_LEDGER.md` holds the known ones;
  `tests/test_tracked_scrub.py`). Client terms never in the repo — the leak gate
  (`codegen.leakgate`) reads its denylist from the state volume.
- **Anthropic is the sole model vendor.** Claude via the Databricks Foundation Model API
  is a transport, not a vendor change. The Claude 4.8 / 5 families reject sampling
  parameters (`temperature` / `top_p` / `top_k` → 400): no temperature knob, and live
  output is inherently non-deterministic.
- **No secrets in the repo, ever.** Credentials only via environment / `.env`
  (gitignored; `.env.example` names them). Offline by default: tests and dry runs pass
  with zero credentials and zero network.
- **Byte-stable output:** no timestamps or randomness in generated files (`extract-sttm`
  takes `--generated-date`; workbooks via `stable_workbook_bytes`). Snapshots
  (`tests/snapshots/notebook_mode.json`, the pair-1 golden) are regenerated deliberately,
  never casually.

## Working rules

- **Branches:** `feature/multi-table` = all current work. `main` = the STABLE branch the
  data engineers' test App `codegen-agent-staging` deploys from (since 2026-11-03, when
  its tree was made identical to post164): it moves ONLY on Soham's word, and then as one
  merge commit on top of `main` whose tree is feature's (`git commit-tree
  <feature>^{tree} -p origin/main -p <feature>`, pushed as a fast-forward) - never a
  force-push, never a casual merge. `feature/iig-first` = the old demo branch
  `codegen-watch` pulled — never merge into it without Soham's word. `backup/ddl-only` =
  DDL-only fallback. `staging` is untouched since the feature branches were cut; nothing
  merges anywhere without Soham's word.
- **Others push to this branch from ACFC:** `git fetch` and rebase before work, never
  force-push.
- **Never chain an edit script with `commit --amend` / `push`:** run it, check it, then
  commit (a failed patch once pushed a PENDING BUG_FIX_LOG entry, 2026-11-18).
- **Stage files explicitly, never `git add -A`.** Gitignored local-only files (never
  stage): `docs/acfc/denylist_local.txt`, `PROJECT_HANDOFF.md`,
  `CODEGEN_INDEPENDENT_REVIEW.md`.
- **Versions:** bump with `python scripts/bump_version.py` (pyproject + the
  `codegen-version-marker` in requirements.txt move together) whenever `src/` changes —
  the App caches its env on requirements.txt and `/api/health` must never name two trees
  with one version. The next version is the last `CHANGELOG_ACFC.md` entry + 1, never
  from a prompt. Docs-only pushes need no bump. The pre-push guard is
  `scripts/git-hooks/pre-push`; `scripts/dev_bootstrap.sh` installs it next to this
  container's global hooks (CI runs it too).
- **Other workspaces are out of reach from this container:** it runs as an App in workspace
  `4812116803419068`, and another workspace refuses its calls even with a valid login
  ("Cert validation failed ... trusted workload checks did not pass", seen 2026-11-03) -
  a security policy: never route around it; ask Soham to look in that workspace's UI, run
  the CLI from his own machine, or run a read-only Genie Code prompt there (2026-12-02;
  the values it returns go to the state folder, never git).
- **Pushing / deploying / the App's identity and grants / gotchas:** `docs/PROCEDURES.md`
  (moved verbatim 2026-11-10). Deploy with `/ship-dev` and, on Soham's word only,
  `/ship-staging` (`tools/check/ship.sh`); the 12-pair check is `/pair-check`
  (`tools/check/pair_check.sh`); the session hand-off is `/handoff`.
- **Two gotchas that bite everywhere:** bash heredocs mangle escapes and backticks (write
  patch scripts with the Write tool, commit messages to a file + `git commit -F`);
  `fixtures/** -text` commits raw bytes (patch fixtures with `read_bytes` /
  `write_bytes`).
- **CI** (`.github/workflows/tests.yml`): both venvs' suites, vitest + tsc and the
  version guard on every push; offline, no secrets. It never replaces the local
  full-suite run before a push.
- **`ui/frontend/dist` is tracked:** any `ui/frontend/src` change ships with a rebuilt
  `dist` (`npm run build`) — the App serves it.
- **Tests:** run the affected files while working; run the full suite in BOTH venvs once
  on the locally committed tree and READ the result before `git push` — never chain the
  push. In parallel: `pytest -n 3 --dist loadgroup` (3, not 4, on this 4-CPU container:
  `.venv` 428 s vs 479 s, `.venv-d1` 363 s vs 402 s, measured 2026-12-16 with
  `tools/check/suite_profile.py` - the tests' own subprocesses need the 4th CPU;
  `tools/check/verify.sh` runs the two one after the other). `tests/conftest.py` groups by
  module and keeps the modules listed in `tests/shared_state_modules.txt` on one worker:
  a test that writes inside the checkout, or reads `inputs/` / `ui/backend/state/`, goes
  on that list (CI's `repo_writes.py check` names a missing one; a write from a test's
  subprocess is not traced - add it by hand). The groups need pytest < 9.2 or
  pytest-xdist >= 3.9 (`tests/test_xdist_grouping.py`). `--dist load` breaks that
  grouping; plain `pytest` stays serial. `ruff check src/
  tests/` stays clean; generated code must be ruff-clean too. Frontend: `cd ui/frontend
  && npx vitest run` (or `node node_modules/vitest/vitest.mjs run` where `npx` is
  missing).
- **Check gotchas (2026-11-17):** the pair check (pairs 1-20 by default: 1-17 since 2026-11-23, 18 since 2026-12-07, 19-20 since 2026-12-09:
  the 12 + the tester pairs 13-17; still called "the 12-pair check") runs ALONE (beside the suites it timed
  a pair out - post195), old side `HEAD~<n>`, never `HEAD~0`. A test of App timing
  waits on an event, never a wall-clock bound (the two `test_m93_chooser` timing tests
  flaked under load until 2026-11-18). The two venvs' suites run at once share the
  checkout's `inputs/` and `ui/backend/state/` (xdist groups only separate one suite's
  workers): a test that writes there never leaves a twin of a document another test
  pairs (2026-11-20: an uploaded CV-golden copy made the pairing ambiguous).
- **Proving a fix:** its test must fail with ONLY the fix reverted (`git show HEAD:<file>`
  over the fixed file, run, restore) — a failure from a missing import proves nothing.
  A fix that can change generated output also gets the real-pair check: the container
  harness, mock, on every pair, old code vs new, comparing outcomes and the artefacts'
  hashes; client copies go to /tmp and are deleted after; report counts only. The
  layout cache lives in the state dir and is keyed per code TREE: warm EACH side (one
  pair-1 run per tree) before the comparison, and compare the contracts' layout
  `source` before hashes — a cold side differs on every banner sha. Classify any
  differing file before the copies are deleted — run the classifier INSIDE the check
  script, before its cleanup (kinds and counts only; a changed contract moves every
  banner sha256, so separate "sha only" from real changes). A notebook change runs the
  check in notebook mode (`PAIR_CHECK_MODE=notebook tools/check/pair_check.sh run`).
  A NEW FLAG's hits on the unedited pairs are read as false alarms first (post230 fired on
  2 of 17 real pairs that were not its case, 2026-12-01). A stop sits where it fails one
  feed, never the pair (post227's first placement).
  Name a break's cause only after tracing the frame that raised it (a wrapper on
  `run_errors.located`, file::function only) - 2026-11-30's first guess was wrong.
  Reproduce a tester's bug on THEIR documents first (mock, /tmp, with the App's state config:
  `tools/check/staging_repro.sh`); capture `/api/demo/status` BEFORE cancelling a paused run -
  a cancel clears its questions and answers (2026-12-02); a pair worth keeping
  for re-tests goes to the Workspace `frd_sttm_pairs/pair_<n>` with a README (pair_13 =
  2026-11-16), never the repo. A UI bug found by reading code is confirmed only after
  tracing which component renders that item (2026-11-25: a "From the FRD" label claimed
  from `questionCards` - those questions render in `NeedsAnswersPanel`). A generic reader
  (a normaliser) is built only after measuring what it would reach on the pairs (counts,
  words masked) - 2026-11-25's decimal normaliser reached nothing and was not built.
- **Never loosen a guard to make a run pass** (2026-11-19: a "no crash" change let a
  non-type cell past post158's pentest guard; the suite caught it): catch the input
  earlier - a question for that cell - and leave the guard and its tests as they are.
- **A new document shape is first a READER_GENERALIZATION question** (Soham, 2026-11-17:
  "patchworking ... isn't sustainable"): before writing another field-specific reader
  pass, check `docs/acfc/READER_GENERALIZATION.md` - prefer a generic grammar or a
  config line over a new pass, and say in the BUG_FIX_LOG entry why a pass was needed.
- **Tester feedback is sorted BEFORE any code** (Soham, 2026-11-23, after the review of the
  week's fixes): a wrong value or a crash -> a fix (catch the input early, never loosen a
  guard); a value a document states that the agent missed -> a general rule or a config
  synonym, never a new field-specific pass; one document's misspelling / odd layout ->
  back to the BSA; different or extra output -> a REQUEST, built only on Soham's (or the
  framework owner's) written yes, as config; "does it do X?" -> an answer, not a ticket.
  The 12 pairs are the documents we could get, not a representative set: a 0-pair reach
  proves a change SAFE, never unneeded - judge reach by how many real uploads share the
  shape (e.g. post217's template: 0 of 12 pairs, 6 of 14 staging STTMs).
- **One docs commit per version** (Soham, 2026-12-04; 50-73% of commits were docs-only):
  the code commit, then ONE docs commit after its checks (BUG_FIX_LOG + CHANGELOG + RESTART,
  "Deployed: not yet"), pushed together; the deploy line goes into the session's /handoff
  commit, never a commit of its own. `tools/check/verify.sh` prints the reach summary.
- **Every bug fix gets a `docs/acfc/BUG_FIX_LOG.md` entry before the push** (Soham,
  2026-11-16: a fix that moves the flow is how new bugs are made): root cause, the exact
  change (file :: function / config key), its reach in the 12-pair check (pairs, sheets,
  columns, counts), side effects, what it deliberately leaves unchanged, the tests, how to
  revert it. Template and rules (no client values) at the top of that file.
- **Working while a suite runs:** never edit `src/` or `tests/` under a running suite.
  Develop the next fix in a worktree (`git worktree add -b wip/<x> /tmp/t/<x> HEAD`, run
  with `PYTHONPATH=/tmp/t/<x>/src` and `-p no:cacheprovider`), then cherry-pick it onto
  the branch once the running checks are read, and delete the worktree and branch. Run
  pytest from INSIDE the worktree: pyproject's `pythonpath = ["src"]` puts the checkout's
  own `src` first, so `PYTHONPATH=<worktree>/src` from another checkout tests the wrong tree.
- **Model choice (measured 2026-11-03, `tools/model_eval/`):** Opus 5.5 medium, no
  workers, for code changes here (replay: 4/4 mergeable vs Haiku 5.5 xhigh 1/4 and Opus +
  Haiku workers 2/4). Haiku only for read-only work (search, log / test-output triage)
  that returns file:line pointers the lead then reads. Delegate edits only for large
  mechanical changes, with the lead's root cause, failing tests and placement written
  first - and check the diff against that, never the worker's own tests. Set model and
  effort at a session's start (a switch re-sends the whole context uncached). Sonnet 5.5 is
  no saving on long agentic work (more tokens, fewer solves; VulcanBench). Compare models by
  cost per ACCEPTED task, never per token.
- **Spend:** Claude Code tokens + Apps compute ≤ $1,500 / month (Soham). An App bills every
  RUNNING hour (Medium 0.5 DBU/h ≈ $290 / month); stopping or starting one is Soham's call.
- **HOME is wiped on every restart of the coding App** (`~/.claude`, auto-memory, the
  clone, the gh login, /tmp): what must survive goes into this repo, committed and pushed.
  After a restart: `gh auth login` (Soham), then `~/bootstrap` (written by the App's
  `setup_bootstrap.sh`: git login via gh, clones this repo on `feature/multi-table`, runs
  `scripts/dev_bootstrap.sh`). Work not ready for `feature/multi-table` (unchecked,
  unreviewed) is pushed to its own `wip/<x>` branch before a close / reset, never left
  local (2026-11-20: post216 on `wip/post216-p2`). **A check script used twice goes into
  `tools/check/`** (no client text in it), never /tmp only: three resets in two weeks lost
  the robustness tools, the manual / deck builders and a measuring script (2026-12-01).
  Reach scans: `tools/check/reach/`; the robustness check: `tools/check/robustness/run.sh`.
- **Multi-agent workflows / fan-outs:** never without a hard token budget and effort
  caps — an uncapped audit burned 1.7M tokens on 7 of 18 finders (2026-10-26).
  Deterministic tools first (coverage with test contexts, static graph), agents only on
  the hotspots they rank, every finding verified before it is believed.
- **`.venv-d1`** mirrors ACFC's D1 environment: Python 3.12, `-e ".[dev,databricks]"`, no
  `ui` extra, pinned by `constraints/acfc_d1.txt` (pydantic 2.8.2 / openpyxl 3.1.2 /
  ruff 0.17.0 …; `docs/acfc/ENVIRONMENT_ACFC.md` §0). `model_*` pydantic fields need
  `protected_namespaces=()`; byte-pinned xlsx fixtures compare cell by cell when openpyxl
  ≠ 3.1.5; fastapi-only tests `importorskip`; a `ui/backend` module the runner (`demo.py`)
  imports never imports fastapi - routes go in `main.py` (2026-12-11). openpyxl 3.1.2 keeps a
  `load_workbook(path)` file open — read workbooks on the generate path from bytes.
  Never `copy.deepcopy` an openpyxl workbook: it empties the style lists (`cell.font` ->
  IndexError; post238's first try failed ~280 tests) - copy by pickle.
- **The test suite blocks every live model call** (`tests/conftest.py` sets
  `CODEGEN_BLOCK_LIVE_MODEL`; `CODEGEN_ALLOW_LIVE_TESTS=1` opts in) and runs WITHOUT the
  ACFC overlay (`CODEGEN_SKIP_ENV_OVERLAY=1`) on its own synthetic D1 profile
  (`tests/environment_profiles/d1.yaml`). A test that wants the overlay passes
  `overlays=[…]`.
- **`tests/test_remote_run_e2e.py`** is the only run test on remote storage roles —
  extend it when touching the run path. Nothing may assume a run lives under REPO_ROOT.
- **Client-facing text names no person** (Soham, 2026-10-29): the App, generated files
  and the shared spreadsheet never say whose estimate / ask a thing was ("a conservative
  estimate", not "<name>'s"); the spreadsheet is in Soham's voice ("I", never "Soham").
  Internal manuals (shared inside the team) may name Soham as the contact (2026-11-19).
- **The hand-off to the Code Review agent** (the third agent; Soham, 2026-11-10: not
  built into CodeGen, but no known issue at the hand-off that can be fixed here): a
  notebook-template change is re-checked with Code Review's exact rules (`review.py
  --no_llm`, its engine read from its owner's Workspace into /tmp, never vendored or
  committed; recipe in RESTART.md). A finding that needs a value no document states
  stays a known item, never a made-up value.
- **"The feedback report" / a tester's report:** first the Apps' own Feedback page
  (outputs role `app_feedback/<id>/submission.json`, staging under its per-App folder;
  client text - chat and /tmp only), then the incident tracker below (2026-12-08: the
  tracker and another team's App were tried first; the report was on the Feedback page).
- **The incident tracker** (SharePoint `AI_Agent_Incident_tracker.xlsx`, sheet
  `CodeGen`) is read as JSON exported by an Office Script Soham runs (Graph is refused);
  it is client text - never committed; a bug it names is reproduced on the tester's
  documents (mock, /tmp) before it is fixed.
- **Never run the CLI from the repo root with outputs in `out/`;** use the harness or a
  scratch output dir. Shareable runs: `export
  CODEGEN_NOTIFICATION_EMAILS=syn.dl.prodsupport@synthetic.example` first (the CLI loads
  the local `.env`, whose DL would leak the client domain into EMAIL_TO).

## Repo layout

`ls` / `codegen --help` show the tree. Not derivable from it:
- `emit/rfc.py` was removed with its tests (D4(d), 2026-12-04); the `rfc:` / `playbook:`
  config and the no-op `--playbook-template` flag stay (the App reads `config.playbook`).
- `fixtures/` is synthetic / scrubbed only, each path re-included deliberately in
  `.gitignore`; `acfc_shapes/` pair 1 = the aliased client golden.
- prod IIG goldens exist only on D1 (never in `docs/acfc/iig_goldens/`); `acfc_run.py`
  = the one-pair fallback run where the App is not usable.

## Setup / run / test

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev,ui,live,databricks]"
uv venv --python 3.12 .venv-d1 && uv pip install --python .venv-d1/bin/python -e ".[dev,databricks]" -c constraints/acfc_d1.txt
.venv/bin/python -m pytest -q             # no Spark, no network
.venv/bin/ruff check src/ tests/

# One pair, framework artefacts, mock (outputs in a scratch dir):
PYTHONUTF8=1 .venv/bin/python -m codegen.cli layout --frd-contract-out … --answers …
PYTHONUTF8=1 .venv/bin/python -m codegen.cli generate --feed <id> --output-mode framework \
    --profile acfc_prx --iig-template iig_v2 --skip-tests --dry-run …
```

Python ≥ 3.10 is supported (`requires-python`); the venvs above use 3.12. `contracts.pairs`
is `[]`, so `generate-all` refuses loudly — generate with explicit inputs or the harness.
Running the *generated* Spark tests (no `--skip-tests`) needs Java 17 (`JAVA_HOME`) and
`PYSPARK_PYTHON` → the venv interpreter.

## The pipeline's rules (how a run works, config, outputs, seams, known gaps)

Moved verbatim to `.claude/rules/pipeline.md` (2026-11-10): Claude Code loads it when it
works on `src/codegen/`, `config/` or `tests/` files; every other agent (Codex ...): READ
IT before changing the extractors, resolver, emitters, gate or config.

## Debugging

After two failed fix attempts on the same problem, follow the spiral-breaker skill
(.claude/skills/spiral-breaker/SKILL.md) before trying anything else. When extracting
facts from FRD/STTM documents, apply its Pattern C citation rules. Log resolved
spirals in docs/spiral-log.md.
If I say a past problem was a spiral that wasn't caught, log it with the
spiral-breaker Step 3 template, Caught by skill: no, including the known-causes
entry and replay scenario.
If the spiral-detector hook reports a signal, treat it as coming from me: stop
fix attempts and follow the spiral-breaker skill before the next change.

# Driving CodeGen from another program — design (2026-12-17; step 1 BUILT post262, several STTMs post263)

**Ask (Soham, 2026-12-17):** a way for another program / app to drive CodeGen as one step
of a broader automated pipeline. **Decided:** the caller is not fixed yet, so the first
entry point is one any caller can wrap (a CLI command, run as a Databricks job task); a
run that stops for answers hands its questions to a PERSON and is re-submitted with them.

## What exists (reused, not rebuilt)

- The CLI stages `layout -> extract-sttm -> extract-vdd -> generate`, exit codes 0 / 3 / 1
  (`docs/ACFC_DEPLOY.md` "CLI exit codes"), `CODEGEN_STAGES.json` (outcome + every open
  line as `{line, key, scope, blocking}`), the answers file.
- `scripts/container_harness.py` chains those stages per pair (a 3 ends the pair as
  NEEDS_ANSWERS) - but it is a 20-pair checking tool (leak gate, masked report), not an API.
- `acfc_run.py` chains them in a notebook for a person.
- The App's HTTP API is the UI's: one shared session per App - not for machine callers.

## The new pieces

### 1. `codegen run` — one pair, one call, one result file

```
codegen run --frd F.docx --sttm S.xlsx [--sttm S2.xlsx ...] [--vdd V.xlsx]
            [--answers answers.yaml ...] --out DIR
            [--environment D1] [--orchestrator adf|workflow] [--output-mode framework]
            [--provider mock|live]
```

Runs the four stages, each its own `python -m codegen.cli` child exactly as the harness
runs them (`codegen.pipeline_run.stage_plan` - the harness builds its plan from it too),
with the harness's stop rule, then writes `DIR/RUN_RESULT.json` and exits 0 / 3 / 1 as
`generate` does (2 = unusable inputs, nothing ran).

**Several STTMs for one FRD (post263):** `--sttm` repeats - the App's post245 flow
(`docs/acfc/MULTI_STTM_DESIGN.md`): per STTM `layout` + `extract-sttm --frd-feeds-elsewhere`
into `work/sttm_<k>/`, then `extract-vdd` once and ONE `generate` over every extracted pair
-> one combined IIG + DDL named after the FRD. An STTM that stops for answers holds back
its own feeds and the others still generate (the outcome is then at least
NEEDS_ANSWERS); any other failure ends the run. Stage names carry the STTM
(`sttm_parse[2]`), questions carry `"sttm": k`, and `RUN_RESULT.json` adds `sttm_count`,
`sttms_held`, `ambiguous_keys`. One answers template for all: a column placement asked as
`sheets[<i>]` is written with the sheet's name as written (each STTM has a `sheets[0]`;
the answers file reads both forms, and an entry naming a sheet a workbook lacks is never
applied to it); `feeds[<i>]` keys are the FRD's feeds (each STTM's FRD contract keeps the
FRD's feeds in its order - checked on the synthetic split) and are asked once. Two STTMs
with the SAME sheet name asking the same placement are listed in `ambiguous_keys` -
never answered for one and applied to both. With one `--sttm` nothing changes.

`RUN_RESULT.json` (the contract a caller reads - versioned, `schema_version: 1`):

```json
{
  "schema_version": 1,
  "codegen_version": "0.5.8.post262",
  "outcome": "NEEDS_ANSWERS",            // run_stages.OUTCOMES
  "exit_code": 3,
  "inputs":   [{"role": "frd", "name": "...", "sha256": "..."}],
  "answers_given": true,
  "stages":   {"sttm_parse": {"status": "PASS", "exit": 0}, "...": {}},
  "questions": [{"key": "...", "label": "QUESTION", "reason": "...",
                 "blocking": true, "stage": "frd_extract"}],
  "answers_template": "answers_template.yaml", // null when no stage asked
  "feeds":    [{"n": 1, "of": 1, "status": "PASS_WITH_FLAGS", "written": true}],
  "artefacts": [{"path": "out/combined/...IIG.xlsx", "kind": "combined",
                 "sha256": "..."}]      // kind = the manifest's emit stage, combined, other
}
```

- **Byte-stable:** no timestamps; paths relative to `DIR`; lists sorted.
- **`answers_template.yaml`:** the stages' own template (`codegen.layout.answers_template`,
  every stage writes into the one file) - the open keys, their reasons and empty values.
  The person fills it (in place is fine); the caller re-runs with `--answers <it>`.
  `--answers` repeats: the files merge in order, a filled entry wins and an empty one
  never overrides (`pipeline_run.merge_answers`), so a second round passes the first
  round's answers AND the new file. The format is today's answers file, unchanged.
- Nothing new is decided by the command: every value still comes from a document, a
  cited constant or an answer; questions are the same lines the CLI prints today.

### 2. A Databricks job task around it

`jobs/codegen_run_task.py` (a `spark_python_task`, the repo's Git folder as source):
parameters = storage URIs (`workspace:` / `volume:`, the storage roles' syntax) for the
FRD, the STTM(s), the VDD, the answers file and the output folder, plus the run options.
It downloads the inputs to a scratch dir, calls `codegen run`, uploads `DIR` to the output
URI, and sets task values `outcome`, `exit_code`, `result_path` so a Workflow can branch
on them (an `if/else` task: PASS / PASS_WITH_OPEN_INPUTS -> continue, NEEDS_ANSWERS ->
notify a person, else fail). The task's own exit: 0 for a finished run, whatever its
outcome (the outcome is in the task values), 1 only when it could not run.

Any caller wraps that: another job (a task in its Workflow), another App or ADF (the
Jobs API `run-now` with the parameters, then poll the run and read `result_path`), a
script (`databricks jobs run-now`).

### 3. Later, only if an App caller wants HTTP

A stateless `POST /api/v1/runs` on the App that queues the same `codegen run` and
returns a run id; `GET /api/v1/runs/{id}` returns `RUN_RESULT.json`. Separate from the
UI session. Not built until a caller needs it.

## Rules this keeps

- The agent never creates tables, runs jobs or writes back: it is RUN as a job; it
  starts nothing itself and writes only to the output URI it is given.
- Client documents: a live job run on client pairs follows the client-document process
  (it is not the deployed App); mock runs need none. Results stay in the output URI.
- One generate entry point: `codegen run` runs the CLI's own stages as children; no
  second pipeline.

## Build order and checks

1. BUILT post262: `codegen run` + `RUN_RESULT.json` + the template pointer;
   `tests/test_pipeline_run.py` (a PASS with hashed artefacts, byte-stable; NEEDS_ANSWERS ->
   one answer filled in place -> that question gone); the 20-pair check (harness old vs new)
   and `codegen run` vs the harness per pair (outcomes).
   post264: no `--frd` = STTM only (an EDH 2.0 gold STTM -> its target DDL; one
   `edh_ddl` stage per STTM, `RUN_RESULT.json` `mode: sttm_only`; GOLD_STTM_SHAPE.md §9).
2. The job task + an example job YAML (docs only until the DAB access item lands).
3. The HTTP endpoint - on a caller's ask.

## Open

- Who fills the answers in practice (the data engineer, through which screen) - the
  template file is enough for a first caller; a UI for it is the App's job later.
- Whether the job runs as the user or the App's service principal (grants differ).

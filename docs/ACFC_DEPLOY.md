# Deploying CodeGen inside ACFC (v0.5.8-acfc)

How to stand the agent up in ACFC's own Databricks workspace, written around
what the workspace itself proved (recorded by Genie Code on 2026-09-18 in
`docs/acfc/ENVIRONMENT_ACFC.md` and `docs/acfc/RETROFIT_LOG.md` — scrubbed
copies: workspace identifiers are `<placeholders>`). Values in `<angle brackets>` are ACFC's and are set in the App's
environment or a config overlay, never in the tracked `config/config.yaml`.

## 1. What the workspace proved — and what follows from it

| Fact (ENVIRONMENT_ACFC / RETROFIT_LOG) | Consequence in v0.5.0 |
| --- | --- |
| The App container does **not** receive gitignored files (`inputs/`, `*.docx`, `*.xlsx`), so documents copied into the Git folder never reach the App (§c, log #6). | Inputs are read through a storage URI (`workspace:` / `volume:`), listed and downloaded by API. |
| `/Volumes` is **not** a usable filesystem: `Path.mkdir(parents=True)` on a `/Volumes/…` path from serverless raises `PermissionError: [Errno 13] … '/Volumes'` (log #5, #8); an App container has no such mount at all. | No code path treats `/Volumes` or `/Workspace` as a path. `volume:` goes through the Files API, `workspace:` through the Workspace API. `local:/Volumes/…`, and a `/Volumes` path in `layout.runtime_cache_dir`, are refused at config load with the remedy. |
| Directories may only be created **below** a root the caller can write; the root (and its ancestors) cannot be created (same error). | Every backend creates folders only below its root. A missing root is a named configuration error, never an attempted `mkdir`. **Create the root folders up front (§3).** |
| The App's service principal has **zero** Unity Catalog grants and the deploying user lacks `MANAGE` on the catalog, so cannot grant (§d, log #9). | The App runs entirely on **workspace folders shared with the service principal** — a folder permission the user can give, no catalog admin involved. UC volumes become an option once an admin runs §4. |
| Four of the ten pairs share one ticket number, so ticket pairing pairs nothing (log #7). | Pairing is by **content** (§7); the ten-entry `pairing_map` with real file names is not needed and stays out of tracked config. |
| The real pair-1 STTM leaves six roles unresolved under synonyms with the mock recognizer (log #2) — the stage / standard table, column and type columns. | Three ways forward, in order of preference: the **live recognizer** (§5), an **answers file** (§6), or the UI's layout dialog. `unresolved_headers.md` takes the header strings home without any data. |
| Serverless notebook: Python 3.12.3; Apps runtime: documented as Python 3.10+ (§a). | The package supports **Python 3.10 – 3.12**; the suite runs on 3.10, 3.11 and 3.12. |
| PyPI resolves; `pip install -e .[ui,databricks]` dry-runs clean (§b). | `requirements.txt` (`.[ui,databricks]`) is the App's install, unchanged. |
| `conventions.default_catalog` was rejected by the v0.4.2 loader (log #1). | It is a real key since M7.1 — see §2. |

## 2. Config: one overlay, nothing workspace-specific in the tracked file

Put ACFC's values in an overlay (`config/overlays/acfc_env.yaml`, always
applied — see below; more via `CODEGEN_CONFIG_OVERLAYS=<path.yaml>`) — a
YAML mapping deep-merged onto `config/config.yaml` before validation. The
loader refuses unknown keys, so a typo fails at start-up.

```yaml
# acfc.overlay.yaml — lives in the shared workspace folder, NOT in the repo
databricks:
  catalog: <catalog>                 # only for the volume fetch / publish panels
  schema: <schema>
  frd_volume: <raw FRD volume>
  sttm_volume: <raw STTM volume>
  output_volume: <publish volume>
  serving_endpoint: databricks-claude-opus-5-5
conventions:
  profile: acfc_prx
  default_catalog: {stage: <stage catalog>, standard: <standard catalog>}
metadata: {template: iig_v2}
playbook: {template: main_single}
layout: {provider: live, endpoint: databricks-claude-opus-5-5}
```

| Section | Key | Why |
| --- | --- | --- |
| `conventions.profile` | `acfc_prx` | one combined `<ABBREV>_DDL.txt`, typed stage columns, the DML deliverable, three-part names |
| `conventions.default_catalog` | `{stage, standard}` | the LAST link of the catalog chain (FRD label → STTM band → here, provenance `config_default`); without it `acfc_prx` FAILs `catalog_unstated:<layer>` for a pair that states no catalog |
| `metadata.template` / `playbook.template` | `iig_v2` / `main_single` | the PRX package layouts |
| `layout.provider` / `layout.endpoint` | `live` + the endpoint name | §5 |
| `storage.*`, `inputs.extra_dirs` | storage URIs | §3 — usually set as App env instead |

ACFC's pipeline / notebook inventory for the IIG
(`metadata.templates.iig_v2.template_rows`) and any explicit
`demo.pairing_map` entries also belong in the overlay. Per-feed answers the
documents do not state go in `fixtures/faq/<feed_slug>.faq.yaml`, each with
its citation; unanswered means blank-and-flag, never a guess. The real
prod-support DL is `CODEGEN_NOTIFICATION_EMAILS` in the App env.

### The ACFC environment overlay (always applied since 2026-10-07)

`config/overlays/acfc_env.yaml` is COMMITTED and ALWAYS applied first by
`load_config` itself — so the CLI, the App backend, harness jobs and
`acfc_run.py` all pick it up with no env change. It carries the ACFC
environment's constants and the SDOH path shapes — and, since Chunk D
(2026-10-09), the DEFAULT conventions profile and IIG template:

| Key | Value | Effect |
| --- | --- | --- |
| `conventions.profile` / `metadata.template` | `acfc_prx` / `iig_v2` | the defaults of every run that loads the overlay: the App's Generate selectors show `default (acfc_prx)` / `default (iig_v2)`, and `codegen generate` without `--profile` / `--iig-template` writes the acfc_prx / iig_v2 artefacts (one combined `<ABBREV>_DDL.txt`, the 8-sheet IIG, `metadata_inserts.sql`, the runner notebooks). The shipped config (and the suite, `CODEGEN_SKIP_ENV_OVERLAY=1`) stays `edo_sfmc` / `iig_v1`. A local CLI run in a checkout therefore produces ACFC artefacts — its first line says so (below) |
| `conventions.catalog_map` | `{PR_DLK: d1_dlk, PR_STD: d1_std}` (d1; prod = identity, no map) | multi-table rule 7: the STTM bands state LOGICAL catalogs; every emitted catalog is mapped (keys case-insensitive, output lowercase) and the cell tooltip cites the mapping; a stated catalog the map lacks is written as stated and flagged `catalog_unmapped:<layer>` |
| `conventions.profiles.acfc_prx.default_catalog` | `{stage: d1_dlk, standard: d1_std}` | last link of the catalog chain (STTM band → FRD label → this), used only when the band and the FRD state no catalog — clears `catalog_unstated:<layer>`; the DDL gets three-part names |
| `metadata.templates.iig_v2.constants.ADLS_DELTA_INGESTION_DETAILS` | `SRC_ADLS_CONNECTION_ID 7`, `METADATA_CONNECTION_ID 4`, `TGT_CONNECTION_ID 2`, `SRC_CONTAINER_NAME mftlanding`, `TGT_CONTAINER_NAME z-use-d1-dlk-stage-01`, `SCHEMA_DRIFT_FLAG Y` | filled cells, badge synthetic, tooltip naming the overlay (`constant_citations`) |
| `metadata.templates.iig_v2.always_blank` | the shipped list minus the five connection / container columns | lists REPLACE on merge — the cells above can only fill once they leave it |
| `metadata.templates.iig_v2.open_offers.STGDELTA_STDDELTA_INGESTION_DET` | `SRC_CONTAINER_NAME`: the candidate `z-use-d1-dlk-stage-01` | NOT a constant: no document or real row states the stage -> standard row's containers or connection ids (`IIG test cells.xlsx` holds ADLS rows only), so all five stay OPEN (Friday checklist 2 / 13). The source container's candidate — the stage container, where the file -> stage row writes the table this row reads — is an inference; it rides in the open cell's tooltip (`open — no input states it; candidate, NOT written …`), never as the value. A header may not be both an offer and a constant (the loader refuses) |
| `…path_patterns.STGDELTA_STDDELTA_INGESTION_DET` | `SRC_ADLS_PATH /{domain_path}Processed/`, `TGT_ADLS_PATH /{domain_path}Processed/{stage_table}`, `TGT_RJT_ADLS_PATH /{domain_path}Reject/{reject_table}` | Chunk D (owner brief 2026-10-09): container-relative paths — the source is the stage side's Processed folder (no container segment; the first ACFC run wrote `/<landing container>/inbound/…`), target and reject in the standard container in the same shape (`{stage_table}` = the row's target table). `SRC_ADLS_ARCHVL_PATH` keeps the template's shape |
| `…family_conventions.stgdelta_object_id` | `from_file` | STGDELTA `OBJECT_ID` is per (group, file): the row takes the `OBJECT_ID` of the ADLS row of THE file that feeds its table; several files feed it -> open, cell note + gate flag `stgdelta_object_id_open:<table>`; ONE file feeding several tables -> each row keeps that file's id, every such cell noted `stgdelta_object_id_shared:<tables>` (one GROUP_ID + PIPELINE_ID over them repeats the key; Friday checklist 13 asks per file or per table). Shipped default `open` (the pair-1 / pair-4 goldens) |

| `metadata.templates.iig_v2.src_columns_style` / `path_patterns` / `path_citations` | `named`; the four ADLS_DELTA path shapes (`{landing_rel}` / `{domain_path}`) | SDOH-shaped — **applies to every ACFC feed**, so PRX-shaped feeds (pair 1) get SDOH paths until the overlay is split per source family |

- Order (later wins): `acfc_env.yaml`, then `load_config(overlays=…)`, then
  `CODEGEN_CONFIG_OVERLAYS=<a.yaml;b.yaml>` — the env ADDS overlays ON TOP
  of the default, it never replaces it. A path listed twice is applied once.
- Opt out only with `CODEGEN_SKIP_ENV_OVERLAY=1` (`CODEGEN_CONFIG_OVERLAYS=""`
  no longer does). The test suite sets it (`tests/conftest.py`) so goldens and
  inventories stay on the shipped config.
- What is in effect: one stderr line per process, `config overlays (in order):
  a -> b`; the App's startup line (`UI starting — version …; config overlays
  (in order): …`); and `GET /api/health` → `{status, version,
  config_overlays: [...], startup_error}`.
- The file is looked up next to the config file being loaded
  (`<config dir>/overlays/acfc_env.yaml`); a config elsewhere gets no default.
- Per-feed path shapes (`path_patterns`) go in the same overlay when the
  feed's values are known; the shipped `iig_v2` shapes are unchanged.
- **Feed-family conventions** (`metadata.templates.iig_v2.family_conventions`,
  2026-10-08): `lob` (blank | codes), `stgdelta_unknown_primary_key` (`"NA"` |
  `""`), `stgdelta_object_name` (generalized_file_pattern | table_name |
  literal) and, since 2026-10-09, `schema_drift_flag` (ADLS; `N` | `Y` — it
  was an overlay constant). **The ACFC overlay pins the CAQH-style family
  (2026-10-08)** — `lob: codes`, `stgdelta_unknown_primary_key: ""`,
  `stgdelta_object_name: generalized_file_pattern`, `schema_drift_flag: "Y"`
  — the convention observed in the newest real sheet; the shipped default (no
  overlay) is the PRX family's blank LOB, `'NA'` and `N`. A pair-1 (PRX) family feed selects its own in a feed overlay listed
  after `acfc_env.yaml` (later wins). Which convention is current for new feeds
  is on the Friday checklist (`docs/acfc/MULTI_TABLE_DESIGN.md` §7a).

### The run's environment (2026-10-14)

Container names, the storage account and other workspace-scoped values are a
**run input**, not overlay constants. The overlay's `environments:` block lists
the choices (D1 populated; QA / PROD placeholders until their values are known),
each with `containers` per layer (landing / stage / standard), a
`storage_account` and free `values`; exactly one is `default: true` (config load
fails naming the block otherwise). The IIG template's `environment_cells` say
which cell takes which value (ADLS / STGDELTA `SRC_` / `TGT_CONTAINER_NAME`);
the DQ split rule's location takes `{storage_account}`.

- CLI: `generate --environment <name>` or `--environment-file <yaml>` (a block of
  the same keys, optionally under its name). With neither, the default is used and
  `INPUT_NEEDED   run.environment — … assumed D1 …` records it (non-blocking; an
  answers file's `inputs: run.environment: {value: QA}` selects one on a rerun).
- App: the Generate page's **Environment** selector (the default preselected) or
  **Other…** — a box of `key: value` lines (`containers.stage: …`) used as the
  environment of the next run (`GET` / `POST /api/demo/environment`).
- Every cell filled from it carries an `iig_env:` NOTE naming the environment. The
  feed report's header prints `environment: D1 (default)` / `(selected)` /
  `(custom)`.
- **post47 — catalogs and connection ids are environment keys too:**
  `catalog_map` (the STTM's logical catalog -> this environment's, e.g.
  `PR_DLK: d1_dlk`), `default_catalog` (`stage` / `standard`, the fallback for a
  band with Catalog blank) and `connection_ids` (`src_adls` / `metadata` /
  `target` -> the ADLS SRC_ADLS / METADATA / TGT_CONNECTION_ID cells). They were
  `conventions.catalog_map`, the acfc_prx profile's `default_catalog` and ADLS
  constants; a D1 overlay that still sets those must move them under
  `environments.D1`.
- **A NAMED environment with a key unset** (D1 / QA / PROD — a flag, the App
  selector, `inputs.run.environment`, or the default; a key blank or a `<<ENV:…>>`
  placeholder) depends on the provider (post47b):
  - **provider=live** (and no `--dry-run`): FATAL — `FAIL environment —
    environment QA is not complete — 11 key(s) unset: containers.landing, …`;
    nothing is written (the App fails the run before its folder is created).
  - **provider=mock**: the run proceeds; each unset key prints `INPUT_NEEDED
    run.environment.<key>` in the run-level block and the cells that use it stay
    empty (a placeholder catalog is left unset — never written — and that layer's
    DDL waits, flag `catalog_env_unset:<layer>`).
  `tests/test_d1_placeholders.py` is the live-only check: it FAILS while a
  `<<D1:…>>` survives when the suite is started with `CODEGEN_PROVIDER=live` (or
  the config says `reasoning.mode: live`), and skips otherwise.
- **A CUSTOM environment inherits nothing** (`--environment-file`, the App's
  Other…): a key it leaves out stays unset — never taken from D1 or another named
  environment. The cells that use it stay empty (a catalog left unset: the DDL for
  that layer is not written, flag `catalog_env_unset:<layer>`, never a FAIL), each
  key prints `INPUT_NEEDED   run.environment.<key>` in the run-level block, the
  header reads `environment: SANDBOX (custom, N keys unset)` (`custom (N keys
  unset)` when unnamed), and the run proceeds. A value given as
  `inputs.run: environment.<key>: {value: …}` fills it on a rerun.

### Which codegen runs (2026-10-07: a stale wheel shadowed the tree)

The Apps venv once kept an old pip-installed `codegen` while
`config/config.yaml` came from the deployed tree — startup died with
"unknown top-level config section(s) ['iig_review']". Every entry point now
runs the checkout's own `src/` and says so:

- **One rule, `src/codegen/_srcpath.py`** (stdlib, loadable by file path
  before any `import codegen`): `ensure_src_first()` puts `<repo>/src` first
  on `sys.path` and drops a `codegen` imported from elsewhere;
  `child_env(extra=None)` returns the environment with `<repo>/src` prepended
  to `PYTHONPATH`. EVERY child-process launch passes `env=child_env()`: the
  document parser (`ui/backend/docindex.py` `ParserProcess._start`, which
  also calls `ensure_src_first()` first), the gate's ruff
  (`gate/preflight.py`) and pytest (`gate/tests_runner.py`), and the
  `acfc_run.py` CLI launcher. A launcher outside this repo (codegen-watch)
  must do the same: `PYTHONPATH=<repo>/src` ahead of anything else.
- **App**: `ui/backend/__init__.py` loads `_srcpath.py` by path and calls
  `ensure_src_first()` before anything imports `codegen`. Startup prints
  `codegen source: <file> version <v> · iig_review supported: <b> · config:
  <path>`; the same line is in the startup error the UI shows and in
  `GET /api/health` (`codegen_source`, `codegen_file`).
- **CLI**: every command's first line is `codegen <version> from <file> ·
  profile: <p> · IIG template: <t> · overlays: <list>` (stderr under
  `--json`) — since Chunk D (2026-10-09) it names the conventions profile and
  IIG template in effect (read from the config + overlays before
  `load_config`; a value `generate --profile` / `--iig-template` set is
  marked `(--profile)` / `(--iig-template)`), so a local run the overlay
  switched to `acfc_prx` / `iig_v2` is explained in its first line.
  `python -m codegen.cli doctor` prints the same line, then `conventions
  profile: …` and `IIG template: …` on lines of their own, the python
  executable, `sys.path[0:3]` and `iig_review supported`.
- **acfc_run.py**: `launch_codegen` runs `python -m codegen.cli` with
  `PYTHONPATH=<repo>/src` prepended (existing entries kept); the repo root
  comes from the notebook's own location, never the cwd.
- **Artefacts**: `run_meta.json` (`codegen`) and the report's Model usage
  section (`- Produced by: …`) carry the same line.

If `doctor` (or the startup line) names a path outside the checkout's `src/`,
a stale install is still winning — redeploy with a bumped version marker.

## 3. Storage: workspace folders shared with the App's service principal

Three roles, one storage URI each:

| Role | What lives there | Config key | Env (wins) | Default |
| --- | --- | --- | --- | --- |
| inputs | the inboxes `uploads/`, `databricks/`, `sharepoint/` | `storage.inputs` | `CODEGEN_STORAGE_INPUTS` | `local:./inputs` |
| state | `decisions.json`, `layout_profiles/` (runtime profile cache) | `storage.state` | `CODEGEN_STORAGE_STATE` | `local:./ui/backend/state` |
| outputs | `demo_<timestamp>/…` run folders, CLI output | `storage.outputs` | `CODEGEN_STORAGE_OUTPUTS` | `output.dir` (local) |
| extra inputs (read-only) | folders of documents, scanned at depth 1 (`pair_1/ … pair_N/`) | `inputs.extra_dirs` | `CODEGEN_EXTRA_INPUT_DIRS` (`;`-separated) | none |

URI forms: `local:<dir>` · `workspace:/Workspace/Users/<user>/<folder>` ·
`volume:/Volumes/<catalog>/<schema>/<volume>/<folder>`. The generator still
reads and writes local files: a remote role has a local working copy (system
temp, or `CODEGEN_STORAGE_SCRATCH`) that is filled before a document is read
and pushed after a result is written. The App container's disk is wiped on
every restart; a remote state / outputs role is what survives it (past runs
are pulled back when listed).

**Set-up, once, by the user — no admin needed:**

1. Create the folders (Workspace → your user folder → Create → Folder):
   `codegen/pairs` (put `pair_1/ … pair_N/` inside, each with its STTM, FRD
   and VDD), `codegen/inputs`, `codegen/state`, `codegen/outputs`. **The
   agent never creates a root** — a missing one is reported by name.
2. Find the App's service principal: `databricks apps get codegen-agent`
   → `service_principal_name` / `service_principal_client_id`.
3. Share the folders with it (folder → **Share** → add the service
   principal): **Can Manage** on `codegen/state` and `codegen/outputs` (and on
   `codegen/inputs`, which the App's upload and fetch write to); **Can Read**
   on the `codegen/pairs` folder, which is only listed and downloaded.

   **Can Edit is not enough on a folder the App writes NEW files into**
   (observed 2026-09-21 in the ACFC workspace): with CAN_EDIT the first write
   of `selection.json` fails with `Missing required permissions [Manage] on
   node with ID …`. CAN_EDIT covers changing objects that already exist;
   CREATING one in a directory is a Manage operation. The state role writes
   `selection.json`, `document_index.json`, `decisions.json` and the layout
   cache; the outputs role writes a run's artefacts. CLI equivalent, once per
   folder:

   ```bash
   databricks workspace get-status /Users/<user>/codegen/state     # -> object_id
   databricks workspace update-permissions directories <object_id> --json \
     '{"access_control_list":[{"service_principal_name":"<app-sp-client-id>","permission_level":"CAN_MANAGE"}]}'
   databricks workspace get-status /Users/<user>/codegen/pairs     # -> object_id
   databricks workspace update-permissions directories <object_id> --json \
     '{"access_control_list":[{"service_principal_name":"<app-sp-client-id>","permission_level":"CAN_READ"}]}'
   ```

Workspace files are limited to 10 MB per import call — far above any artefact
the agent writes; a very large input workbook belongs in a volume.

## 4. Grants for the admin (when UC volumes and live model calls are wanted)

Nothing in §3 needs these. They enable `volume:` storage roles, the UI's
volume fetch / publish panels, and live model calls.

```sql
-- Unity Catalog (a principal with MANAGE on the catalog runs these)
GRANT USE CATALOG ON CATALOG <catalog> TO `<app-sp-client-id>`;
GRANT USE SCHEMA  ON SCHEMA  <catalog>.<schema> TO `<app-sp-client-id>`;
GRANT READ VOLUME ON VOLUME  <catalog>.<schema>.<raw FRD volume>  TO `<app-sp-client-id>`;
GRANT READ VOLUME ON VOLUME  <catalog>.<schema>.<raw STTM volume> TO `<app-sp-client-id>`;
GRANT READ VOLUME, WRITE VOLUME ON VOLUME <catalog>.<schema>.<state / outputs volume> TO `<app-sp-client-id>`;
GRANT READ VOLUME, WRITE VOLUME ON VOLUME <catalog>.<schema>.<publish volume>         TO `<app-sp-client-id>`;
```

`CAN_QUERY` on the serving endpoint (not SQL — an endpoint permission):

- **Declaratively (preferred):** App → Edit → **Resources** → add *Serving
  endpoint* `databricks-claude-opus-5-5`, permission **Can query**, key
  `llm-endpoint`. The platform grants the App's service principal the
  permission on deploy.
- **Or by CLI:**

  ```bash
  databricks serving-endpoints get databricks-claude-opus-5-5        # -> id
  databricks serving-endpoints update-permissions <endpoint-id> --json \
    '{"access_control_list":[{"service_principal_name":"<app-sp-client-id>","permission_level":"CAN_QUERY"}]}'
  ```

The upstream FRD-contracts table read (optional) additionally needs `SELECT`
on that table and `CAN_USE` on the SQL warehouse.

## 5. Model posture: ONE provider switch (2026-10-13), then the narrowing locks

**`CODEGEN_PROVIDER=mock|live`** (CLI `--provider`, config `reasoning.mode`;
`codegen.reasoning.mode`) decides whether a model is called at all — for the
layout recognizer AND Layer 2. The default everywhere is **mock**; live is never
inferred from `DATABRICKS_HOST`, the App's env markers or a configured endpoint.
Inside ACFC it is set to `live` explicitly: `app.yaml` (env block),
`acfc_run.py` (the `provider` widget, default live) and — outside this repo —
the harness jobs (codegen-watch / codegen-pull-and-run: export
`CODEGEN_PROVIDER=live` and drop `--dry-run`, which asks for the mock and is
said as `provider=mock for this command`). Live with the endpoint unset fails
at startup with ONE line naming the setting (`FAIL provider — provider=live
(...) but databricks.serving_endpoint is unset ...`; the App's
`startup_error`). The CLI's first line, `codegen doctor` and `GET /api/health`
print `provider=<mode> (<source>)`; every mock reason carries it too (the
mock recognizer's "no profile for fingerprint" starts `provider=mock (...)`).
The serving model is **Claude Opus 5.5** (`databricks-claude-opus-5-5`).

| Switch | Values | Effect |
| --- | --- | --- |
| `CODEGEN_PROVIDER` / `--provider` / `reasoning.mode` | `mock` (default) · `live` | the one switch above |
| `CODEGEN_FORCE_MOCK_PROVIDER=1` | set / unset | under live, Layer 2 (rule reasoning) is mock-locked; the UI, API and report then say `Mock provider (reason: CODEGEN_FORCE_MOCK_PROVIDER)`. Set it only while `CAN_QUERY` (§4) is missing. |
| `layout.provider` / `CODEGEN_LAYOUT_PROVIDER` | `auto` (default: follows the switch) · `mock` · `live` | under live: `mock` keeps the recognizer on the mock; `live` queries `layout.endpoint` / `CODEGEN_LAYOUT_ENDPOINT` (else `databricks.serving_endpoint`) **even while Layer 2 stays mock-locked**. `live` under `provider=mock` is a startup error. Needs `CAN_QUERY` (§4). |
| `CODEGEN_FORCE_MOCK_LAYOUT=1` | set / unset | locks the recognizer to mock regardless of the above. |

The live recognizer sends the same request as the mock — the fingerprint
material only: header regions and table labels, never a data row — and its
answer passes the same validator before any role is merged; no model string
reaches a contract, DDL or IIG cell (`docs/LAYOUT_RECOGNITION.md`). A
completed profile is cached in the state role (`<state>/layout_profiles/`), so
a workbook is asked about once. Runtime profiles carry real sheet names and
are **never** written under `fixtures/` (refused in code and at config load).

## 6. When roles stay unresolved: the answers file

```bash
codegen layout --workbook STTM.xlsx --frd FRD.docx --vdd VDD.xlsx \
               --report-unresolved unresolved_headers.md --require-complete
```

`unresolved_headers.md` lists, per unresolved role, the sheet name as written,
the header-row texts and the candidate columns — **structural labels only, no
data rows** — so it can leave the workspace and the strings be added to the
synonym tables (`extractor.discovery` / `extractor.vdd` / `extractor.frd`, in
an overlay). Until then, place the roles by hand:

```yaml
# answers.yaml — (document, sheet, role) -> column header text, index or letter
answers:
  - document: sttm
    sheet: "FEED_1_MAPPING"            # as written in the workbook
    layer: stage                       # needed when the role is open in two bands
    role: table
    column: "Target Table Name in DL"  # header text (compared normalized)
  - {sheet: "FEED_1_MAPPING", layer: stage,    role: schema,      column: T}
  - {sheet: "FEED_1_MAPPING", layer: stage,    role: column,      column: 22}
  - {sheet: "FEED_1_MAPPING", layer: stage,    role: target_type, column: W}
  - {sheet: "FEED_1_MAPPING", layer: standard, role: table,       column: "Target Table Name in DL"}
  - {sheet: "FEED_1_MAPPING", layer: standard, role: column,      column: 29}
  - {sheet: "FEED_1_MAPPING", layer: standard, role: target_type, column: AD}
gaps:                                   # choice / layer questions, by question key
  "feeds[0].file_format": {value: "Fixed Width"}
pairing:                                # an undecided content pairing (§7)
  "STTM.xlsx": {frd: "FRD.docx", vdd: "VDD.xlsx"}
```

```bash
codegen layout       --workbook STTM.xlsx --frd FRD.docx --answers answers.yaml --require-complete
codegen extract-sttm --workbook STTM.xlsx --frd-contract frd.contract.json \
                     --answers answers.yaml --out sttm.contract.json
```

An answer may set ANY role, open or not (v0.5.1): it lands with `source=user`
through the same merge and validation as the dialog's answers, and where it
conflicts with a synonym / model / cached placement the answer wins (`NOTE …
overrides column N (synonyms) with column M`). An entry that names no sheet /
band of the document is reported, never applied elsewhere. The schema is a
REQUIRED role in both target bands, so a profile without it always asks. In
the UI the same questions appear in the layout dialog (state `needs_layout`):
choose, **Continue**; **Proceed with unresolved** reads the remaining roles as
empty and gate-flags them; **Re-resolve layout** starts over past the caches.

**A cached profile that is wrong** (the 2026-09-21 run was stuck on one that
lacked the schema): nothing needs deleting. A runtime entry made under other
synonym tables, or one that lacks a required role, is ignored and re-resolved
on its own; to force it, `codegen layout … --refresh` (the notebook's
`refresh_layout` widget, the UI's "Re-resolve layout" checkbox) bypasses every
cache and overwrites the entries. When a model answer is rejected the full
reasons are in `<state>/layout_profiles/rejections/<fingerprint>.json`.

## 7. Pairing by content

Choosing an STTM scores every FRD and VDD candidate on what the documents
say — FRD feed / object name in the STTM's header region, target tables and
schemas against the STTM's bands, file patterns against its file-details rows
(the one-block / many-files FRD lists file names as "tables"; both are
compared); VDD FILES-sheet patterns, format, delimiter and cadence against the
STTM's file and meta rows. The ticket number and the file-name stem are two
weak signals among several. A candidate is paired only when it reaches
`inputs.pairing.min_score` **and** leads the next by `margin`; otherwise the
top candidates — each with its score and the cells behind it — are asked in
the layout dialog when the run starts, or printed by `codegen pair --sttm X`
with the `pairing:` remedy for the answers file. An explicit
`demo.pairing_map` (STTM → FRD) or `demo.vdd_pairing_map` (STTM → VDD) entry
(overlay) decides IMMEDIATELY — no candidate is read first — and both take
the same form: canonical stems (lower-case, the upload prefix and a " (n)"
copy suffix stripped, no extension), e.g.

```yaml
demo:
  pairing_map:
    "sttm_<stem>": "frd_<stem>"
  vdd_pairing_map:
    "sttm_<stem>": "vdd_<stem>"
```

A manual pick in the chooser always wins. When no document says anything in
common, the pre-0.5 name rules (unique shared ticket, else unique name stem)
still apply.

**VDD pairing never reads a document on the request path (M15d).** Every
workbook the background index has already classified as a dictionary is
scored in memory from the index's stored facts; one the index has not reached
yet is scored by its name only and listed as *not yet indexed* on the outcome
— and when the index does reach it, the pairing is re-scored and the chip
updated (a run in progress is not affected; the next one is; a manual pick is
never replaced). At App start the index reads, in this order: the folder
`selection.json` names, then every workbook classified or likely by name
(`vdd`, `dictionary`) to be a VDD, then the rest; the App log says
`index warm-up: all VDD candidates indexed` when the dictionaries are in.

## 8. Deploy and redeploy

First deploy — **Compute → Apps → Create app → Custom** → name `codegen-agent`
→ source code path: the Git folder of `staging` → Resources: the serving
endpoint (§4) → Create. The shipped `app.yaml` sets the command and runs
Layer 2 live (no mock lock); add the workspace values as App env:

```yaml
env:
  # - {name: CODEGEN_FORCE_MOCK_PROVIDER, value: "1"}        # only while CAN_QUERY is missing
  - {name: CODEGEN_EXTRA_INPUT_DIRS, value: "workspace:/Workspace/Users/<user>/codegen/pairs"}
  - {name: CODEGEN_STORAGE_INPUTS,   value: "workspace:/Workspace/Users/<user>/codegen/inputs"}
  - {name: CODEGEN_STORAGE_STATE,    value: "workspace:/Workspace/Users/<user>/codegen/state"}
  - {name: CODEGEN_STORAGE_OUTPUTS,  value: "workspace:/Workspace/Users/<user>/codegen/outputs"}
  - {name: CODEGEN_CONFIG_OVERLAYS,  value: "<extra overlay(s), applied on top of config/overlays/acfc_env.yaml>"}
  - {name: CODEGEN_LAYOUT_PROVIDER,  value: "live"}           # optional, §5
  - {name: CODEGEN_NOTIFICATION_EMAILS, value: "<prod-support DL>"}
```

Keep a workspace-specific `app.yaml` out of the shared branch (a user email in
a path is a workspace identifier).

Redeploy sequence, every time `src/` or `ui/` changes:

1. Pull `staging` in the Git folder.
2. Check `requirements.txt`'s `codegen-version-marker` differs from the
   deployed one (it moves with the `pyproject.toml` version — 0.5.8 now). The
   Apps runtime caches the installed environment keyed on that file; an
   unchanged marker serves stale code.
3. `databricks apps deploy codegen-agent --source-code-path /Workspace/<path-to-the-git-folder>`
   (or **Deploy** in the UI).
4. Open the App → Generate → **Choose documents…**: the pair folders list
   under their folder names (`pairs/pair_1`, …). An input root the App cannot
   list is reported by name with the API's message, and the rest still lists.
5. After a restart nothing local survives: selections reset; past runs reload
   from the outputs role.

`ui/frontend/dist` is tracked, so the Git folder carries the built bundle —
no Node toolchain is needed in the workspace (there is no `npm` on the
serverless image).

### The notebook fallback

`acfc_run.py` (repo root, Databricks notebook source) runs one pair from a
serverless notebook with the same storage URIs as widgets: it downloads the
pair folder by API, pairs by content, resolves the layout with the answers
file (writing `unresolved_headers.md` and stopping when roles stay open),
extracts, generates in `rfc` mode and pushes the outputs to the outputs role.
Since v0.5.1 the FRD contract is the one the LAYOUT step writes
(`--frd-contract-out`: the pair-resolved contract — a feed the FRD leaves
unnamed is named after the STTM stage band), the conventions profile / IIG /
playbook templates are widgets passed to `generate` (never an edit of
`config.yaml`; `generate` used to drop `--profile` / `--vdd` silently), and
`refresh_layout` re-resolves past the cached profiles.
Use it when the App is stopped or its service principal has no access yet —
the notebook runs as the user, whose own folders need no sharing.
Its last cell is a summary of every `codegen` step's exit code (below) and
lists every `QUESTION` / `UNRESOLVED` line together, so a held-back feed is never lost in
the scroll; when every feed needs an answer, `extract-sttm` writes no
contract and the notebook stops before `generate`, saying so.

### CLI exit codes (`codegen --help` lists them)

| Code | Meaning |
| --- | --- |
| `0` | ok — every feed the command produced or was asked for is done (PASS / PASS_WITH_FLAGS). A sheet held back for an answer still prints its `QUESTION` lines; `INPUT_NEEDED` lines (a workbook cell left empty) never change the code. **`generate` (post58):** workbooks written and every open line non-blocking (`INPUT_NEEDED` only) = outcome `PASS_WITH_OPEN_INPUTS` (an `OUTCOME` line on the console) |
| `1` | failed — a feed FAILed its gate, or a command could not complete (`1` wins over `3`) |
| `3` | NEEDS_ANSWERS — **`layout --require-complete`**: columns left unplaced or questions open (one `UNRESOLVED` / `QUESTION` line each — layout is the first stage, so this is how a pair with unplaced columns reads NEEDS_ANSWERS, not FAILED); **`extract-sttm`**: NO feed produced a usable contract (nothing written: every sheet is held back, or `--require-complete` with layout roles open); **`generate`** (post58): at least one blocking `QUESTION` / `UNRESOLVED` line is open, whether or not a workbook was written — a held-back feed, a value no document states, a required environment value unset (mock and live), the per-file LOB question. A workbook with an empty storage account is not deployable, so the run never reads as a pass |

**Generate outcomes (post58), `CODEGEN_STAGES.json`.** `stages.generate.status`
is one of `CRASHED`, `FAIL`, `GATE_FAIL`, `NEEDS_ANSWERS`,
`PASS_WITH_OPEN_INPUTS`, `PASS` (most severe first;
`codegen.run_stages.OUTCOMES`). `questions` lists every open line the run printed
as `{line, key, scope, blocking}`:

- `QUESTION` / `UNRESOLVED` are `blocking: true`. In the App these are the
  "Answers needed" list and the "required (blocking)" environment values.
- `INPUT_NEEDED` is `blocking: false` (the App's "not blocking" banner).

Each generated feed's entry carries `written: true|false` (a CRASHED feed's
partial files are removed; a GATE_FAIL feed's are under `quarantine/`) and `open:
{blocking, non_blocking}`. A NEEDS_ANSWERS run can therefore still have written
workbooks — the App shows them for review; they are not deployable until the
blocking lines are answered.

The harness reads a pair's outcome with `run_stages.pair_outcome(steps,
out_root)`, where `steps` maps each codegen step to its exit code. The result is
the worst step. Generate's status is taken from the manifest when the
manifest's `exit` matches that step, and the other steps by their exit code.
`acfc_run.py` prints it as the `outcome` line of its summary.

The two branches, so a partial workbook never stops the feeds that are ready:

- `extract-sttm` with at least one usable feed writes the contract and exits
  `0`; the held-back sheets are in the contract (`needs_answers`) and printed
  as `QUESTION` lines. With none, it writes nothing and exits `3`.
- `generate` processes every feed that has a contract and prints the held-back
  feeds' `QUESTION` lines (with `--feed X`, only X's). Since post58 those lines
  are blocking: the run exits `3` (NEEDS_ANSWERS) with the ready feeds' workbooks
  written (`written: true`). With `--feed X` where `X` is held back, it
  generates nothing and exits `3`.

Four labels, ONE line each, all in the same form (the label padded to 15
columns, the key, ` — `, the reason). Only the first two are BLOCKING answers
owed — **NEEDS_ANSWERS is triggered by these QUESTION lines (UNRESOLVED = the
QUESTION form for a column placement) only**; the ACFC harness records their keys
(`docs/acfc/HARNESS_EXIT_CODES.md`, `origin/acfc/harness-exit3`; its
`_NEEDED_KEY_RE` matches QUESTION / UNRESOLVED only). `INPUT_NEEDED` (2026-10-14,
D1 post44) is owed but NOT blocking, and `NOTE` is informational — neither ever
makes a pair NEEDS_ANSWERS:

```
QUESTION       feeds[2].stage_target.tables — <reason> (feed …, sheet sheets[<i>]; answer under gaps: in answers.yaml)
UNRESOLVED     sheets[<i>]/<layer>/<role> — <reason> (place it under answers: in answers.yaml)
INPUT_NEEDED   run.environment — <question> (run-level, once for every feed; not blocking — give it under inputs.run and rerun generate --answers)
INPUT_NEEDED   feeds.<feed>.active_start_date — <question> (feed …; not blocking — the workbook is written without it, the cell empty or with the default named; give it under inputs.feeds.<feed> and rerun generate --answers)
NOTE           sheets[<i>]/source/pii — <reason> — informational, not required to run
```

**Sheets by position (post57).** A key never carries a sheet NAME (the D1 post55
run's 10 leak hits were all sheet names in these keys): `sheets[<i>]` is the
workbook's i-th sheet, 0-based like `feeds[<i>]` (the coordinates tier's
`STTM sheet <i+1>`). The name stays ACFC-side — the answers template's
`sheet_name:` reading aid and `unresolved_headers.md`. An answers-file entry may
give `sheet: "sheets[<i>]"` or the name as written (`codegen.layout.sheet_refs`).

**INPUT_NEEDED scopes (post47).** RUN-level inputs — the environment
(`run.environment`, or `run.environment.<key>` per key a custom environment
leaves unset) and the owed cells marked `scope: run` (APPLICATION_NAME
`run.application_name`, EMAIL_TO `run.email_to`) — print ONCE per run, in one
block before any feed line, sit in ONE block at the top of every feed report
(`**Run inputs needed: N**`) and under `inputs.run` in `answers_template.yaml`; an
answer applies to every feed. FEED-level inputs (ACTIVE_START_DATE, the DQ
INPUT_PARAMs) print per feed as `feeds.<feed>.<name>`, are counted in the feed's
`**Answers owed**` line and sit under `inputs.feeds.<feed>`. The App banner groups
the same way (`status.inputs_needed[].scope` run | feed). The older flat keys
(`feeds[<i>].<name>`, `"run.environment"`) still read.

```yaml
inputs:
  run:
    environment: {value: D1}
    application_name: {value: "…"}
  feeds:
    <feed>:
      active_start_date: {value: "2026-11-01 00:00:00"}
```

| Label | Printed when | Answer |
| --- | --- | --- |
| `QUESTION` | the run cannot complete a feed without a VALUE: a held-back feed's target (`feeds[i].stage_target.*`, a catalog no source or profile default states: `feeds[i].<layer>_target.catalog`), a file pattern, a disagreement between documents (the FRD's format cell naming another delimiter than the STTM: `feeds[i].delimiter`), a byte width, an FRD field the reader could not place (`feeds[i].file_format` / `lobs` / `stage_target.load_strategy` — Chunk B: these printed `UNRESOLVED`, which pointed at the wrong section), a sheet whose STTM lists no audit row (`feeds[i].audit_columns`, value `NAME:Type; …`, Type String / Timestamp — the framework's set is never added silently), the FRD pairing (`pair.frd`); post57: at generate, a value NO document states (`feeds[i].file_format` / `delimiter` / `file_name_patterns` / `stage_target.load_strategy` / `lobs` — formerly a FAIL "contract mismatch: value.unstated"), cited by contract field and the places searched; generate --answers applies it. Two documents stating different values stay a FAIL | under `gaps:` (`pairing:` for `pair.frd`) |
| `UNRESOLVED` | the run cannot complete a feed without placing a REQUIRED column: the field name, the stage / standard schema, table, column, type (`sheets[<i>]/<layer>/<role>`) — or without a band's LAYER no evidence names (`sheets[<i>]/band[<n>]/layer`, Chunk A; answered `source` / `stage` / `standard`; extract-sttm holds the sheet's feed back with the same line). Chunk B: extract-sttm also holds a sheet back with its unplaced required columns (instead of failing) when its extraction stops on them | under `answers:` (`layer: band[<n>]`, `role: layer`, `value: …` for a band) |
| `INPUT_NEEDED` | `generate` (exit `0`, the workbook WRITTEN, the cell left empty): an IIG cell no document states and no corpus value fills, the person owes it but nothing waits on it — `metadata.templates.<t>.owed_cells` (ACFC: ACTIVE_START_DATE, the per-RFC go-live date). Listed under `inputs:` in `answers_template.yaml` (the template header counts "N open question(s), M input(s) needed"); the feed report's header says "questions: N, inputs needed: M"; the App shows a non-blocking "inputs needed" banner (`status.inputs_needed`), never the Answers-needed pause | under `inputs.run` (run-level) / `inputs.feeds.<feed>` (feed-level), read by `generate --answers` — fills the cell on the rerun |
| `NOTE` | informational — an OPTIONAL column the layout could not place (it reads as empty), an FRD field not read (the gap chain fills it or a QUESTION asks; `extract-frd` on its own always says NOTE), a VDD role (VDD gaps are gate flags), the VDD pairing (`pair.vdd` — a run proceeds without a VDD) | none needed; placing it improves the output |

An FRD field is a QUESTION only while the pair-resolved contract
still lacks one the run cannot proceed without (format, stage load strategy,
LOBs, file patterns); the LOBs come from the STTM meta row `LOB` when the FRD
lists none. ONE answers file settles the chain: `layout --answers` and
`extract-sttm --answers` apply it pass after pass while an answer opens the
next question (a band's layer, then the columns it has no synonym for; a
table's columns, then which file feeds it — `cli.ANSWER_ROUNDS`), keeping the
earlier answers; the cold-pair drill (`tests/test_cold_pairs.py`) pins it. `--require-complete` (layout, extract-sttm) stops on the
owed items only — optional columns never stop a run. A clean pair prints no
QUESTION / UNRESOLVED line at all (`tests/test_answer_labels.py`: pair 1 —
layout, extract-frd, extract-sttm, generate; pair 4 — layout, extract-sttm,
generate).

A human `NEEDS_ANSWERS` summary line precedes the QUESTION lines; the harness
ignores it. The harness scans every pair's stdout for QUESTION / UNRESOLVED at
the END of the pair, whatever the exit codes (HARNESS_EXIT_CODES.md, 517919c),
so the keys of a partial extraction (exit `0`) are recorded too and the pair
reads NEEDS_ANSWERS — which is why informational items AND non-blocking inputs
(`INPUT_NEEDED`) must never use those two labels; `tests/test_iig_corpus_cells.py`
pins it (a feed with only an INPUT_NEEDED line exits `0` and writes the workbook;
the same feed plus one QUESTION exits `3`; the harness regex never reads an
INPUT_NEEDED line). The key is printed verbatim (a sheet name's spaces kept; only a
line break becomes a space) — the harness's `_NEEDED_KEY_RE` captures
everything up to ` — `. `tests/test_harness_answer_lines.py` parses every line
with that regex, copied verbatim from the harness doc.

## 9. What to compare against the pair-1 golden

Run pair 1 (`f1_pair_1.docx` + `pair_1_family_a.xlsx` + `pair_1_v1_segments.xlsx`)
under `acfc_prx` / `iig_v2` / `main_single` with the pair-1 overlay loaded,
then check (this is exactly `tests/test_m4_acceptance.py` and
`tests/test_m5_rfc_package.py`):

- `framework/ACCUM_DDL.txt` (and the copy in `RFC######_ACCUM/`) is
  byte-identical to `fixtures/acfc_shapes/pair_1/golden/ACCUM_DDL.txt` —
  including the `Decimal(17,2)`→`Decimal(22,2)` run, which the gate flags
  (`drag_fill_suspect`) and never alters.
- `config_rows.xlsx` / `ACCUM_IIG.xlsx`: eight sheets in the golden's order,
  identical headers, row counts 4/1/4/1/3/3/8/2, and EVERY cell accounted for
  (`test_pair1_every_iig_cell_and_the_ddl_are_pinned`, 2026-10-08): equal to the
  golden; or open — blank, flagged `iig_blank:<SHEET>: …`, where the golden
  carries an engineer / environment / audit value; or the masked OBJECT_ID
  sequence (`SYN-OBJ-<n>` = `<n>`); or a deviation pinned with its reason (the
  open framework questions below). The pair-1 overlay pins the PRX feed family
  (`family_conventions`: LOB blank, STGDELTA unknown key `'NA'`, its own
  STGDELTA OBJECT_NAME), so those cells equal the golden.
- Verdict `PASS_WITH_FLAGS` with `segments_from_sttm`, `file_pattern_from_sttm`,
  one `drag_fill_suspect`, eight `iig_blank` (one per sheet), the `playbook_blank`
  set, `rfc_number_unanswered` (until the FAQ answers it) and the six
  `faq_unanswered` questions. No `vdd_*` flag.
- The package: `RFC######_ACCUM/ACCUM_DDL.txt`, `ACCUM_IIG.xlsx`,
  `RFC######_ACCUM_Deployment_Playbook.xlsx`, `MANIFEST.md`.

Cells the golden fills that the fixture universe cannot determine (per-file
`SOURCE`/`FREQUENCY`, `TGT_REFRESH_TYPE` Overwrite on the stage legs, the
handler's `VERSION`/`SEGMNT_TYP`/`FILE_TYPE`/`EXTENSION`, the email wording)
are expected to differ or be blank — they are the open questions for the
framework team listed in `CLAUDE.md`.

## What feature/multi-table adds (0.5.8.post19, 2026-10-09 — not merged, not deployed)

Design and status: `docs/acfc/MULTI_TABLE_DESIGN.md`; the night's record:
`docs/acfc/OVERNIGHT_2026-10-08.md`; owner questions: its §7a Friday checklist.

- **One STTM, several tables; one feed, several files.** Tables = the distinct
  (catalog, schema, table) triples of each STTM band (Stage and Standard band
  per row); files = the distinct patterns, a `<LOB>` pattern expanded per listed
  LOB. `ADLS_DELTA_INGESTION_DETAILS` = one row per file into the detail table;
  `STGDELTA_STDDELTA_INGESTION_DET` = one row per table; `DATA_QUALITY_RULES` keyed
  per file, with the header / trailer split row when they are separate tables;
  `DATA_FACTORY_PIPELINE_SCHEDULE` = four structural rows when no inventory overlay
  supplies them. `OBJECT_ID` = 1..n within the group (ADLS / DQ).
- **Catalogs:** STTM band → FRD label → `default_catalog`, a disagreement flagged
  `catalog_conflict:<layer>`; `conventions.catalog_map` maps the logical catalogs
  (overlay table above).
- **Feed-family conventions:** `family_conventions` (overlay note above).
- *(Both retired since: the file in post194, the `emit_dml` / `dml:` switches in
  D4(d), 2026-12-04 - an overlay that still sets them is ignored with a notice.)*
- **New artefact `framework/metadata_inserts.sql`** (on EVERY framework run since
  0.5.8.post17; the DML switches — `conventions.profiles.acfc_prx.emit_dml` and
  `dml.enabled` — now gate only the runner notebooks
  `Insert_scripts_config_table_<env>.py` that execute it): the metadata rows
  that define the feed's tables and pipelines in the SQL Server metadata DB — what
  the client calls the "DDL"; the framework creates the Unity Catalog tables from
  them, and `<FEED>_DDL.txt` stays as the CREATE reference, now one block per
  table. Written from the same cells as `<feed>_IIG.xlsx`, one INSERT per IIG row;
  every open cell is a `<<COLUMN#n>>` placeholder (column + row within its sheet),
  so the engineer fills every one before the script parses or runs. It opens with
  an index of every table by its mapped three-part name. It differs from the
  workbook by three rules, stated in its header: (1) a value map
  (`ACTIVE_FLAG` / `ACTIVE_RULE_FLG` `'Y'` → `'S'`, `dml.db_value_map`), (2) a
  forced-NULL set for columns the framework fills itself (`DAY_OF_SCHEDULE`,
  `UDF2`–`UDF5`, the SLA columns, `CLAIM_TYPE_ID` — `dml.db_null_columns`),
  (3) audit defaults (`GETDATE()`, `@RFC_NUMBER`) plus a placeholder per open
  cell; `ACTIVE_FLAG` and `DAY_OF_SCHEDULE` are unconfirmed (Friday checklist
  9, 10). It checks
  before the first INSERT that every PIPELINE_ID / GROUP_ID / key is unused,
  reuses or inserts the source file connection, and runs as one transaction
  (`XACT_ABORT` + TRY / CATCH: a failed guard or insert rolls everything back).
  **`config_inserts_<env>.sql` is retired** (its knowledge ported; one
  placeholder per row replaces its shared `@OBJECT_ID` / `@PIPELINE_ID`);
  `config_rows.xlsx` stays the approval artefact.
- **Scorecard over every sheet:** `python scripts/iig_scorecard.py --all-sheets
  --generated <feed>_IIG.xlsx --real <real IIG>.xlsx [--summary-only]` — rows
  paired by key, a score per sheet and in TOTAL
  (`docs/acfc/IIG_SCORECARD_2026-10-07.md`).
- **The first ACFC run on real documents (0.5.8.post20)** — four defects, each
  reproduced on synthetic documents in `tests/test_acfc_run1_defects.py`:
  1. *Key lookup by (segment, field name).* A field every record carries
     (`REC_TYPE` in header, detail and trailer, three target columns) resolved
     last-wins to the trailer's column → `KeyError` in the emitter. The Detail
     table's natural key is now resolved inside the Detail segment; a key that
     no resolved segment carries is dropped with `key_column_not_in_table`.
  2. *STTM robustness.* (a) A FILE_DETAILS row that does not fit the row schema
     (`<label> = <value>` text, a note with no file name, prose in the file-name
     cell, every filled cell italic / coloured) is skipped by every reader and
     listed in the contract notes + one `file_details_annotation_skipped` flag
     per row — never read as a file. (b) Blank Schema / TableName cells on a
     mapping sheet: table from the feed's File Details target-table cell
     (`extractor.file_details_headers.target_table`) or the FRD's only table,
     schema from the FRD or the layer convention (`conventions.default_schema`)
     — each `sttm_target_missing:<layer>.<schema|table> source_used:<source>`
     (the M9 `sttm_unstated:` flag renamed). Nothing supplies it → the feed is
     **NEEDS_ANSWERS**: held back with the exact answers-file key
     (`gaps: {"feeds[i].stage_target.schema": {value: …}}`, also `.tables` and
     the `standard_target` pair); the other feeds extract and generate. The CLI
     prints one `QUESTION` line per key and exits as the "CLI exit codes"
     section says (since post22: `3` only when no feed is usable / the feed
     asked for is held back); the App lists the feed as set aside with the key. In a multi-sheet split, a sheet with no table still gets its own
     derived feed (named after the sheet) so its key is precise.
  3. *Path normalisation.* Derived landing / target paths drop trailing
     punctuation, collapse doubled / backslash separators and — when the
     template's `path_case: lower` says so — lowercase the input-derived
     segments (shape literals such as `Processed/` stay as configured). Every
     change is a `path_normalised:<cell> — before '…' after '…' (…)` flag; the
     derivation gate checks the normalised value (also the DDL `LOCATION`).
  4. *ruff safe fixes before the gate.* The ruff check applies ruff's SAFE fixes
     (`--fix`, never `--unsafe-fixes`), re-syncs the assembled notebook from the
     fixed modules, and judges what remains; the fixes are the `ruff_fixed`
     flag (PASS_WITH_FLAGS, never FAIL). A finding without a safe fix still FAILs.
- **The first real-row scorecard (0.5.8.post21)** — the three SD
  feeds against their actual config rows; each finding is a general rule or a
  feed-family convention (`tests/test_sd_scorecard_rules.py`; the pair-1 and
  pair-4 full-cell goldens unchanged):
  1. `SRC_FILE_DELIMITER` (and the generated reader) is the character — a stated
     word goes through `extractor.delimiter_words`; with nothing stated the
     extension decides (`.csv` `,`, `.psv` `|`, `.tsv` tab; `.txt` needs the FRD),
     flagged `delimiter_from_extension`.
  2. `OBJECT_NAME` = the pattern minus wildcards, extension and trailing date /
     time tokens (`object_name_strip_tokens`); `SRC_FILE_NAME` by family
     (`src_file_name`: `pattern` — pair 1 / pair 4 — or `prefix_star`, the SD
     rows: `<name>*`). One ADLS row per pattern, never `;`-joined.
  3. `SOURCE` = the vendor display name (a trailing id / code after an en-dash or
     a spaced hyphen dropped; the full label in the tooltip).
  4. Audit columns by family (`audit_columns`, `audit_type_case`): the SD family
     (`acfc_env.yaml`) writes `LOB, SRC_FILE_NAME, REC_CREATION_TIME,
     REC_UPDATED_TIME` in the data columns' casing; PRX keeps the STTM's three.
  5. `SRC_DATA_TYPE` for a file source is `String:<target>` (`file_source_type`);
     a different STTM source type is flagged `src_type_coerced_string`.
  6. `RECYCL_*` are derived when a document states the recycle (Y, the recycle
     table, the `RECYCL_ADLS_PATH` shape, the window days); otherwise by family
     (`recycle_unstated`): **open** for the engineer to confirm, the
     convention-shaped table / path in the tooltip (shipped default and the SD
     family) — never an asserted N — or `N` (the pair-1 / pair-4 goldens).
  7. `FREQUENCY` (and the schedule's `PIPELINE_FREQUENCY`) = the PIPELINE RUN
     cadence (flipped in 0.5.8.post22): the FRD's run / schedule / refresh
     statement (the FRD reader records the document's cadence sentences as
     `frequency_mentions`), else the `DATA_FACTORY_PIPELINE_SCHEDULE`
     inventory's frequency; the file-delivery cadence goes in the tooltip and,
     when it differs, the cell is flagged `frequency_delivery_differs` with both.
     No run statement: the delivery cadence, as before. Friday checklist item 11
     (confirm, not ask).
  8. Gate: a Spark session that cannot be configured (`CANNOT_CONFIGURE_SPARK`)
     makes `generated_tests` CHECK NOT RUN (`spark_unavailable`), never FAIL;
     `ruff format` rewrites every emitted .py before the lint (`ruff_formatted`)
     — the notebook-mode snapshot was re-based for exactly that (37 hashes:
     modules, the notebooks assembled from them, the reports).
  9. A VDD missing more than `extractor.vdd.scope_mismatch_ratio` (0.8) of the
     STTM's fields is ONE `vdd_scope_mismatch` flag.

## What v0.5.8-acfc adds (Generate works right after a restart)

Starting a run now supersedes the startup **restore** job instead of being
refused by it ("'the recorded selection' is still being selected"). On a slow
workspace that restore takes seconds per document, and it is not the person's
act. Found by the new end-to-end test below, not on site.

**A whole live run under remote roles is now tested**
(`tests/test_remote_run_e2e.py`): inputs / state on a fake workspace, outputs
on a fake volume, the real `_execute` — generate, list, push. Both v0.5.6 and
v0.5.7 were App-only failures that a green suite missed because every other
run test uses the default LOCAL roles; this one covers that shape.

## What v0.5.7-acfc adds (a run with a REMOTE outputs role finishes)

With `storage.outputs` on a workspace / volume root, a run's working copy is
the role's temp directory (`/tmp/codegen_storage/outputs_<id>/…`) — outside the
App's code directory. The UI listed every generated file as repo-relative, so
`Path.relative_to` raised `'…' is not in the subpath of '/app/python/
source_code'` for EVERY feed and the App reported **"live run produced no
feeds"** with nothing published — after the generation itself had succeeded.
`ui/backend/service.py::display_path` now keeps the absolute path when a run
lives outside the checkout (the UI only needs the `/<feed_slug>/` segment).
Regression test: `tests/test_remote_outputs_paths.py` generates a real feed
into a root outside the repo.

## What v0.5.6-acfc adds (a document stays chosen)

- **Pairing and recording are best-effort.** Only locating and reading the
  workbook can fail a selection. When the FRD / VDD pairing raises, or the
  state role cannot be written, the step is a **warning** on the job and the
  STTM STAYS SELECTED. v0.5.4 / v0.5.5 failed the whole selection there: in
  the ACFC workspace the App's SP had CAN_EDIT (not CAN_MANAGE) on the state
  folder, `selection.json` could not be created, and choosing an STTM
  therefore selected nothing at all — the picker looked stuck. Grant
  **Can Manage** (§3) to have the choice survive a container restart; without
  it the agent still runs, and says so on the job.
- The page now polls the status the whole time the chooser is open, says in
  plain text why Generate is disabled, and shows a failed selection with the
  chooser CLOSED too (it used to be inside the modal only). A startup
  `restore` job no longer disables the chooser.
- **The UI bundle must match the backend.** The old bundle crashes (blank
  page) against the 202-job response of v0.5.5+: if the App serves a stale
  `ui/frontend/dist`, re-sync it — `databricks sync` honours a `.gitignore`
  in the staged tree and silently skips `dist` (§"Deploying"). Check the
  served page names the freshly built asset hash.

## What v0.5.5-acfc adds (the chooser can no longer hang the App)

The site record (`docs/acfc/APP_CHOOSER_BUG.md` on the run-records branch):
choosing the pair-1 STTM ran into the client's 180 s read timeout, and after it
EVERY endpoint timed out until the App was restarted. v0.5.5 removes each way a
request could wait on I/O or a runaway parse:

- **Choosing the STTM is a background job.** `POST /api/demo/workbook` answers
  **202 with the job** at once. The job runs locate → download → start parser →
  classify → pair FRD → pair VDD → record, each step bounded by
  `inputs.select_timeout_seconds` (120; the parser start by
  `inputs.parser_start_timeout_seconds`, 60). `GET /api/demo/status` carries it
  as `selection_job` — state `running | done | failed`, every step with its
  state (`timed_out` for a late one), `error {code: not_found | timeout | failed
  | superseded, message}` and the pairing outcome. The chooser shows the steps
  as they happen and, on failure, "Not selected — …". Nothing is selected until
  every step has succeeded; a Clear supersedes a running job; Generate waits
  while one runs. The lock guards state mutation only — no I/O under it.
- **Documents are opened in a child process** (`codegen.layout.docworker`), one
  for the background index and one for selections. A file that is not read
  within its budget gets the process **killed** (a thread can only be
  abandoned; an abandoned parse of a sheet that declares a million rows kept
  the App's process busy). The child is restarted on the next request. Pairing
  never opens a document in the App's own process: a candidate that is
  unreadable or not read in time scores on its NAME (listed as "not read" in the
  pairing outcome).
- **Upstream FRD contracts are OFF** (`upstream.enabled: false`, new). The FRD
  list, a selection and a failed run's hint never touch the SQL Warehouse. The
  App's service principal has no warehouse permission inside ACFC anyway — it
  was the `upstream_error` on the FRD list. When enabled, the listing refreshes
  in the background with a hard timeout (`upstream.timeout_seconds`, 20) and the
  FRD list shows "loading" meanwhile; an upstream FRD choice is a job too (202).
- **Remote folder listings are bounded** (`inputs.listing_timeout_seconds`, 30):
  a root that does not answer is reported under `input_errors` and its last
  known listing served.
- **One record of what is selected.** `status.selection = {sttm, frd, vdd}`; the
  workbook list's `selected` (and the new `selected_as`) and the status' STTM /
  FRD / VDD fields are all derived from it — on site the list said "selected"
  while the chooser said otherwise.

No new permission. After the redeploy (marker 0.5.5): open the chooser, choose
pair 1's STTM — the steps appear under the list; if a step times out it says
which, and the App keeps answering.

## What v0.5.4-acfc adds (the document chooser on the workspace backend)

- **The lists return at once.** `GET /api/demo/workbooks` (and the FRD list)
  return listing METADATA only — name, folder, size, modified — and never
  download or open a document. What needs a document's content is computed once
  per file version by ONE background task (`ui/backend/docindex.py`) and kept in
  the state role as `document_index.json`: a workbook's **kind by content**
  (`sttm` — a band row with stage + standard labels / `MAPPING-` sheets; `vdd` —
  a FILES / field-sheet header; else `unclassified`) and every document's
  pairing facts. Until a verdict exists the row shows **classifying…**. A file
  that cannot be downloaded or opened, or exceeds
  `inputs.classify_timeout_seconds` (60), shows **unreadable** with the reason —
  still listed, never retried on its own (only when its size / modified changes,
  or with **Retry**). Dictionaries are listed under the VDD heading, everything
  else under STTM; an unclassified workbook is badged, never hidden. The App's
  service principal therefore needs **Can Manage** on the state folder (§3) — it
  already did, for `decisions.json` and the layout cache.
- **A selection succeeds or says why.** Choosing an STTM downloads it (bounded
  by `inputs.select_timeout_seconds`, 120), pairs it and records the choice in
  the state role (`selection.json` — restored after a container restart). If any
  step fails the response is **HTTP 424 with the reason**, the chooser shows
  "Not selected — …", the STTM stays unselected and **Generate is refused** —
  never a silent fall back to the config default. The VDD route now finds a
  dictionary in ANY input root (it used to look in the local directories only:
  a VDD in a workspace pair folder answered 404).
- **Pairing on select, same folder first.** With `…/frd_sttm_pairs/pair_N/`
  folders the FRD / VDD candidates of the STTM's OWN folder are scored first;
  the other input roots only when that folder holds none. A pair folder holding
  exactly one candidate that no content signal decides (the real pair-1 STTM
  states `TBD` for its files, so nothing points at its dictionary) pairs by rule
  `same_folder`; two or more undecided candidates are a question among THEM. The
  outcome comes back in the select response — `pairing.frd` / `pairing.vdd` =
  `{chosen, rule, reason, scope, folder, candidates, question}` — and stays on the
  status.

## What v0.5.3-acfc adds (the fixed-width width chain)

Record: `docs/acfc/M9_FINDINGS.md` §6. The real pair-1 sheet writes `10,2` in
the Length cell of six Detail amount fields — a precision, not a byte width —
and v0.5.2 stopped on it before the gate. A Length cell is a width only when it
is an INTEGER; otherwise the width comes from the chain, each link flagged with
its cells:

1. STTM `End` − `Start` + 1, when both are integers — `width_from_sttm_span`;
2. the VDD's `End Position` − `Start Position` + 1 for the same field (matched
   by normalized field name + segment; its `Length` when it states no end) —
   `width_from_vdd`. **Pass the VDD** (`layout --vdd`, `generate --vdd`; the
   notebook does);
3. the question **`feeds[0].fields[<field name>].width`** — a text box in the
   dialog, or in the answers file (the CLI prints the full keys; the
   `unresolved_headers.md` report withholds the field name):

   ```yaml
   gaps:
     "feeds[0].fields[Amount (01)].width": {value: 13}
   ```

   `codegen extract-sttm --answers answers.yaml` carries the answers —
   `width_from_user`.

The `10,2` is kept as the field's precision (`Decimal(10,2)`,
`length_is_precision:<field>`); **a width is never derived from a precision**.
The fixed-width reader, the `ADLS_FIXED_WIDTH_HANDLER` `LEN` cell and the VDD
cross-check all use the resolved width. A field no link resolves stops
`generate` with a message naming its question.

## What v0.5.2-acfc adds (the first real v0.5.1 run)

Record: `docs/acfc/M9_FINDINGS.md` §5.

- **File patterns are a chain, not a hard stop in `extract-sttm`:** FRD (incl.
  its Object Name block) → STTM meta rows `File Names` / `File Name Example` /
  the File Details sheet → the VDD `FILES` sheet's `File Name Pattern` column →
  the question **`feeds[0].file_patterns`** (layout dialog: a text box; answers
  file: `gaps: {"feeds[0].file_patterns": {value: "a_*.txt; b_*.txt"}}`). Each
  fill is flagged `file_pattern_from_<object_name|sttm|vdd|user>` with its
  cell. Only `generate` stops, when the chain ends unanswered — pass the VDD to
  `layout` (the notebook does) or to `generate --vdd`.
- **Object Name as a block:** the real cell is stanzas — a `<line of
  business>:` line, the file name pattern on the next line. Blocks (several
  lines, or a nested label | value table) are read per line / row: feed name
  from an `Object Name` / `Feed Name` / `Name` label, files from a `File
  Name`-type label or any file-like value under another label
  (`extractor.frd.object_name_labels`).
- **`layout --refresh` reports who really placed each role.** Its second pass
  (the answers file) used to re-read the entry the first pass had just written
  and print `source=cache cache_hit=True`; it now continues from the first pass
  — also no second model call.
- **Exit code = gate verdict** (`PASS` / `PASS_WITH_FLAGS` → 0, `FAIL` → 1;
  the console headline is the report's verdict). A failed check prints its
  first lines (`CHECK FAILED ruff — …`). A check that could not RUN — `ruff`
  missing or unusable in the environment — is `ruff=not-run` plus the flag
  `check_not_run:ruff` (PASS cannot be claimed), never a FAIL: only findings
  fail a feed. Layer-2 sketches are never linted (they live in
  `candidates/candidates.json`).

## What v0.5.1-acfc adds (M9 — the 2026-09-21 pair-1 findings)

Full record: `docs/acfc/M9_FINDINGS.md`. In one list: the "… in DL" header
family, `Format` and the `Details` segment spelling are synonyms; the schema
is a required role (always asked); answers may set any role; the runtime
profile cache is keyed by the synonym tables, never trusts or stores a profile
without a required role, and has `--refresh`; model-answer rejections are
logged in full; band constants (schema / table / catalog) are read with their
cell as provenance and an unstated schema falls back FRD → config
(`conventions.default_schema`) before the hard stop; `Do Not Map` rows are left
out and flagged `field_unmapped:<field>`; `TBD` meta values are blanks; an FRD
target cell written as an inline layer block (`Staging Layer:` / `Table: …`)
is parsed per layer; an Object Name cell that lists `<label>: <file>` lines
gives the file patterns and the feed is named after the STTM stage band
(`frd_feed_name_unstated`); the contract matcher compares normalized table
names; `codegen generate` honours `--vdd` / `--profile` / `--iig-template` /
`--playbook-template`.

## What v0.5.0-acfc adds (M7.1 + M8)

- **Global correctness gates (M7.1):** SQL-literal, path-literal and derived-
  name cap checks are gate CHECKS for every profile (FAIL); sibling-type
  consistency is a global FLAG. `conventions.default_catalog` is a top-level
  key (provenance `config_default`); the iig_v1 synthetic `TGT_ADLS_PATH`
  slugifies its domain segments (`metadata.synthetic_path_slug`). Only
  conventions stay profile knobs (`emit_dml`, `require_qualified_names`).
- **Storage backends (M8.1):** `codegen.storage` — `local` / `workspace` /
  `volume` behind one interface; roles `storage.inputs|state|outputs`.
- **Input discovery + content pairing (M8.2):** `inputs.extra_dirs`,
  `codegen.pairing`, `codegen pair`.
- **Layout in a real workspace (M8.3):** `layout.provider: live`, the answers
  file, `--report-unresolved`, the profile cache in the state role, Python
  3.10 – 3.12.
- Earlier (v0.4.2, M7): `docs/acfc/METADATA_DB_SEMANTICS.md`, the one-block /
  many-files F1 reader, the derivation gate, the SQL Server DML deliverable
  (`config_inserts_<env>.sql` + the runner notebook; create the `dml:` secret
  scope before the first run). `config_inserts_<env>.sql` was retired
  2026-10-08 on feature/multi-table — `metadata_inserts.sql` replaces it.

## Open questions to raise with the document authors

- **MIDS FRD, Structural Metadata → ADLS Location, row "Individual Risk"**:
  the path ends in a period (`…\care_management\sdoh\socially_determined.`).
  The path gate FAILs a segment that ends in punctuation, so the
  individual-risk feed cannot ship until the FRD is corrected (an FRD typo
  to raise with the author) — the agent does not silently strip it.
- **MIDS FRD, Target Schema**: names no catalog; set
  `conventions.default_catalog` (above) or have the FRD state it.

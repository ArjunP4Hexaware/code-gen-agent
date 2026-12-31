# Leak ledger — values on origin that need the coordinated history purge

What is recorded here: the FILE, the commit that put the value on origin,
the commit that removed it from the working tree, and the CLASS of value.
Never the value itself. History is NOT rewritten by any session; the purge is
one planned, coordinated operation (every clone re-fetched afterwards).

Scanner: `python scripts/scrub_check.py <paths>` — `GENERIC_PATTERNS`, the
harvested raw denylist, and (2026-10-12) `structural_hits`: any e-mail address
outside the synthetic / example / `.invalid` / anthropic.com domains, and any
`/Workspace/Users/<user>` path whose user segment is not a placeholder.
2026-10-13: `copy_suffixed_document_name` (a downloaded copy's `(n).<ext>` suffix in a
name) and `document_title_phrase` (the SD document titles, held in the scanner
only as sha256 of their word pairs — `TITLE_PHRASE_SHA256`). Both phrases are
already in tracked config / docs / tests (`config/config.yaml` among them), so
these two classes guard push dirs and emitted artefacts, not the whole tree.

## Scrubbed in the tree, still in history (purge)

| File | Introduced | Scrubbed | Class | Count |
| --- | --- | --- | --- | --- |
| `codegen-outputs/iig_validation/round3/pair_2/score.json` (lines 2-4) | 535a0b3 (2026-10-12, D1) | 8ea75d8 | workspace_user_path + email_address (user segment of an ACFC workspace path) | 3 |
| `CLAUDE.md` (Databricks App deployment notes) | d7aa44c (2026-08-28) | the post31 commit (2026-10-13; `<deploy-contact>`) | email_address + workspace_user_path (the Hexaware build workspace's deploy user id) | 1 |
| `docs/acfc/fingerprints/pair_2_sd_home.json` | 95f87bb (2026-10-12; on origin through 382acb7 / 5411014) | the post31 commit (regenerated under the HMAC key) | unkeyed per-column value hashes of the home SD STTM — a plain sha256 of a short or low-cardinality column can be reversed by guessing | 56 (`column_hashes` over 5 sheets) |

## Present in the tree, NOT scrubbed — decision owed (Soham)

Found by the 2026-10-12 patterns / the harvested denylist over every tracked
file. Left in place on purpose: each was committed deliberately or is needed
as-is; listed so the purge decision covers them.

| File | Class | Count | Why it is there |
| --- | --- | --- | --- |
| `app.yaml` | email_address + workspace_user_path | 8 | the four ACFC storage roots (6f14a2d, committed on explicit instruction) — the App needs them; a purge would have to move them to App env |
| `.claude/skills/spiral-breaker/evals/baseline.json` | email_address | 3 | git author lines captured in an eval baseline |
| `tools/build_goldens.py` | harvested_raw_value (6-digit prod GROUP_IDs) | 2 | `PAIR_GROUPS` (860a798, D1) |
| `codegen-outputs/iig_validation/round2/routing_observed.md` | harvested_raw_value (6-digit prod GROUP_IDs) | 2 | round 2 notes (0b0e080, D1) |

## On `acfc-results` (D1's branch), not scrubbed there — purge

| File | Introduced | Class | Count |
| --- | --- | --- | --- |
| `codegen-outputs/iig_validation/round5/pair_2/RUN.md` | cf807a6 (2026-10-13, D1) | document_title_phrase + copy_suffixed_document_name (the pair's STTM / FRD file names) | 2 classes |
| `codegen-outputs/iig_validation/round5/pair_2/fingerprint_d1.json` | cf807a6 (2026-10-13, D1) | unkeyed per-column value hashes of the D1 STTM copies (no `key_id`) | 57 |

From round 6 on, `scripts/run_round.py` writes the push dir: inputs only as
`<STTM>` / `<FRD>`, the fingerprint structure-only, the keyed one kept in the
work dir.

## The harness leak gate

post75: the gate is in this repo — `src/codegen/leakgate.py` — and the container
runner, `tools/iig_diff.py --export-scrubbed` (`--gate-pairs`) and
`scripts/scrub_check.py --leak-gate PAIRS_DIR` call it. The static denylist and
the client terms stay out of the repo: the static list is a file on the state
volume (`<state root>/leakgate/denylist_local.txt`, or `CODEGEN_LEAKGATE_DENYLIST`),
the harvested terms come from the run's own input documents. Its dictionary
fallback (no wordfreq) is the repo-token dictionary, which leaves out every file
this ledger's baseline lists. The cluster's codegen-watch / pull_and_run notebook
still carries its own copy (not in this repo).

## 2026-10-15 — scrub backlog: the SD document-title phrases (visible, not tonight's work)

64 of the 68 known hits under `config/` + `docs/acfc/` are the `document_title_phrase`
class (a deny-listed SD document title phrase). Files and counts only:

| File | Hits |
| --- | --- |
| `config/config.yaml` | 1 |
| `config/overlays/acfc_env.yaml` | 1 |
| `docs/acfc/IIG_SCORECARD_2026-10-07.md` | 0 (aliased 2026-12-22) |
| `docs/acfc/METADATA_DB_SEMANTICS.md` | 0 (aliased 2026-12-22) |

**2026-12-22 triage (Soham: "Triage"):** the `docs/acfc/review/` deliverables, the retired `docs/acfc/metadata_inserts.sql` and the stray table-creation `.txt` were DELETED from the tree (still in git history); the two pair-group index `.csv` files MOVED to the state volume + the Workspace state copy (`iig_goldens/`, byte-checked; `tools/iig_keys.yaml` `state:` entries); two prose terms aliased `<client-term>`; the root `IIG test cells.xlsx` untracked. The rest are terms the tracked `src/` / `config/` / `tools/check/` already spell, rebaselined. History is unchanged (a rewrite is a force-push - not done).


## Known-hit baseline (2026-10-15)

`tests/test_tracked_scrub.py` scans every TRACKED file under `config/` and
`docs/acfc/` with `scripts/scrub_check.py` (generic patterns, the harvested raw
denylist when `inputs/reference_raw/` is present, the local term file
`CODEGEN_SCRUB_DENYLIST` names) and fails only on a hit whose (file, sha256) pair
is not in the rows below. One row per distinct (file, class, term), tab-separated,
the last column its occurrences (hits: one per xlsx cell / text file); the hash is
`codegen.term_hash.term_sha256` (strip, casefold, Unicode NFC, sha256 of the UTF-8,
hex) — never the term. The rows are generated, never hand-edited: regenerate them
deliberately with `python scripts/scrub_check.py --rebaseline`; the test never
writes. This file itself is not scanned (it holds only hashes).

<!-- known-hit baseline: begin -->
```
config/config.yaml	document_title_phrase	aa5ba889e06d6ba11931bc8aefd6ce5582456803046c1de93a7e01ebfeb6845f	1
config/config.yaml	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
config/config.yaml	local_denylist	d49cebb68e022339520468af9654645f06c2016e0059b3bdaf935e8b8c3ea563	1
config/config.yaml	local_denylist	e6fad0c139e1680d2749daf9ccf58e605350064ee29a407d071af27988fb75af	1
config/overlays/acfc_env.yaml	document_title_phrase	754350e1cd2f1b5159f33de64a1e85a597cbfb81f6d9783a59011c66273a537c	1
config/overlays/acfc_env.yaml	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
config/overlays/acfc_env.yaml	local_denylist	754350e1cd2f1b5159f33de64a1e85a597cbfb81f6d9783a59011c66273a537c	1
docs/acfc/BUG_FIX_LOG.md	local_denylist	d49cebb68e022339520468af9654645f06c2016e0059b3bdaf935e8b8c3ea563	1
docs/acfc/BUG_FIX_LOG.md	local_denylist	e6fad0c139e1680d2749daf9ccf58e605350064ee29a407d071af27988fb75af	1
docs/acfc/EDH_E2E_EXTRACTION_REPORT.md	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
docs/acfc/EDH_E2E_READER_RUN.md	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
docs/acfc/FRIDAY_2026-10-09.md	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
docs/acfc/FRIDAY_2026-10-09.md	local_denylist	dc023b861330468461d465b2474e7ba41c262edd8aa4c1cb990f3faf2833897c	1
docs/acfc/FRIDAY_2026-10-09.md	local_denylist	e6fad0c139e1680d2749daf9ccf58e605350064ee29a407d071af27988fb75af	1
docs/acfc/HEDIS_CONSUMPTION_STTM_SHAPE.md	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
docs/acfc/IIG_SCORECARD_2026-10-07.md	document_title_phrase	754350e1cd2f1b5159f33de64a1e85a597cbfb81f6d9783a59011c66273a537c	1
docs/acfc/IIG_SCORECARD_2026-10-07.md	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
docs/acfc/IIG_SCORECARD_2026-10-07.md	local_denylist	754350e1cd2f1b5159f33de64a1e85a597cbfb81f6d9783a59011c66273a537c	1
docs/acfc/MULTI_TABLE_DESIGN.md	local_denylist	42a50435b61a9db456faf324eb28831a590d62f2a499ebb629dfbdb238a78e26	1
docs/acfc/MULTI_TABLE_DESIGN.md	local_denylist	dc023b861330468461d465b2474e7ba41c262edd8aa4c1cb990f3faf2833897c	1
docs/acfc/MULTI_TABLE_DESIGN.md	local_denylist	e6fad0c139e1680d2749daf9ccf58e605350064ee29a407d071af27988fb75af	1
docs/acfc/OVERNIGHT_2026-10-08.md	local_denylist	e6fad0c139e1680d2749daf9ccf58e605350064ee29a407d071af27988fb75af	1
docs/acfc/rfc_capture/rfc_capture/goldens/pair_1/ACCUM_DDL.txt	local_denylist	d6f1b030f39b913f26d5329c0ed4963af04bb47f9822ca673fa06104878c6d31	1
docs/acfc/rfc_capture/rfc_capture/goldens/pair_1/ACCUM_DDL.txt	local_denylist	dc023b861330468461d465b2474e7ba41c262edd8aa4c1cb990f3faf2833897c	1
docs/acfc/rfc_capture/rfc_capture/goldens/pair_1/SCRUB_REPORT.md	local_denylist	d49cebb68e022339520468af9654645f06c2016e0059b3bdaf935e8b8c3ea563	1
docs/acfc/rfc_capture/rfc_capture/goldens/pair_1/SCRUB_REPORT.md	local_denylist	d6f1b030f39b913f26d5329c0ed4963af04bb47f9822ca673fa06104878c6d31	1
docs/acfc/rfc_capture/rfc_capture/goldens/pair_1/SCRUB_REPORT.md	local_denylist	dc023b861330468461d465b2474e7ba41c262edd8aa4c1cb990f3faf2833897c	1
docs/acfc/rfc_capture/rfc_capture/goldens/pair_1/SCRUB_REPORT.md	local_denylist	e6fad0c139e1680d2749daf9ccf58e605350064ee29a407d071af27988fb75af	1
```
<!-- known-hit baseline: end -->

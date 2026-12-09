# One FRD + several STTMs -> ONE IIG + ONE DDL (design note; BUILT: CLI post244, App post245)

Status: Soham's yes 2026-12-09. **post244 = the CLI, post245 = the App** (shape a; shape b refused loudly
until a real example shows it). The request came from Aruna via Soham
(2026-12-09): one FRD can be mapped by several STTMs, and the run must give one IIG and
one DDL, never one set per STTM ("running it multiple times isn't the move"). Decided:
the combined files are named after the FRD (D13, Soham 2026-12-09). Waiting on: a real
example set (the FRD + its STTMs), asked of Aruna 2026-12-09, saved as a Workspace
`frd_sttm_pairs/pair_<n>`. None of the 20 pairs has this shape: pair_20's "3 STTMs" were
one STTM uploaded 3 times.

## 1. What the agent does today (one STTM per run)

- **App:** one selected STTM (`ui/backend/demo.py` `selected_workbook`; `main.py`
  `POST /api/demo/workbook` replaces it), paired to one FRD (`demo._plan_pair`).
- **CLI:** `generate` takes one `--frd` / `--sttm`; `generate-all` loops
  `contracts.pairs`, one pair at a time.
- **Join:** `resolve.resolver.resolve_pair(frd, sttm)` joins every FRD feed to an STTM
  feed by `feed_id`. An FRD feed with no STTM feed (`feed.frd_only`) fails the WHOLE pair.
  Within a feed, FRD stage tables the STTM does not map are set aside (post160,
  `_set_aside_frd_tables`) or, if anything else disagrees, fail the feed.
- **Combined files:** `GenerateRun.write_combined` groups the kept feeds BY STTM
  (`sttm_name`) and writes one `<out>/combined/<STTM>_{IIG.xlsx, IIG_REVIEW.xlsx,
  DDL.txt, DDL_TestCases.*, LOG.md}` set per group. `run_artefacts.merge_payloads`
  already merges several feeds' IIG payloads (PIPELINE_IDs shifted, run-level rows once,
  `combined.dedup_rows` sheets deduped), and `merge_ddl` already merges several feeds'
  DDL (one block per table, stage before standard, `-- CONFLICT` when two definitions of
  one table differ - never a pick).

So two FRD + STTM runs today give two sets, and an FRD feed or table that lives in the
OTHER STTM fails or is set aside in each run.

## 2. The two shapes (which one is Aruna's is open until her example arrives)

- **(a) Feeds split across STTMs:** the FRD describes feeds F1..Fn, and each STTM maps
  some of them (e.g. one STTM per file).
- **(b) One feed's tables split across STTMs:** one FRD feed, its stage / standard
  tables mapped in different STTMs (e.g. one STTM per table).

The design covers both; the example decides which is built and tested first.

## 3. Proposal

1. **Input:** a run takes ONE FRD and N >= 1 STTMs (plus the optional VDD). N = 1 is
   exactly today's run, byte for byte (all goldens and the 20-pair check unchanged).
   - CLI: `generate --sttm` becomes repeatable.
   - App: the STTM picker allows several (a checkbox list beside the one FRD).
     Pairing proposes the STTMs whose content matches the FRD; the user confirms the
     set. A manual pick is never marked automatic.
2. **Each STTM is extracted and resolved against the FRD, as today.** No STTM is merged
   into another before resolution, so every value and citation keeps its own document.
3. **The join is judged over the UNION of the STTMs:**
   - (a) An FRD feed fails as `feed.frd_only` only when NO STTM maps it. An STTM feed
     the FRD does not name stays `feed.sttm_only`, as today.
   - (b) An FRD stage table is set aside (post160) only when NO STTM maps it. A table
     another STTM builds is "built from STTM <k>", never "set aside".
   - The same feed mapped by two STTMs is joined to both only if they agree on its table
     set. Otherwise it is a contract mismatch naming both STTM cells, never a pick.
4. **One combined set, named after the FRD (D13):** `<out>/combined/<FRD>_{IIG.xlsx,
   IIG_REVIEW.xlsx, DDL.txt, DDL_TestCases.txt, DDL_TestCases.xlsx, LOG.md}`. The
   FRD's name is cleaned like `sttm_name` (upload prefix, copy suffix, a leading /
   trailing `FRD` token dropped). With N = 1 the name stays the STTM's (today's).
   - **IIG:** `merge_payloads` over every kept feed of every STTM; run-level rows
     (grand master / master placeholder PIPELINE_IDs) are written once.
   - **DDL:** `merge_ddl` over every kept feed. A table two STTMs define differently
     gets `-- CONFLICT` (already built) plus a blocking QUESTION naming both STTM
     cells.
   - **Provenance banner:** the FRD + EVERY STTM, each with its name and sha256. The
     LOG.md lists which STTM each feed / table came from.
5. **Questions and answers:** the keys gain the STTM they belong to when N > 1
   (`sttm[<k>]/sheets[<i>]/...`); with N = 1 they are unchanged, so saved answers still
   apply.

## 4. Where the code changes (estimate)

| Area | Change |
|---|---|
| `cli.py` `generate` | `--sttm` repeatable; N STTM contracts |
| `resolve/resolver.py` `resolve_pair` | a multi-STTM entry that resolves each STTM and judges `feed.frd_only` / post160 over the union |
| `layout/resolve.py` `resolve_pair`, `split_frd_feeds_by_sttm` | per STTM, as now; the FRD split sees all STTMs' tables |
| `generate_run.py` `write_combined` | the group key is the FRD when N > 1; provenance lists all STTMs |
| `run_artefacts.py` | `frd_name()` beside `sttm_name()`; the LOG.md source column |
| `ui/backend` + frontend | several STTMs per run; pairing proposes the set |
| tests | a synthetic 1 FRD + 2 STTM pair for each shape, N = 1 byte-identity, the conflict case, `test_remote_run_e2e.py` |

Rough size: the backend in 2-3 sessions, the App in 1; the 20-pair check must show no
change (every pair is N = 1).

## 5. What it deliberately does not do

- It never merges the STTM workbooks into one file, and never picks between two STTMs
  that disagree.
- It does not support several FRDs per run.
- It does not change any N = 1 run.

## 6. Open, before code

- Aruna's real example (which shape, how many STTMs, whether any table is in two).
- Soham's yes on this note (a REQUEST: built only on his written yes).

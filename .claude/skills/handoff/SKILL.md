---
name: handoff
description: End-of-session (or before /clear) hand-off - update docs/RESTART.md, the session log in docs/CLAUDE_HISTORY.md and AGENTS.md (durable rules only), delete client copies, commit + push docs. Run when Soham says he is closing / clearing, or asks to update the markdowns.
disable-model-invocation: true
---

# /handoff

Once per session, not after every deploy (RESTART.md commits per deploy were 57% of the
week's commits).

1. **docs/RESTART.md** stays short: "Start here" (what each App runs: version, sha,
   deployment; anything running; the first check), "Open, in order" (each item: what,
   whose call), then the recipes. Move every State block older than this session into
   CLAUDE_HISTORY as "Retired RESTART.md block (<date>)". Target: under 300 lines.
2. **docs/CLAUDE_HISTORY.md**: append `## §[H<n+1>] Session <dates>: <topics>` - bugs and
   their causes, Soham's decisions (dated, his words where short), process slips and
   what prevents them next time. Then the retired RESTART block.
3. **AGENTS.md**: only rules that stay true across sessions (a dated "after postNN"
   note goes to RESTART / the history, never here). Keep it near 200 lines: a procedure
   belongs in a skill, a module-only rule in `.claude/rules/`.
4. `tools/check/pair_check.sh cleanup`; delete any other client copies in /tmp. List the
   session's own scripts in /tmp (`ls -t /tmp/*/*.py /tmp/*/*.sh`): one used twice goes into
   `tools/check/` / `tools/deck/` (no client text in it) before the commit - 2026-12-04 left
   two there until the review found them.
4c0. **Unsent message drafts:** `python -I tools/check/drafts.py list` - each one with its
   age goes into the reply (and into RESTART's open items when older than a week); a draft
   written this session goes there with `drafts.py add <slug> <file>` (never only in chat).
4a. **Soham's daily update** (give it in the reply, his voice, plain lines, no container /
   VM chatter): `MM/DD/YYYY Updates:` = what HE did today (from the session's commits and
   decks, not a colleague's), then `MM/DD/YYYY Action Items:` dated the NEXT WORKING DAY
   (a Friday's are the Monday's) = what he does then (from RESTART "Open, in order").
4b. **On a Friday (or the last session of a week): the decision list** - every open item
   whose call is Soham's or waits on someone, one line each: what, my recommendation, a
   yes / no he can answer, and its age; an item older than two weeks is re-asked or
   dropped (his call). It goes in the reply AND replaces RESTART's "Decisions for Soham".
4c. The deploy line(s) of the session's versions (BUG_FIX_LOG "Deployed", RESTART "Start
   here") go into this commit - never a commit of their own.
5. `python scripts/scrub_check.py` and `pytest -q tests/test_tracked_scrub.py` (zero NEW
   hits), commit the three files (+ any tools from step 4, the BUG_FIX_LOG deploy lines) with one
   `git commit -F`, fetch, push. Docs-only: no bump, no
   deploy.

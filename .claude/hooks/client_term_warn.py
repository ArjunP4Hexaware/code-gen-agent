"""PostToolUse warning (2026-12-22): a Bash call's output that contains a client term.

The leak gate's static denylist (the state volume's `leakgate/denylist_local.txt`) is
copied to /tmp/cgs by `tools/check/oauth_login.sh finish` / `denylist` after each login;
the hook reads its copy `denylist_hook.txt` (mode 600), from which the terms the tracked
src/ config/ tools/check already spell are dropped (public by AGENTS.md "Client
documents"); `CODEGEN_HOOK_DENYLIST` names another file. When a Bash call's
output holds one of its terms (caseless substring, as the leak gate matches static
terms), the hook tells Claude AT ONCE - the output is already in the session, so the
point is that nothing from it goes on into a reply, a file or a commit, and the
diagnostic is re-run through `tools/check/mask.py`. Five masking slips in the history
(a `sed` mask on `[^ ]+\\.docx`, raw answer keys, unmasked bundle names ...) were each
seen only afterwards.

It never prints a term: the warning names how many terms hit and their line numbers in
the denylist file. No denylist copy = no check (silent). Exit 2 + stderr reaches Claude.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

DEFAULT = Path("/tmp/cgs/denylist_hook.txt")
MIN_TERM = 4   # as codegen.leakgate.MIN_TERM


def load_terms(path: Path) -> list[tuple[int, str]]:
    """(line number, casefolded term) of every term line; [] when the file is missing."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    return [(n, line.strip().casefold()) for n, line in enumerate(lines, 1)
            if line.strip() and not line.lstrip().startswith("#")
            and len(line.strip()) >= MIN_TERM]


def hits(text: str, terms: list[tuple[int, str]]) -> list[int]:
    folded = text.casefold()
    return [n for n, term in terms if term in folded]


def _output_text(response) -> str:
    if isinstance(response, str):
        return response
    if isinstance(response, dict):
        return "\n".join(str(response.get(k) or "") for k in ("stdout", "stderr", "output"))
    return json.dumps(response, ensure_ascii=False) if response is not None else ""


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    if event.get("tool_name") != "Bash":
        return 0
    path = Path(os.environ.get("CODEGEN_HOOK_DENYLIST") or DEFAULT)
    terms = load_terms(path)
    if not terms:
        return 0
    found = hits(_output_text(event.get("tool_response")), terms)
    if not found:
        return 0
    print(
        f"Client text in this output: {len(found)} denylist term(s) (lines {found[:10]} of "
        f"{path}). Do not repeat any of it in a reply, a file or a commit; re-run the "
        "diagnostic through tools/check/mask.py (counts or masked words only).",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())

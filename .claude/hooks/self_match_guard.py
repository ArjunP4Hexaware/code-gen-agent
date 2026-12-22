"""PreToolUse guard (2026-12-22): refuse `pgrep -f` / `pkill -f` in a Bash command.

`-f` matches the full command line - including the shell running the command itself, so
a wait loop on `pgrep -f <word>` never ends and `pkill -f <word>` kills its own shell.
It bit three times (CLAUDE_HISTORY: exit 144; a wait loop that never ended; a 10-minute
hang on `until ! pgrep -f ...`). Wait on a PID file or a log line instead; stop a server
by its PID file. Only a pgrep / pkill in COMMAND position counts: a `grep 'pgrep -f'`
or an echo that merely mentions it passes.

Exit 2 + stderr = the call is blocked and the reason goes back to Claude.
"""
from __future__ import annotations

import json
import re
import sys

# a command position: line start, after ; & | ( or $( or a backtick, or after a
# loop / condition keyword; then pgrep / pkill with an option group holding f
_COMMAND = re.compile(
    r"(?:^|[;&|(`\n]|\$\(|\b(?:until|while|if|then|do|!|sudo|exec|xargs|timeout\s+\S+))"
    r"\s*(?:!\s*)?(p(?:grep|kill))\b((?:\s+-[A-Za-z0-9-]+)*)"
)


def offending(command: str) -> str | None:
    """The `pgrep -f` / `pkill -f` call in ``command``, or None."""
    for m in _COMMAND.finditer(command):
        flags = m.group(2) or ""
        for flag in flags.split():
            if flag in ("--full",) or (not flag.startswith("--") and "f" in flag[1:]):
                return f"{m.group(1)} {flag}"
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    if event.get("tool_name") != "Bash":
        return 0
    found = offending((event.get("tool_input") or {}).get("command") or "")
    if not found:
        return 0
    print(
        f"Blocked: `{found}` matches its own command line (the shell running it), so a wait "
        "loop never ends and a kill hits itself - three times in CLAUDE_HISTORY. Wait on a "
        "PID (`kill -0 $(cat x.pid)`), a log line or the process's exit; stop a server by its "
        "PID file (tools/check/serve_local.sh shows how).",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())

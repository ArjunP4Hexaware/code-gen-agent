"""The one mask for diagnostics over client files (AGENTS.md "Client documents").

Every word that is not already in the repo's own public text (`src/` + `config/` +
`tools/check/` - the check scripts hold no client text by rule, so their own labels such as
`trailing_in_band` print; Soham 2026-12-04) prints as `w`; pure numbers stay (counts are what we report) unless `--numbers` masks them too
(an error code or a member count can be client data). A word is `[A-Za-z0-9_]+`, so a
file name with spaces is masked word by word - the 2026-11-23 slip (`[^ ]+\\.docx`
missed spaced names) cannot recur.

    python -I tools/check/mask.py [--numbers] < output.txt     # filter
    from mask import mask_line                                  # in a check script
"""
from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORD = re.compile(r"[A-Za-z0-9_]+")
_SUFFIXES = (".py", ".yaml", ".yml", ".j2", ".md", ".json", ".txt")


@lru_cache(maxsize=1)
def known_words(repo: Path = REPO) -> frozenset[str]:
    """The words of the repo's public source: src/, config/ and tools/check/ (never docs/,
    fixtures or inputs)."""
    words: set[str] = set()
    for root in (repo / "src", repo / "config", repo / "tools" / "check"):
        for f in root.rglob("*"):
            if f.is_file() and f.suffix in _SUFFIXES:
                words.update(WORD.findall(f.read_text(encoding="utf-8", errors="ignore")))
    return frozenset(words)


def mask_line(line: str, *, numbers: bool = False, known: frozenset[str] | None = None) -> str:
    """``line`` with every unknown word as ``w`` (and every number as ``n`` when asked)."""
    vocab = known_words() if known is None else known

    def one(m: re.Match) -> str:
        word = m.group(0)
        if word.isdigit():
            return "n" if numbers else word
        return word if word in vocab else "w"

    return WORD.sub(one, line or "")


def main(argv: list[str]) -> int:
    numbers = "--numbers" in argv
    for line in sys.stdin:
        sys.stdout.write(mask_line(line.rstrip("\n"), numbers=numbers) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

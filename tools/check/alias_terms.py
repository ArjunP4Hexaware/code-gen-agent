"""Replace denylist terms in tracked files with stand-ins of the same SHAPE (2026-12-22).

    python -I tools/check/alias_terms.py --denylist /tmp/cgs/denylist_local.txt \\
        --lines 15,16,19 FILE [FILE ...]

Each chosen term (by its LINE NUMBER in the denylist - the term is never printed) gets one
random stand-in: a letter for each letter, a digit for each digit, every other character
kept (and a file name's extension), so lengths, separators and identifier rules hold.
The stand-in is applied case-preserving per character (`ABC_def` -> `QWE_rty`) and
caselessly matched, so the
UPPER and lower spellings of one identifier stay one identifier. A term that contains
another keeps the shorter term's stand-in at those positions, so derived names stay
consistent. Bytes are read and written raw (`fixtures/** -text`); a file whose text is not
UTF-8 is skipped and named. Prints per file the replacement count only. The stand-ins are
random (SystemRandom) and not stored: running it twice gives different ones, so pass
every file of one change in ONE call.
"""
from __future__ import annotations

import argparse
import random
import re
import string
import sys
from pathlib import Path

_RNG = random.SystemRandom()


_EXT = re.compile(r"\.[a-z0-9]{2,5}$", re.IGNORECASE)


def _shape(term: str, fixed: dict[int, str]) -> str:
    # a file name keeps its extension: format / delimiter logic reads it (2026-12-22)
    ext = _EXT.search(term)
    if ext:
        fixed = {**fixed, **{i: term[i] for i in range(ext.start(), len(term))}}
    out = []
    for i, ch in enumerate(term):
        if i in fixed:
            out.append(fixed[i])
        elif ch.isalpha():
            out.append(_RNG.choice(string.ascii_lowercase))
        elif ch.isdigit():
            out.append(_RNG.choice(string.digits))
        else:
            out.append(ch)
    return "".join(out)


def stand_ins(terms: list[str]) -> dict[str, str]:
    """casefolded term -> casefolded stand-in; shorter terms first, reused inside longer."""
    done: dict[str, str] = {}
    for term in sorted({t.casefold() for t in terms}, key=len):
        fixed: dict[int, str] = {}
        for inner in sorted(done, key=len, reverse=True):
            for m in re.finditer(re.escape(inner), term):
                if not any(p in fixed for p in range(m.start(), m.end())):
                    fixed.update({m.start() + k: c for k, c in enumerate(done[inner])})
        alias = _shape(term, fixed)
        while alias == term:
            alias = _shape(term, fixed)
        done[term] = alias
    return done


def _cased(alias: str, original: str) -> str:
    return "".join(a.upper() if o.isupper() else a for a, o in zip(alias, original, strict=True))


def apply(text: str, aliases: dict[str, str]) -> tuple[str, int]:
    if not aliases:
        return text, 0
    pattern = re.compile("|".join(re.escape(t) for t in sorted(aliases, key=len, reverse=True)),
                         re.IGNORECASE)
    count = 0

    def sub(m: re.Match) -> str:
        nonlocal count
        count += 1
        return _cased(aliases[m.group(0).casefold()], m.group(0))

    return pattern.sub(sub, text), count


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--denylist", type=Path, required=True)
    ap.add_argument("--lines", required=True, help="denylist line numbers, comma-separated")
    ap.add_argument("files", nargs="+", type=Path)
    args = ap.parse_args(argv)
    lines = args.denylist.read_text(encoding="utf-8", errors="replace").splitlines()
    wanted = [int(n) for n in args.lines.split(",") if n.strip()]
    terms = [lines[n - 1].strip() for n in wanted]
    if any(len(t) < 4 or t.startswith("#") for t in terms):
        print("a chosen line is a comment or shorter than 4 characters", file=sys.stderr)
        return 2
    aliases = stand_ins(terms)
    total = 0
    for f in args.files:
        raw = f.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            print(f"skipped (not UTF-8): {f}")
            continue
        new, n = apply(text, aliases)
        if n:
            f.write_bytes(new.encode("utf-8"))
        total += n
        print(f"{n:4d}  {f}")
    print(f"total replacements: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

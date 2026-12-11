"""READER_GENERALIZATION Phase 1's measuring tool: the statements of a document, and how
much of what today's reader extracted appears among them (coverage per field).

    statements.py dump <doc.docx | doc.xlsx> [--synthetic]
        every statement, one per line; masked (tools/check/mask.py) unless --synthetic
    statements.py coverage --frd <frd.docx> --sttm <sttm.xlsx>
                           --frd-contract <json> [--sttm-contract <json>] [--json]
        per contract field: values found as a statement value (exact), inside one
        (contained), or nowhere (missing) - field paths and counts only, never a value

A value is "exact" when some statement's value equals it (case-folded, whitespace
collapsed), "contained" when it appears inside one at word boundaries. Client documents:
read in place, the output is field paths (repo vocabulary) and counts only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))

from codegen.statements import Statement, frd_statements, norm, sttm_statements  # noqa: E402

# contract keys that are the reader's bookkeeping, not a value a document states
SKIP_KEYS = frozenset({
    "extraction_flags", "field_provenance", "_provenance", "provenance", "flags",
    "generated_date", "document_name", "source_document", "sha256", "frd_sha256",
    "sttm_sha256", "schema_version", "contract_version", "needs_answers", "cells",
    "layout", "dialect", "notes", "citations", "citation", "questions", "pending",
    "contract_name", "generator", "status", "generated_from_frd", "generated_from_workbook",
    "frequency_mentions", "kind",
})


def flatten(data: object, path: str = "") -> Iterable[tuple[str, str]]:
    """(field path with list indices as [], value text) for every scalar leaf."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key in SKIP_KEYS or key.startswith("_"):
                continue
            yield from flatten(value, f"{path}.{key}" if path else key)
    elif isinstance(data, list):
        for item in data:
            yield from flatten(item, f"{path}[]")
    elif isinstance(data, bool) or data is None:
        return
    elif isinstance(data, (str, int, float)):
        text = str(data).strip()
        if text:
            yield path, text


def _contained(value: str, texts: Iterable[str]) -> bool:
    pattern = re.compile(rf"(?<![\w]){re.escape(value)}(?![\w])")
    return any(pattern.search(t) for t in texts)


def coverage(statements: list[Statement], values: Iterable[tuple[str, str]]
             ) -> dict[str, Counter]:
    """{field path: Counter(exact=, labelled=, joined=, contained=, missing=)} -
    "labelled": the value is a statement's last label and its value joined `label: value`
    (the form the FRD reader gives validation rules); "joined": the value is parts joined
    with "; " (the STTM reader's value_spec: load rule; transformation; business rule)
    and EVERY part is a statement value."""
    exact = {norm(s.value) for s in statements}
    labelled = {norm(f"{s.path[-1]}: {s.value}") for s in statements if s.path}
    texts = sorted(exact, key=len)
    out: dict[str, Counter] = defaultdict(Counter)
    for field, value in values:
        v = norm(value)
        if v in exact:
            out[field]["exact"] += 1
        elif v in labelled:
            out[field]["labelled"] += 1
        elif "; " in v and all(p in exact for p in v.split("; ") if p):
            out[field]["joined"] += 1
        elif _contained(v, texts):
            out[field]["contained"] += 1
        else:
            out[field]["missing"] += 1
    return dict(out)


def statements_of(path: Path) -> list[Statement]:
    reader = frd_statements if path.suffix.lower() == ".docx" else sttm_statements
    return reader(path)[1]


def _dump(args) -> int:
    path = Path(args.document)
    mask = None
    if not args.synthetic:
        from mask import mask_line as mask
    for s in statements_of(path):
        line = f"{s.scope}\t{s.grammar}\t{' > '.join(s.path)}\t{s.value!r}\t{s.coord}"
        print(mask(line) if mask else line)
    return 0


COLUMNS = ("exact", "labelled", "joined", "contained", "missing")


def _row(name: str, c: Counter, n: int) -> str:
    found = n - c["missing"]
    return "\t".join([name, *(str(c[k]) for k in COLUMNS), f"{100 * found // n}%"])


def report(cov: dict[str, Counter]) -> list[str]:
    lines = []
    total = Counter()
    for field in sorted(cov):
        c = cov[field]
        total.update(c)
        n = sum(c.values())
        lines.append(_row(field, c, n))
    lines.append(_row("TOTAL", total, sum(total.values()) or 1))
    return lines


def _coverage(args) -> int:
    statements = statements_of(Path(args.frd)) + statements_of(Path(args.sttm))
    values: list[tuple[str, str]] = []
    for name, contract in (("frd", args.frd_contract), ("sttm", args.sttm_contract)):
        if contract:
            data = json.loads(Path(contract).read_text(encoding="utf-8"))
            values += [(f"{name}:{f}", v) for f, v in flatten(data)]
    cov = coverage(statements, values)
    if args.json:
        print(json.dumps({f: dict(c) for f, c in sorted(cov.items())}, indent=1))
    else:
        print("\t".join(["field", *COLUMNS, "covered"]))
        print("\n".join(report(cov)))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("dump")
    d.add_argument("document")
    d.add_argument("--synthetic", action="store_true", help="print values unmasked")
    c = sub.add_parser("coverage")
    c.add_argument("--frd", required=True)
    c.add_argument("--sttm", required=True)
    c.add_argument("--frd-contract", required=True)
    c.add_argument("--sttm-contract")
    c.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    return _dump(args) if args.command == "dump" else _coverage(args)


if __name__ == "__main__":
    sys.exit(main())

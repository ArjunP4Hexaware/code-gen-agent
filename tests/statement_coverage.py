"""The shape corpus against the statement extractor (READER_GENERALIZATION Phase 1):
for each replica, its expected values (tests/shape_corpus.py) looked up among the
statements of its built documents. Shared by tests/test_statement_coverage.py and
anyone measuring (python tests/statement_coverage.py)."""
from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path

import shape_corpus as sc
from codegen.statements import Statement, docx_statements, frd_statements, sttm_statements

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "check"))
import statements as tool  # noqa: E402


def _documents(built) -> list:
    items = built if isinstance(built, tuple) else (built,)
    return [i for i in items if not (isinstance(i, Path) and i.suffix == ".json")]


def replica_statements(replica: sc.Replica, tmp: Path) -> list[Statement]:
    out: list[Statement] = []
    for doc in _documents(replica.build(tmp)):
        if not isinstance(doc, Path):                       # an in-memory DocxContent
            out += docx_statements(doc)[1]
        elif doc.suffix.lower() == ".docx":
            out += frd_statements(doc)[1]
        else:
            out += sttm_statements(doc)[1]
    return out


def _values(value) -> Iterable[str]:
    if isinstance(value, (list, tuple)):
        for item in value:
            yield from _values(item)
    elif isinstance(value, str) and value.strip():
        yield value


def expected_values(replica: sc.Replica) -> list[tuple[str, str]]:
    """(key, value text) for every string the replica expects - column numbers, reason
    codes and None are not document text and are left out."""
    return [(key, v) for key, raw in replica.expect.items()
            for v in _values(sc.expected(raw))]


def replica_coverage(replica: sc.Replica, tmp: Path) -> dict:
    return tool.coverage(replica_statements(replica, tmp), expected_values(replica))


if __name__ == "__main__":
    import tempfile

    for r in sc.REPLICAS:
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            cov = replica_coverage(r, Path(d))
        for key, c in sorted(cov.items()):
            print(f"{r.version}\t{r.id}\t{key}\t" + "\t".join(
                str(c[k]) for k in tool.COLUMNS))

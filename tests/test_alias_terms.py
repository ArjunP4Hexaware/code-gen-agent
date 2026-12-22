"""tools/check/alias_terms.py (2026-12-22): same-shape stand-ins, case kept per character,
one identifier in UPPER and lower stays one, a contained term keeps its stand-in."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "check" / "alias_terms.py"
_spec = importlib.util.spec_from_file_location("alias_terms", _PATH)
alias_terms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(alias_terms)


def test_shape_case_and_consistency():
    aliases = alias_terms.stand_ins(["Synzor_Bel_42", "zor_bel"])
    text, n = alias_terms.apply("SYNZOR_BEL_42 and synzor_bel_42; ZOR_BEL", aliases)
    assert n == 3 and "zor_bel" not in text.casefold()   # 1 in 26**6 by chance: not flaky
    upper, lower, short = re.findall(r"[A-Za-z0-9_]+", text)[0], text.split()[2], text.split()[-1]
    assert upper.isupper() and lower.rstrip(";").islower() and upper.casefold() == lower.rstrip(";")
    assert len(upper) == 13 and upper[6] == "_" and upper[-3] == "_"
    assert upper[-2:].isdigit()
    assert short.casefold() in upper.casefold()               # the contained term, same stand-in


def test_the_file_pass_writes_only_what_changed(tmp_path):
    deny = tmp_path / "d.txt"
    deny.write_text("# c\nsynzorbel\n", encoding="utf-8")
    hit, miss = tmp_path / "a.txt", tmp_path / "b.txt"
    hit.write_bytes(b"x Synzorbel y\r\n")
    miss.write_bytes(b"nothing\r\n")
    assert alias_terms.main(["--denylist", str(deny), "--lines", "2", str(hit), str(miss)]) == 0
    assert b"Synzorbel" not in hit.read_bytes() and hit.read_bytes().endswith(b" y\r\n")
    assert miss.read_bytes() == b"nothing\r\n"


def test_a_file_name_keeps_its_extension():
    aliases = alias_terms.stand_ins(["synzor_feed.psv"])
    text, n = alias_terms.apply("load SYNZOR_FEED.PSV", aliases)
    assert n == 1 and text.endswith(".PSV") and "SYNZOR" not in text

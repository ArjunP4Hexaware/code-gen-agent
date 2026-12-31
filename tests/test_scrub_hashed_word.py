"""scrub_check's GENERIC_PATTERNS entries are all drop-ins for re.Pattern
(2026-12-22: HashedWord without finditer broke 21 iig_diff tests)."""
import hashlib
import importlib.util
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "scripts" / "scrub_check.py"


def _sc():
    spec = importlib.util.spec_from_file_location("scrub_check_hw", _PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_generic_pattern_offers_the_calls_iig_diff_makes():
    sc = _sc()
    for _, pat in sc.GENERIC_PATTERNS:
        assert list(pat.finditer("nothing here")) == []
        assert pat.search("nothing here") is None
        assert pat.sub("X", "nothing here") == "nothing here"
        assert pat.sub(lambda m: "X", "nothing here") == "nothing here"


def test_a_hashed_word_matches_only_its_digest():
    sc = _sc()
    word = "zorbelquix"
    hw = sc.HashedWord(r"(?i)@([a-z0-9]+)", hashlib.sha256(word.encode()).hexdigest())
    text = "a@ZorbelQuix.org b@other.org"
    assert [m.group(1) for m in hw.finditer(text)] == ["ZorbelQuix"]
    assert hw.findall(text) == ["ZorbelQuix"]
    assert hw.sub("<D>", text) == "a<D>.org b@other.org"
    assert hw.sub(lambda m: "<F>", text) == "a<F>.org b@other.org"
    assert hw.search("b@other.org") is None

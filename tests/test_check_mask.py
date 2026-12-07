"""tools/check/mask.py - the one mask for diagnostics over client files."""
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("check_mask", REPO / "tools/check/mask.py")
mask = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mask)

KNOWN = frozenset({"pair", "required", "fields", "MandatoryColumnCheckRule", "docx"})


def test_unknown_words_are_masked_known_words_kept():
    out = mask.mask_line("pair 11: required fields 53 Zorblax", known=KNOWN)
    assert out == "pair 11: required fields 53 w"


def test_a_file_name_with_spaces_is_masked_word_by_word():
    # the 2026-11-23 slip: a `[^ ]+\.docx` mask left the words before the last space
    out = mask.mask_line("read Acme Health Plan FRD v2.docx ok", known=KNOWN)
    assert out == "w w w w w w.docx w"


def test_numbers_are_kept_unless_asked():
    assert mask.mask_line("code 9001", known=KNOWN) == "w 9001"
    assert mask.mask_line("code 9001", known=KNOWN, numbers=True) == "w n"


def test_a_word_with_digits_is_a_word_not_a_number():
    assert mask.mask_line("MBR123 MandatoryColumnCheckRule", known=KNOWN) == \
        "w MandatoryColumnCheckRule"


def test_an_answer_key_keeps_only_its_shape():
    # AGENTS.md: an answer key carries the STTM's sheet name
    assert mask.mask_line("Member Detail/stage/[3]", known=KNOWN) == "w w/w/[3]"


def test_the_vocabulary_is_the_repo_source():
    words = mask.known_words()
    assert "MandatoryColumnCheckRule" in words and "NullCheckRule" in words


def test_the_check_scripts_own_labels_are_known():
    # 2026-12-04: a reach scan's labels were masked to "w" until tools/check/ counted
    words = mask.known_words()
    assert "trailing_in_band" in words and "shift_answers" in words
    assert "Zorblax" not in words

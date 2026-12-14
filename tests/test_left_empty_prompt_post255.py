"""post255 (Soham, 2026-12-14: "refined questions are more nice than a wall of
questions"): a run whose open layout questions were ALL left empty by the last "Proceed
with unresolved" on the same documents carries their ids in ``layout_left_empty`` - the
page asks once (keep them empty / answer them) instead of listing them again. Same
documents = same CONTENT; a question not left empty last time = the full list; answering
them forgets the pair. Synthetic shape (tests/acfc_shapes/bands.py), mock-locked, tmp
roles."""
from __future__ import annotations

import json

import pytest

pytest.importorskip("fastapi")

from test_app_needs_answers import (  # noqa: E402
    BAND_ANSWERS,
    BAND_KEYS,
    _runner,
    _wait,
)
from test_app_needs_answers import roles as _roles_fixture  # noqa: E402

roles = _roles_fixture          # the tmp-roles fixture, under its own name

from ui.backend.demo import LEFT_EMPTY_FILE, DemoRunner  # noqa: E402

BAND_IDS = sorted(f"sttm:{k}" for k in BAND_KEYS)


def _pause(runner) -> dict:
    runner.start_live()
    assert _wait(runner, "needs_layout", "failed", "done") == "needs_layout", runner.error
    return runner.status()


def _proceed(runner) -> None:
    runner.answer_layout({}, proceed=True)
    _wait(runner, "needs_answers", "failed", "done")


def _recorded(roles_dir) -> dict:
    path = roles_dir / "state" / LEFT_EMPTY_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def test_the_first_pause_lists_every_question(roles):
    runner, _ = _runner(roles)
    status = _pause(runner)
    assert [q["key"] for q in status["layout_questions"]] == BAND_KEYS
    assert status["layout_left_empty"] == []
    runner.cancel_run()


def test_after_a_proceed_the_same_documents_ask_once(roles):
    runner, _ = _runner(roles)
    _pause(runner)
    _proceed(runner)
    assert list(_recorded(roles).values()) == [BAND_IDS]       # in the state role
    again = _pause(runner)
    assert sorted(again["layout_left_empty"]) == BAND_IDS
    assert [q["key"] for q in again["layout_questions"]] == BAND_KEYS   # still there
    _proceed(runner)                                   # "Keep them empty" = Proceed
    assert list(_recorded(roles).values()) == [BAND_IDS]


def test_a_restarted_app_still_asks_once(roles):
    runner, store = _runner(roles)
    _pause(runner)
    _proceed(runner)
    restarted = DemoRunner(store, index_warmup=False)       # memory gone: the file reads
    restarted.selected_workbook = runner.selected_workbook
    restarted.select_frd(runner.selected_frd, "frd.contract.json")
    assert sorted(_pause(restarted)["layout_left_empty"]) == BAND_IDS
    restarted.cancel_run()


def test_answering_them_forgets_the_pair(roles):
    runner, _ = _runner(roles)
    _pause(runner)
    _proceed(runner)
    _pause(runner)
    runner.answer_layout({"sttm": BAND_ANSWERS})
    _wait(runner, "needs_answers", "failed", "done")
    assert _recorded(roles) == {}
    assert runner.status()["layout_left_empty"] == []


def _questions(*keys: str) -> list[dict]:
    return [{"document": "sttm", "key": k} for k in keys]


def test_a_question_not_left_empty_last_time_shows_the_full_list(roles):
    runner, store = _runner(roles)
    runner._remember_left_empty("p", ["sttm:a"], ["sttm:a"])
    config = store.config
    assert runner._left_empty_again("p", _questions("a"), config) == ["sttm:a"]
    assert runner._left_empty_again("p", _questions("a", "b"), config) == []
    assert runner._left_empty_again("other", _questions("a"), config) == []


def test_the_switch_turns_it_off(roles):
    runner, store = _runner(roles)
    runner._remember_left_empty("p", ["sttm:a"], ["sttm:a"])
    off = store.config.model_copy(update={"demo": store.config.demo.model_copy(
        update={"layout_left_empty_prompt": False})})
    assert runner._left_empty_again("p", _questions("a"), off) == []


def test_the_pair_is_its_documents_content(roles, tmp_path):
    a, b, c = tmp_path / "a.xlsx", tmp_path / "b.xlsx", tmp_path / "c.xlsx"
    a.write_bytes(b"one")
    b.write_bytes(b"one")                               # a renamed copy: the same pair
    c.write_bytes(b"two")
    frd = tmp_path / "f.json"
    frd.write_bytes(b"{}")
    assert DemoRunner._pair_key(a, frd) == DemoRunner._pair_key(b, frd)
    assert DemoRunner._pair_key(a, frd) != DemoRunner._pair_key(c, frd)
    assert DemoRunner._pair_key(a, frd, None) != DemoRunner._pair_key(a, frd, c)


def test_each_pause_updates_only_the_questions_it_asked(roles):
    """A layout pass with no questions must not wipe what the before-generate pause
    left empty (and the other way round)."""
    runner, _ = _runner(roles)
    runner._remember_left_empty("p", ["run:env", "frd:x"], ["run:env", "frd:x"])
    runner._remember_left_empty("p", [], [])                  # a pause that asked nothing
    runner._remember_left_empty("p", ["sttm:band"], [])        # another pause's questions
    assert runner._left_empty_map()["p"] == ["frd:x", "run:env"]
    runner._remember_left_empty("p", ["frd:x"], [])            # answered now: forgotten
    assert runner._left_empty_map()["p"] == ["run:env"]
    runner._remember_left_empty("p", ["run:env"], [])
    assert "p" not in runner._left_empty_map()


def test_unreadable_documents_never_fail_the_run(tmp_path):
    """The view is a convenience: documents it cannot hash give no pair (no view)."""
    assert DemoRunner._pair_key(tmp_path / "missing.xlsx", tmp_path / "f.json") is None


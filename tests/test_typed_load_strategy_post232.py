"""post232 (a tester's staging run, 2026-11-30, reproduced 2026-12-02): a load strategy
TYPED in the layout dialog was written into the FRD feed as typed, so any spelling but
the exact literal ("Full Load" - a config synonym -, "merge", "truncate and load")
crashed the run later with a raw FrdContract ValidationError. A typed load strategy now
goes through the ONE reader (``gapfill.strategy_reading`` with
``extractor.frd.load_strategy_synonyms``); a value it cannot read is asked again with a
reason naming the three strategies - the contract's Literal is left as it is."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from codegen.contracts.frd import FrdContract
from codegen.layout.resolve import fill_frd_gaps

REPO = Path(__file__).resolve().parents[1]
CV_FRD = REPO / "fixtures" / "contracts" / "FRD_demo_cv_golden.contract.json"
STAGE = "feeds[0].stage_target.load_strategy"
STANDARD = "feeds[0].standard_target.load_strategy"
BOTH = "feeds[0].load_strategy"


def _contract() -> FrdContract:
    contract = FrdContract.model_validate(json.loads(CV_FRD.read_text(encoding="utf-8")))
    feed = contract.feeds[0]
    feed = feed.model_copy(update={
        "stage_target": feed.stage_target.model_copy(update={"load_strategy": None}),
        "standard_target": feed.standard_target.model_copy(update={"load_strategy": None})})
    return contract.model_copy(update={"feeds": [feed]})


def _fill(config, gaps: dict):
    answers = {key: {"value": value, "layer": None, "source": "user"}
               for key, value in gaps.items()}
    return fill_frd_gaps(_contract(), None, {}, {}, answers, config, REPO)


def _strategies(result) -> tuple:
    feed = result.contract.feeds[0]
    return feed.stage_target.load_strategy, feed.standard_target.load_strategy


def _valid(result) -> None:
    """What crashed: the contract must still validate after the answers."""
    FrdContract.model_validate(result.contract.model_dump(mode="json", by_alias=True))


@pytest.mark.parametrize(("typed", "canonical"), [
    ("Full Load", "Truncate and Load"),          # a config synonym
    ("truncate and load", "Truncate and Load"),  # case
    ("merge", "Upsert"),
    ("Upsert", "Upsert"),                        # the literal itself, unchanged
])
def test_a_typed_strategy_is_read_by_the_one_reader(config, typed, canonical):
    result = _fill(config, {STAGE: typed, STANDARD: typed})
    assert _strategies(result) == (canonical, canonical)
    _valid(result)
    assert not [q for q in result.questions if q.key in (STAGE, STANDARD)]


def test_the_both_layers_answer_is_read_too(config):
    result = _fill(config, {BOTH: "full load"})
    assert _strategies(result) == ("Truncate and Load", "Truncate and Load")
    _valid(result)


@pytest.mark.parametrize("typed", ["Incremental", "SCD2 please"])
def test_a_value_no_strategy_reads_is_asked_again_never_written(config, typed):
    result = _fill(config, {STAGE: typed, STANDARD: "Upsert"})
    stage, standard = _strategies(result)
    assert stage is None and standard == "Upsert"
    _valid(result)
    [question] = [q for q in result.questions if q.key == STAGE]
    for literal in ("Append", "Truncate and Load", "Upsert"):
        assert literal in question.reason
    assert typed not in question.reason          # the reason names no typed text
    assert not any(typed in str(f) for f in result.fills)


def test_an_unreadable_both_layers_answer_is_asked_per_layer(config):
    result = _fill(config, {BOTH: "Incremental"})
    assert _strategies(result) == (None, None)
    _valid(result)
    asked = {q.key for q in result.questions}
    assert {STAGE, STANDARD} <= asked
    assert BOTH not in asked

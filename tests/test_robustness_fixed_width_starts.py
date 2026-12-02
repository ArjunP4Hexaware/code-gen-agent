"""The robustness check (2026-11-30): a fixed-width STTM whose Start column is formulas
saved without their results (a re-save by a script) gave 55 of 70 fields no start; the
layout asked nothing (its width question needs an integer start) and the run CRASHED at
`emit/context.py::_segment_context` (TemplateGapError). Soham (2026-12-01): stop clearly,
before generating - never a computed start. The template's guard stays as it is."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from codegen import cli, run_stages
from codegen.emit.context import TemplateGapError, build_context
from codegen.resolve.resolver import (
    FixedWidthStartError,
    check_fixed_width_starts,
)
from codegen.run_errors import Coord
from test_emit_stages_skipped import FEED, contracts  # noqa: F401 - the pair-1 chain


def _without_starts(spec, count):
    """``spec`` with the first ``count`` fields' starts blanked (the lost formula results)."""
    segments, left = [], count
    for segment in spec.segments:
        fields = []
        for f in segment.fields:
            if left:
                f, left = f.model_copy(update={"source_start": None}), left - 1
            fields.append(f)
        segments.append(segment.model_copy(update={"fields": fields}))
    return spec.model_copy(update={"segments": segments})


def test_the_tracked_fixed_width_pair_passes_the_check(pair1_spec, pair1_config):
    check_fixed_width_starts(pair1_spec, pair1_config, 0)       # every field has a start


def test_fields_with_no_start_stop_clearly_with_the_count(pair1_spec, pair1_config):
    total = sum(len(s.fields) for s in pair1_spec.segments)
    with pytest.raises(FixedWidthStartError) as exc:
        check_fixed_width_starts(_without_starts(pair1_spec, 3), pair1_config, 0)
    message = str(exc.value)
    assert f"no start position for 3 of {total} field(s)" in message
    assert "open the STTM in Excel, save it" in message
    # the pushed error line reads only these: coordinates + a reason code, no text
    assert exc.value.coord == Coord("feed", n=1) and exc.value.reason == "sttm.missing"


def test_a_delimited_feed_is_never_checked(pair1_spec, pair1_config):
    delimited = _without_starts(pair1_spec, 3).model_copy(
        update={"delimiter": "|", "file_format": "Delimited"})
    check_fixed_width_starts(delimited, pair1_config, 0)


def test_the_template_guard_is_unchanged(pair1_spec, pair1_config):
    """The check catches the input earlier; the emit guard still stops on its own."""
    with pytest.raises(TemplateGapError):
        build_context(_without_starts(pair1_spec, 1), pair1_config,
                      allow_duplicate_file_name=True, duplicate_rule_text=None,
                      notification_rule_texts=[])


def test_resolve_alone_never_stops_on_it(pair1_spec, pair1_config):
    """Resolve-only callers (the App's preview, a synthetic feed with no delimiter) are
    not stopped: the check runs when a feed's generation starts."""
    import inspect

    from codegen.resolve import resolver

    assert "check_fixed_width_starts(" not in inspect.getsource(resolver._resolve_one)


def test_generate_fails_the_feed_before_writing_never_crashed(contracts, tmp_path,  # noqa: F811
                                                             capsys):
    """The real CLI path on pair 1 with five starts lost: FAIL (exit 1), nothing written
    for the feed, the message names the count and the fix - never CRASHED."""
    sttm = Path(contracts[contracts.index("--sttm-contract") + 1])
    payload = json.loads(sttm.read_text(encoding="utf-8"))
    for feed in payload["feeds"]:
        for field in feed["fields"][:5]:
            field.pop("source_start", None)
    sttm.write_text(json.dumps(payload), encoding="utf-8")
    assert cli.main(contracts) == 1
    captured = capsys.readouterr()
    assert "no start position for 5 of" in captured.out
    manifest = run_stages.read_stage_manifest(tmp_path / "out")
    assert manifest["stages"]["generate"]["status"] == "FAIL"
    (feed,) = manifest["feeds"]
    assert feed["status"] == "FAIL" and feed["written"] is False
    assert not list((tmp_path / "out" / FEED).rglob("*.xlsx"))

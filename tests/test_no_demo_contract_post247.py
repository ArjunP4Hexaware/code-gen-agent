"""post247: a RUN never needs the demo FRD contract on disk.

The unified agent's copy of CodeGen has no ``fixtures/contracts/`` and every run CRASHED
("demo FRD contract not found", tester report 2026-12-09): the run's own FRD contract is not
in ``contracts.dir``, so ``emit_framework`` passes no ``frd_path`` and
``metadata_sheet_payload`` read the demo contract - which covers none of a real run's
feeds, so its rows were built and then filtered away. Without the file, a run is now
that same case (the specs' own feeds); the preview (no specs) still refuses loudly.
"""
from __future__ import annotations

import pytest

from acfc_shapes import FIXTURE_ROOT, pair4_nb
from codegen.config import load_config
from conftest import REPO

PAIR4_OVERLAY = FIXTURE_ROOT / "pair_4" / "config_overlay.yaml"


@pytest.fixture(scope="module")
def config():
    return load_config(REPO / "config" / "config.yaml", overlays=[PAIR4_OVERLAY])


@pytest.fixture(scope="module")
def spec(config, tmp_path_factory):
    from codegen.extract import contract_to_json, extract_contract
    from codegen.resolve.resolver import resolve_pair

    sttm = extract_contract(FIXTURE_ROOT / pair4_nb.STTM_PATH, FIXTURE_ROOT / pair4_nb.FRD_PATH,
                            config, generated_date="2026-10-07")
    path = tmp_path_factory.mktemp("post247") / "sttm.contract.json"
    path.write_text(contract_to_json(sttm), encoding="utf-8")
    (one,) = resolve_pair(FIXTURE_ROOT / pair4_nb.FRD_PATH, path, config)
    return one


def _run_payload(config, spec, base_dir):
    from codegen.emit.framework import _filter_payload_for_feed
    from codegen.metadata_sheet import metadata_sheet_payload

    payload = metadata_sheet_payload(config, base_dir, specs=[spec], run_label=spec.feed_slug,
                                     template="iig_v2", conventions_profile="acfc_prx")
    return _filter_payload_for_feed(payload, spec.feed_slug)


def test_the_demo_contract_covers_none_of_the_pair4_feeds(config, spec):
    import json

    demo = json.loads((REPO / config.contracts.dir / config.demo.frd).read_text("utf-8"))
    from codegen.resolve.resolver import normalize_feed_name

    assert spec.feed_id not in {normalize_feed_name(f["feed_name"]) for f in demo["feeds"]}


def test_a_run_without_the_demo_contract_gives_the_same_iig_rows(config, spec, tmp_path):
    assert not (tmp_path / config.contracts.dir / config.demo.frd).exists()
    with_demo = _run_payload(config, spec, REPO)
    without = _run_payload(config, spec, tmp_path)   # crashed before post247
    assert without == with_demo


def test_the_preview_without_the_demo_contract_still_refuses(config, tmp_path):
    from codegen.metadata_sheet import metadata_sheet_payload

    with pytest.raises(FileNotFoundError, match="demo FRD contract not found"):
        metadata_sheet_payload(config, tmp_path)


def test_a_named_frd_contract_that_is_missing_still_refuses(config, spec, tmp_path):
    from codegen.metadata_sheet import metadata_sheet_payload

    with pytest.raises(FileNotFoundError):
        metadata_sheet_payload(config, tmp_path, specs=[spec],
                               frd_path=tmp_path / "missing.contract.json")

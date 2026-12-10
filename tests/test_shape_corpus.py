"""READER_GENERALIZATION Phase 0's exit test: every replica in the shape corpus
(tests/shape_corpus.py) passes on today's reader, and every catalogued version has a
replica or a stated reason. Synthetic documents only."""
from __future__ import annotations

from pathlib import Path

import pytest

import shape_corpus as sc
from codegen.config import load_config

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def config():
    return load_config(REPO / "config" / "config.yaml")


@pytest.mark.parametrize("replica", sc.REPLICAS, ids=lambda r: f"{r.version}-{r.id}")
def test_today_s_reader_extracts_every_expected_value(replica, tmp_path, config):
    value_of = sc.read(replica, tmp_path, config)
    got = {key: value_of(key) for key in replica.expect}
    want = {key: sc.expected(v) for key, v in replica.expect.items()}
    assert got == want


def test_replica_ids_are_unique_and_each_names_its_source_test():
    ids = [r.id for r in sc.REPLICAS]
    assert len(ids) == len(set(ids))
    for r in sc.REPLICAS:
        file, _, test = r.source_test.partition("::")
        text = (REPO / file).read_text(encoding="utf-8")
        assert f"def {test}(" in text, r.source_test
        assert r.reader in ("frd", "frd_direct", "sttm", "pair", "chain", "workbook",
                            "sttm_ir", "sttm_contract", "stated", "frd_content",
                            "resolved", "hedis") and r.expect


def test_a_version_is_either_replicated_or_missing_with_a_reason():
    replicated = {r.version for r in sc.REPLICAS}
    assert not replicated & set(sc.MISSING), replicated & set(sc.MISSING)
    assert all(reason.strip() for reason in sc.MISSING.values())


# READER_GENERALIZATION §1's shape versions (2026-11-17 catalogue + the robustness fixes,
# post225-post233): each is in the corpus or in MISSING with its reason
CATALOGUE = {"post57", "post84", "post118", "post156", "post160", "post161", "post168",
             "post172", "post174", "post175", "post176", "post179", "post180", "post183",
             "post189", "post192", "post196", "post197", "post207", "post209", "post225",
             "post227", "post228", "post229", "post233"}


def test_every_catalogued_shape_is_replicated_or_named_missing():
    covered = {r.version for r in sc.REPLICAS} | set(sc.MISSING)
    assert covered >= CATALOGUE, sorted(CATALOGUE - covered)


def test_a_replica_s_patches_are_restored_after_it_is_read(tmp_path, config):
    from codegen.layout.model import MockLayoutProvider

    (replica,) = [r for r in sc.REPLICAS if r.patches]
    before = MockLayoutProvider.__dict__.get("locate_answers")
    sc.read(replica, tmp_path, config)
    assert MockLayoutProvider.__dict__.get("locate_answers") == before == {}

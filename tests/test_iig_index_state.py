"""tools/iig_diff.py (2026-12-22): a ``state:`` group-index entry resolves under the state
root - the pair-group index holds client table names, so it lives there, not in git."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("iig_diff_state", REPO / "tools" / "iig_diff.py")
iig_diff = importlib.util.module_from_spec(_spec)
sys.modules["iig_diff_state"] = iig_diff
_spec.loader.exec_module(iig_diff)


def test_a_state_entry_resolves_under_the_state_root(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEGEN_STATE_DIR", str(tmp_path))
    assert iig_diff.index_path("state:iig_goldens/i.csv") == tmp_path / "iig_goldens" / "i.csv"
    assert iig_diff.index_path("docs/x.csv") == REPO / "docs" / "x.csv"


def test_the_shipped_keys_look_on_the_state_root_first():
    keys = iig_diff.load_keys(REPO / "tools" / "iig_keys.yaml")
    assert keys.group_index[0].startswith("state:iig_goldens/")

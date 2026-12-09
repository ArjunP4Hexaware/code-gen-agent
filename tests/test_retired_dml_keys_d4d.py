"""D4(d) 2026-12-04: the retired DML deliverable's settings (``dml:``, a profile's
``emit_dml``) were removed from the config model. An overlay that still sets them must
load - dropped with one stderr notice - never fail on extra="forbid"."""

from __future__ import annotations

from pathlib import Path

import pytest

from codegen import config as cfg
from codegen.config import load_config

REPO = Path(__file__).resolve().parents[1]
RETIRED = """
conventions:
  profiles:
    acfc_prx:
      emit_dml: true
dml:
  enabled: true
  schema: syn_meta
"""


def test_an_overlay_with_the_retired_keys_loads_with_a_notice(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cfg, "_retired_noticed", set())
    path = tmp_path / "retired.yaml"
    path.write_text(RETIRED, encoding="utf-8")
    config = load_config(REPO / "config" / "config.yaml", overlays=[path])
    assert not hasattr(config, "dml")
    assert "emit_dml" not in type(config.conventions.profiles["acfc_prx"]).model_fields
    err = capsys.readouterr().err
    assert "retired key(s) ignored" in err
    assert "dml" in err and "conventions.profiles.acfc_prx.emit_dml" in err


def test_another_unknown_key_still_fails(tmp_path):
    path = tmp_path / "typo.yaml"
    path.write_text("dmll:\n  enabled: true\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown top-level"):
        load_config(REPO / "config" / "config.yaml", overlays=[path])


def test_the_shipped_config_names_no_retired_key():
    text = (REPO / "config" / "config.yaml").read_text(encoding="utf-8")
    assert "emit_dml" not in text and "\ndml:" not in text

"""post248: the CLI's ``--config`` default (``config/config.yaml``) was cwd-relative, so
every command run outside the checkout root failed with FileNotFoundError before it
printed anything (found 2026-12-10 by the shape corpus's chain reader). The default now
falls back to the config of the checkout ``codegen`` was imported from; an explicit
path and a cwd that has its own config are unchanged."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from codegen import cli

REPO = Path(__file__).resolve().parents[1]


def test_a_command_runs_outside_the_checkout_root(tmp_path, monkeypatch, capsys):
    """``generate-all`` loads the config, then refuses (contracts.pairs is []):
    before post248 it raised FileNotFoundError on the config instead."""
    monkeypatch.chdir(tmp_path)                       # no config/ here
    assert cli.main(["generate-all"]) == 1
    assert "config.contracts.pairs is empty" in capsys.readouterr().out


def test_the_default_resolves_to_the_checkout_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert Path(cli.config_argument(cli.DEFAULT_CONFIG)) == REPO / "config" / "config.yaml"


def test_a_cwd_config_still_wins(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    shutil.copy(REPO / "config" / "config.yaml", tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    assert cli.config_argument(cli.DEFAULT_CONFIG) == cli.DEFAULT_CONFIG


def test_an_explicit_missing_config_still_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    missing = str(tmp_path / "nowhere.yaml")
    assert cli.config_argument(missing) == missing
    with pytest.raises(FileNotFoundError):
        cli.main(["generate-all", "--config", missing])

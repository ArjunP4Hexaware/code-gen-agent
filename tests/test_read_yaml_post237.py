"""post237 (the test-speed profile, 2026-12-07): ``config.read_yaml`` parses a YAML file
once per (path, content) with libyaml's safe loader where installed, and hands every
caller its own copy. It must read exactly what ``yaml.safe_load`` reads."""

from __future__ import annotations

from pathlib import Path

import yaml

from codegen.config import read_yaml

REPO = Path(__file__).resolve().parents[1]


def test_every_config_file_reads_as_safe_load_reads_it():
    for path in sorted((REPO / "config").rglob("*.yaml")):
        assert read_yaml(path) == yaml.safe_load(path.read_text(encoding="utf-8")), path


def test_a_caller_cannot_change_what_the_next_caller_reads(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("a:\n  b: [1, 2]\n", encoding="utf-8")
    first = read_yaml(path)
    first["a"]["b"].append(3)
    assert read_yaml(path) == {"a": {"b": [1, 2]}}


def test_a_changed_file_is_read_again(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("x: 1\n", encoding="utf-8")
    assert read_yaml(path) == {"x": 1}
    path.write_text("x: 2\n", encoding="utf-8")          # same size, new content
    assert read_yaml(path) == {"x": 2}


def test_a_safe_loader_only(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("x: !!python/object/apply:os.getcwd []\n", encoding="utf-8")
    try:
        read_yaml(path)
    except yaml.YAMLError:
        return
    raise AssertionError("a python tag was constructed")

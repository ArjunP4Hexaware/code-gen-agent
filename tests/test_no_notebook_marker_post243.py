"""post243 (a tester's report on the unified agent, 2026-12-08): a Databricks Git folder
stored ``src/codegen/emit/notebook_files.py`` as a NOTEBOOK because the module's
docstring carried the notebook header line - ``from codegen.emit import notebook_files``
then failed and every run CRASHED. No tracked .py may hold that line literally, except
the one file that IS a notebook (``acfc_run.py``); code that needs it builds it from
two parts (``notebook_files.DATABRICKS_HEADER``)."""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MARKER = "# Databricks " + "notebook source"
NOTEBOOKS = {"acfc_run.py"}          # imported as a notebook on purpose


def test_no_python_module_holds_the_notebook_header():
    tracked = subprocess.run(["git", "ls-files", "*.py"], cwd=REPO, capture_output=True,
                             text=True, check=True).stdout.split()
    assert tracked, "git ls-files found no .py (not a checkout?)"
    holding = [p for p in tracked if p not in NOTEBOOKS
               and MARKER in (REPO / p).read_text(encoding="utf-8", errors="replace")]
    assert holding == []


def test_the_header_the_emitters_write_is_unchanged():
    from codegen.emit import notebook, notebook_files

    assert notebook_files.DATABRICKS_HEADER == MARKER
    assert notebook._DATABRICKS_HEADER == MARKER   # noqa: SLF001
    assert (REPO / "acfc_run.py").read_text(encoding="utf-8").startswith(MARKER)

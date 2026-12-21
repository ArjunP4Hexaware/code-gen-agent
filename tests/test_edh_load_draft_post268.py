"""post268: the LOAD DRAFT ``codegen edh-ddl`` writes beside the DDL (Soham, 2026-12-21:
fill from the STTM, leave whatever it does not state blank and flagged). The workbook is
synthetic, in the EDH 2.0 family's shape (title row, band row, header row)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

from codegen.config import load_config
from codegen.emit.edh_load import render_load
from codegen.layouts.edh_sttm import read_workbook

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "config" / "config.yaml"

HEADER = ["Table / Segment", "Column", "Business Definition", "Data selection criteria",
          "Target Table Name", "Catalog Name", "Schema Name", "Column Name", "Datatype",
          "Nullable", "SCD2"]


def _sheet(ws, rows):
    ws.append(["Synthetic model STTM"])
    band = ["Data Source"] + [None] * (len(HEADER) - 1)
    band[HEADER.index("Target Table Name")] = "Target - EDH Layer"
    ws.append(band)
    ws.append(HEADER)
    for src_t, src_c, crit, tgt_t, tgt_c, scd2 in rows:
        ws.append([src_t, src_c, "d", crit, tgt_t, "syn_edh", "syn_gold", tgt_c, "STRING",
                   "NULLABLE", scd2])


def _workbook(path: Path) -> Path:
    wb = Workbook()
    wb.active.title = "dim_member"
    crit = "Join std_s.src_a to std_s.src_b on mbr_id; active rows only"
    _sheet(wb.active, [
        ("std_s.src_a", "mbr_id", crit, "dim_member", "member_id", None),
        ("std_s.src_a", "mbr_name", crit, "dim_member", "member_name", "Y"),
        ("No mapping", "No mapping", None, "dim_member", "member_sk", None),
        ("std_s.src_b", "plan", None, "dim_member", "plan_code", None),
        ("std_s.src_a", "x", None, "dim_member", "both_col", None),
        ("std_s.src_b", "x", None, "dim_member", "both_col", None),
        ("std_s.src_a", "CASE WHEN a THEN b END", None, "dim_member", "derived", None),
        (None, None, None, "dim_member", "blank_col", None),
        ("NA", "N/A", None, "dim_member", "na_col", None),
        ("std_s.src_a", None, None, "dim_member", "table_only", None),
    ])
    _sheet(wb.create_sheet("dim_plain"), [
        ("std_s.src_c", "c1", None, "dim_plain", "plain_one", None),
        ("std_s.src_c", "c2", None, "dim_plain", "plain_two", None),
    ])
    wb.save(path)
    return path


@pytest.fixture(scope="module")
def cfg():
    return load_config(CONFIG).edh_sttm


@pytest.fixture()
def book(tmp_path) -> Path:
    return _workbook(tmp_path / "synthetic_edh_load.xlsx")


def test_each_column_is_its_one_stated_source_and_the_rest_is_open(book, cfg):
    read = read_workbook(book, cfg)
    load = render_load(read, cfg.load, workbook=book.name, sha256="0" * 64,
                       blank_words=load_config(CONFIG).extractor.blank_words)
    text = load.text
    assert "  src_a.mbr_id AS member_id,\n  src_a.mbr_name AS member_name,\n" in text
    assert "  /* OPEN: the STTM says No mapping */ AS member_sk,\n" in text
    assert "  src_b.plan AS plan_code,\n" in text
    assert "  /* OPEN: 2 sources - which / how combined is not stated */ AS both_col,\n" in text
    assert "/* OPEN: the source cell is no column name - see the note */ AS derived" in text
    assert "  /* OPEN: no source stated */ AS blank_col,\n" in text
    # a "states nothing" word is no source - never a table or column named NA
    assert "  /* OPEN: no source stated */ AS na_col,\n" in text
    assert "FROM NA" not in text and "NA." not in text and "-- OPEN JOIN: NA" not in text
    assert "  /* OPEN: no source column stated */ AS table_only\n" in text
    # FROM the first source, the second an OPEN JOIN, the criteria quoted and a WHERE open
    assert "FROM std_s.src_a\n-- OPEN JOIN: std_s.src_b - how it combines" in text
    assert "--   Join std_s.src_a to std_s.src_b on mbr_id; active rows only\n" in text
    assert "-- OPEN WHERE:" in text
    assert "-- SCD2 columns (the STTM's SCD2 column marks them): member_name\n" in text
    assert "-- OPEN: how this query loads the target" in text
    # the straight table is a plain SELECT
    assert ("SELECT\n  src_c.c1 AS plain_one,\n  src_c.c2 AS plain_two\nFROM std_s.src_c;\n"
            in text)
    # never a synthesized value
    assert "NULL AS" not in text
    assert not [ln for ln in text.splitlines() if ln.startswith("  ") and "'" in ln]
    # the terminator is never inside a comment
    assert "-- OPEN WHERE: the filter the criteria above state\n;\n" in text
    assert not [ln for ln in text.splitlines() if ln.startswith("--") and ln.endswith(";")]
    assert load.columns == {"one source": 5, "no mapping": 1, "several sources": 1,
                            "not a name": 1, "no source": 3}
    assert (load.tables, load.straight) == (2, 1)


def test_document_text_never_ends_a_comment(tmp_path, cfg):
    wb = Workbook()
    _sheet(wb.active, [("std_s.src_a", "a", "line one\nline two */ DROP", "t_one", "c_one",
                        None)])
    path = tmp_path / "multi.xlsx"
    wb.save(path)
    text = render_load(read_workbook(path, cfg), cfg.load, workbook=path.name,
                       sha256="0" * 64).text
    assert "*/ DROP" in text                       # quoted - on a -- line, one line
    for line in text.splitlines():
        if "DROP" in line:
            assert line.startswith("--   ")
    assert "\nline two" not in text


def _cli(*args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "codegen.cli", *args], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8")


def test_edh_ddl_writes_the_draft_byte_stable_and_logs_it(book, tmp_path):
    runs = []
    for name in ("a", "b"):
        out = tmp_path / name
        done = _cli("edh-ddl", "--config", str(CONFIG), "--sttm", str(book), "--out",
                    str(out), cwd=tmp_path)
        assert done.returncode in (0, 3), done.stdout + done.stderr
        runs.append(out)
    draft = runs[0] / "synthetic_edh_load_EDH_LOAD_DRAFT.sql"
    assert draft.read_bytes() == (runs[1] / draft.name).read_bytes()
    assert draft.read_text(encoding="utf-8").startswith(
        "-- GENERATED by codegen-data-engineer-agent")
    log = (runs[0] / "synthetic_edh_load_EDH_LOG.md").read_text(encoding="utf-8")
    assert "## Load draft" in log and "- Tables: 2, 1 a straight SELECT" in log
    # the DDL stays as before: no load text in it
    ddl = (runs[0] / "synthetic_edh_load_EDH_DDL.txt").read_text(encoding="utf-8")
    assert "OPEN" not in ddl and "SELECT" not in ddl


def test_the_knob_off_writes_no_draft(book, tmp_path):
    text = CONFIG.read_text(encoding="utf-8")
    on = '    enabled: true\n    file_suffix: "_EDH_LOAD_DRAFT.sql"'
    assert text.count(on) == 1
    off = tmp_path / "config.yaml"
    off.write_text(text.replace(on, on.replace("true", "false")), encoding="utf-8")
    out = tmp_path / "out"
    done = _cli("edh-ddl", "--config", str(off), "--sttm", str(book), "--out", str(out),
                cwd=tmp_path)
    assert done.returncode in (0, 3), done.stdout + done.stderr
    assert (out / "synthetic_edh_load_EDH_DDL.txt").exists()
    assert not (out / "synthetic_edh_load_EDH_LOAD_DRAFT.sql").exists()

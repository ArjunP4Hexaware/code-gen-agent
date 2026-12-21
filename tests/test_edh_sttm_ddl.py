"""post264: an EDH 2.0 gold STTM ALONE (no FRD) -> its target DDL (codegen edh-ddl, and
codegen run without --frd). The workbook is synthetic, built here in the family's shape
(docs/acfc/GOLD_STTM_SHAPE.md §1: a title row, a band row, the header row)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from openpyxl import Workbook

from codegen.config import load_config
from codegen.layouts.edh_sttm import EdhSttmReadError, read_workbook

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "config" / "config.yaml"

SRC = ["Table / Segment", "Column", "Datatype", "Length", "Business Definition",
       "Data selection criteria"]


def _mapping(ws, rows, *, location_band: str | None = None, target_header="Target Table Name"):
    """One mapping sheet: title r1, band r2, header r3, then ``rows`` (each: source table,
    source column, target table, target column, type, nullable, description[, catalog,
    schema])."""
    loc = ["Catalog Name", "Schema Name"] if location_band else []
    header = SRC + (loc if location_band == "source" else []) + [target_header] + (
        loc if location_band == "target" else []) + ["Column Name", "Datatype", "Nullable",
                                                       "Length"]
    ws.append(["Synthetic model STTM"])
    band = ["Data Source"] + [None] * (len(header) - 1)
    band[header.index(target_header)] = "Target - EDH Layer"
    ws.append(band)
    ws.append(header)
    for row in rows:
        src_t, src_c, tgt_t, tgt_c, typ, null, desc, *catsch = row
        cells = dict.fromkeys(header)
        cells.update({"Table / Segment": src_t, "Column": src_c, "Business Definition": desc,
                      target_header: tgt_t, "Column Name": tgt_c, "Nullable": null})
        cells["Datatype"] = None
        values = [cells[h] for h in header]
        values[len(header) - 3] = typ      # the TARGET Datatype (the source one stays empty)
        if catsch:
            values[header.index("Catalog Name")] = catsch[0]
            values[header.index("Schema Name")] = catsch[1]
        ws.append(values)


def _workbook(path: Path) -> Path:
    wb = Workbook()
    wb.active.title = "Version"
    wb.active.append(["Version No.", "Change Description"])
    tl = wb.create_sheet("Tables")
    tl.append(["TABLE NAME", "BUSINESS DEFINITION"])          # a table list: no mapping
    tl.append(["dim_alpha", "first"])
    a = wb.create_sheet("dim_alpha")
    _mapping(a, [
        ("std_s.src_one", "id", "dim_alpha", "alpha_sk", "BIGINT", "NOT NULL",
         "surrogate key"),
        ("std_s.src_one", "nm", "dim_alpha", "alpha_name", "STRING", "NULLABLE",
         "the member's name"),
        (None, None, None, "Column Name", "Datatype", "Nullable", None),   # a header repeat
        ("std_s.src_one", "amt", "dim_alpha", "alpha_amount", "DECIMAL(18,2)", "NULL",
         None),
    ])
    b = wb.create_sheet("fact_beta")
    _mapping(b, [
        ("std_s.src_two", "k", "fact_beta", "beta_key", "BIGINT", "NOT NULL", "key",
         "syn_edh", "syn_gold"),
        ("std_s.src_two", "d", "fact_beta", "beta_date", "DATE", "NOT NULL", "date",
         "syn_edh", "syn_gold"),
    ], location_band="target")
    c = wb.create_sheet("fact_gamma")
    _mapping(c, [
        ("std_s.src_three", "k", "fact_gamma", "gamma_key", "BIGINT", "NOT NULL", "key"),
        ("std_s.src_four", "k", "fact_gamma", "gamma_key", "BIGINT", "NOT NULL", "key"),
        ("std_s.src_three", "v", "fact_gamma", "gamma_value", "INT", "NOT NULL", "v"),
        ("std_s.src_four", "v", "fact_gamma", "gamma_value", "STRING", "NOT NULL", "v"),
        ("std_s.src_three", "x", "fact_gamma", "3_month_total", "INT", "NULABLE", "x"),
        ("std_s.src_three", "y", "fact_gamma", "gamma late", "INT", "NULLABLE", "y"),
    ])
    wb.save(path)
    return path


@pytest.fixture(scope="module")
def cfg():
    return load_config(CONFIG).edh_sttm


@pytest.fixture()
def book(tmp_path) -> Path:
    return _workbook(tmp_path / "synthetic_edh_sttm.xlsx")


def test_reader_one_feed_per_target_table(book, cfg):
    read = read_workbook(book, cfg)
    feeds = {f.target.table: f for f in read.contract.feeds}
    assert list(feeds) == ["dim_alpha", "fact_beta", "fact_gamma"]   # the table list is no feed
    alpha = feeds["dim_alpha"]
    assert [c.target_attribute for c in alpha.columns] == ["alpha_sk", "alpha_name",
                                                           "alpha_amount"]
    assert [c.target_type for c in alpha.columns] == ["BIGINT", "STRING", "DECIMAL(18,2)"]
    assert [c.nullable for c in alpha.columns] == [False, True, True]
    assert alpha.columns[1].description == "the member's name"
    assert alpha.questions == []
    # catalog / schema: stated under the target band for fact_beta only
    assert (feeds["fact_beta"].target.catalog, feeds["fact_beta"].target.schema_name) == (
        "syn_edh", "syn_gold")
    assert alpha.target.catalog is None
    assert [q.key for q in read.run_questions] == ["target_catalog", "target_schema"]
    assert read.run_questions[0].candidates == ["syn_edh"]


def test_reader_merges_repeated_rows_and_asks_on_differences(book, cfg):
    gamma = {f.target.table: f for f in read_workbook(book, cfg).contract.feeds}["fact_gamma"]
    assert [c.target_attribute for c in gamma.columns] == ["gamma_key", "gamma_value",
                                                           "3_month_total", "gamma late"]
    keys = sorted(q.key for q in gamma.questions)
    # post265: the digit-first 3_month_total is no question (written in backticks + a
    # NOTE); a name with a space still is
    assert keys == ["fact_gamma.3_month_total.nullable", "fact_gamma.gamma late.column_name",
                    "fact_gamma.gamma_value.target_type"]
    assert any(f.startswith("edh_column_backticked: 1 ") for f in gamma.flags)
    by_key = {q.key: q for q in gamma.questions}
    assert by_key["fact_gamma.gamma_value.target_type"].candidates == ["INT", "STRING"]
    assert by_key["fact_gamma.3_month_total.nullable"].quoted == "NULABLE"


def test_reader_refuses_a_workbook_with_no_mapping_sheet(tmp_path, cfg):
    wb = Workbook()
    wb.active.append(["TABLE NAME", "COLUMN NAME"])
    wb.save(tmp_path / "x.xlsx")
    with pytest.raises(EdhSttmReadError):
        read_workbook(tmp_path / "x.xlsx", cfg)


def _cli(*args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "codegen.cli", *args], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8")


def test_edh_ddl_holds_open_tables_and_writes_the_answered(book, tmp_path):
    out = tmp_path / "out"
    tpl = tmp_path / "tpl.yaml"
    first = _cli("edh-ddl", "--config", str(CONFIG), "--sttm", str(book), "--out", str(out),
                 "--answers-template", str(tpl), cwd=tmp_path)
    assert first.returncode == 3, first.stdout + first.stderr
    ddl = out / "synthetic_edh_sttm_EDH_DDL.txt"
    text = ddl.read_text(encoding="utf-8")
    assert "syn_edh.syn_gold.fact_beta" in text          # its location is stated
    assert "dim_alpha" not in text and "fact_gamma" not in text
    gaps = yaml.safe_load(tpl.read_text(encoding="utf-8"))["gaps"]
    assert {"target_catalog", "target_schema", "fact_gamma.gamma_value.target_type"} <= set(gaps)
    assert all(entry["value"] == "" for entry in gaps.values())

    gaps["target_catalog"]["value"] = "syn_edh"
    gaps["target_schema"]["value"] = "syn_gold"
    gaps["fact_gamma.gamma_value.target_type"]["value"] = "INT"
    gaps["fact_gamma.gamma late.column_name"]["value"] = "gamma_late"
    gaps["fact_gamma.3_month_total.nullable"]["value"] = "NULLABLE"
    answers = tmp_path / "answers.yaml"
    answers.write_text(yaml.safe_dump({"gaps": gaps}), encoding="utf-8")
    second = _cli("edh-ddl", "--config", str(CONFIG), "--sttm", str(book), "--out", str(out),
                  "--answers", str(answers), cwd=tmp_path)
    assert second.returncode == 0, second.stdout + second.stderr
    text = ddl.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS syn_edh.syn_gold.dim_alpha (\n" \
           "  alpha_sk BIGINT NOT NULL COMMENT 'surrogate key',\n" \
           "  alpha_name STRING COMMENT 'the member\\'s name',\n" \
           "  alpha_amount DECIMAL(18,2)\n" \
           ")\nCLUSTER BY AUTO;\n" in text
    assert ("  gamma_value INT NOT NULL COMMENT 'v',\n  `3_month_total` INT COMMENT 'x',\n"
            "  gamma_late INT COMMENT 'y'\n") in text
    assert "CREATE OR REPLACE" not in text
    third_out = tmp_path / "again"
    _cli("edh-ddl", "--config", str(CONFIG), "--sttm", str(book), "--out", str(third_out),
         "--answers", str(answers), cwd=tmp_path)
    assert (third_out / ddl.name).read_bytes() == ddl.read_bytes()      # byte-stable


def test_run_without_frd_is_sttm_only(book, tmp_path):
    root = tmp_path / "run"
    first = _cli("run", "--sttm", str(book), "--out", str(root), cwd=tmp_path)
    assert first.returncode == 3, first.stdout + first.stderr
    result = json.loads((root / "RUN_RESULT.json").read_text(encoding="utf-8"))
    assert result["mode"] == "sttm_only" and result["outcome"] == "NEEDS_ANSWERS"
    assert list(result["stages"]) == ["edh_ddl"]
    assert {q["key"] for q in result["questions"]} >= {"target_catalog", "target_schema"}
    assert all(a["kind"] == "edh_ddl" for a in result["artefacts"])
    tpl = yaml.safe_load((root / "answers_template.yaml").read_text(encoding="utf-8"))
    for key, value in {"target_catalog": "syn_edh", "target_schema": "syn_gold",
                       "fact_gamma.gamma_value.target_type": "INT",
                       "fact_gamma.gamma late.column_name": "gamma_late",
                       "fact_gamma.3_month_total.nullable": "NULLABLE"}.items():
        tpl["gaps"][key]["value"] = value
    filled = tmp_path / "filled.yaml"
    filled.write_text(yaml.safe_dump(tpl), encoding="utf-8")
    second = _cli("run", "--sttm", str(book), "--answers", str(filled), "--out", str(root),
                  cwd=tmp_path)
    assert second.returncode == 0, second.stdout + second.stderr
    result = json.loads((root / "RUN_RESULT.json").read_text(encoding="utf-8"))
    assert result["outcome"] == "PASS" and result["questions"] == []
    assert sorted(Path(a["path"]).name for a in result["artefacts"]) == [
        "synthetic_edh_sttm_EDH_DDL.txt", "synthetic_edh_sttm_EDH_LOAD_DRAFT.sql",
        "synthetic_edh_sttm_EDH_LOG.md"]


def test_run_vdd_needs_frd(book, tmp_path):
    done = _cli("run", "--sttm", str(book), "--vdd", str(book), "--out",
                str(tmp_path / "r"), cwd=tmp_path)
    assert done.returncode == 2


def test_digit_first_names_stay_questions_with_the_knob_off(book, cfg):
    """post265: backtick_digit_first false = post264's behaviour, a question per column."""
    off = cfg.model_copy(update={"backtick_digit_first": False})
    gamma = {f.target.table: f for f in read_workbook(book, off).contract.feeds}["fact_gamma"]
    assert "fact_gamma.3_month_total.column_name" in {q.key for q in gamma.questions}
    assert not any(f.startswith("edh_column_backticked") for f in gamma.flags)


def test_an_answered_digit_first_name_is_backticked(book, cfg):
    answers = {"fact_gamma.gamma late.column_name": "2nd_late"}
    gamma = {f.target.table: f for f in
             read_workbook(book, cfg, answers=answers).contract.feeds}["fact_gamma"]
    assert "fact_gamma.gamma late.column_name" not in {q.key for q in gamma.questions}
    assert gamma.columns[-1].target_attribute == "2nd_late"


def _bsl_workbook(path: Path) -> Path:
    """post266: the BSL (consumption) STTM's shape - a band row (STD / EDH / the target
    layer), a combined "Target Catalog & Schema" cell LEFT of the table column under the
    layer's own band, "Target Column Name(Table)" + "(View)", the target-side
    "Description", "Nullable" answered Yes / No. Synthetic names only."""
    wb = Workbook()
    wb.active.title = "Version"
    ws = wb.create_sheet("bsl_map")
    ws.append([None, "STD Layer", None, "EDH Layer", None, None, "Syn Layer"])
    ws.append(["S No", "Existing Source table", "Existing Source Column",
               "EDH SOURCE Catalog &Schema", "EDH SOURCE TABLE", "EDH SOURCE COLUMN",
               "Target Catalog & Schema", "Target Table Name", "Target Column Name(Table)",
               "Target Column Name(View)", "Datatype", "Description", "Nullable"])
    ws.append([1, "std_a", "c1", "syn_e.syn_g", "dim_one", "c1", "syn_cat.syn_bsl",
               "bsl_one", "one_key", "One Key", "BIGINT", "the key", "No"])
    ws.append([2, "std_a", "c2", "syn_e.syn_g", "dim_one", "c2", "syn_cat.syn_bsl",
               "bsl_one", "one_name", "One Name", "STRING", "the name", "Yes"])
    ws.append([3, "std_b", "c1", "syn_e.syn_g", "dim_two", "c1", "a.b.c",
               "bsl_two", "two_key", "Two Key", "INT", "k", "No"])
    wb.save(path)
    return path


def test_bsl_sttm_reads_with_its_combined_location_and_table_names(tmp_path, cfg):
    read = read_workbook(_bsl_workbook(tmp_path / "syn_bsl.xlsx"), cfg)
    feeds = {f.target.table: f for f in read.contract.feeds}
    one = feeds["bsl_one"]
    assert (one.target.catalog, one.target.schema_name) == ("syn_cat", "syn_bsl")
    assert [c.target_attribute for c in one.columns] == ["one_key", "one_name"]  # not (View)
    assert [c.nullable for c in one.columns] == [False, True]
    assert [c.description for c in one.columns] == ["the key", "the name"]
    assert one.questions == [] and read.run_questions == []
    # a combined cell that is not catalog.schema is asked, quoting it - never split by guess
    two = feeds["bsl_two"]
    assert {q.key for q in two.questions} == {"bsl_two.target_catalog", "bsl_two.target_schema"}
    assert {q.quoted for q in two.questions} == {"a.b.c"}

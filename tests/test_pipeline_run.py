"""``codegen run`` (2026-12-17, docs/acfc/PIPELINE_ENTRY_DESIGN.md): one pair, one call,
one result file for a calling program - the stages, stop rule and answers of the CLI."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest
import yaml

from codegen import cli
from codegen.pipeline_run import (
    RESULT_NAME,
    PairInputs,
    StageOptions,
    merge_answers,
    open_lines,
    stage_plan,
)

REPO = Path(__file__).resolve().parents[1]
SHAPES = REPO / "fixtures" / "acfc_shapes"
P1_FRD, P1_STTM = SHAPES / "frd" / "f1_pair_1.docx", SHAPES / "sttm" / "pair_1_family_a.xlsx"
P1_VDD = SHAPES / "vdd" / "pair_1_v1_segments.xlsx"
# a deliberately mismatched synthetic pair: extract-sttm asks for audit columns
Q_FRD, Q_STTM = SHAPES / "frd" / "f2_pair_8.docx", SHAPES / "sttm" / "pair_10_family_e.xlsx"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    for path in (P1_FRD, P1_STTM, P1_VDD, Q_FRD, Q_STTM):
        if not path.is_file():
            pytest.skip(f"synthetic fixture absent: {path.name}")
    (tmp_path / "state").mkdir()
    monkeypatch.setenv("CODEGEN_FORCE_MOCK_LAYOUT", "1")
    monkeypatch.setenv("CODEGEN_STORAGE_STATE", f"local:{(tmp_path / 'state').as_posix()}")
    monkeypatch.delenv("CODEGEN_CONFIG_OVERLAYS", raising=False)
    return tmp_path


def _run(*args: str) -> int:
    return cli.main(["run", *args, "--dry-run"])


def _result(root: Path) -> dict:
    return json.loads((root / RESULT_NAME).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ end to end

def test_a_passing_pair_writes_one_result_with_every_artefact(env, monkeypatch):
    monkeypatch.setenv("CODEGEN_CONFIG_OVERLAYS", str(SHAPES / "pair_1" / "config_overlay.yaml"))
    root = env / "run"
    assert _run("--frd", str(P1_FRD), "--sttm", str(P1_STTM), "--vdd", str(P1_VDD),
                "--out", str(root)) == 0
    result = _result(root)
    assert result["schema_version"] == 1 and result["outcome"] == "PASS"
    assert result["exit_code"] == 0 and result["answers_template"] is None
    assert {k: v["status"] for k, v in result["stages"].items()} == dict.fromkeys(
        ("sttm_parse", "frd_extract", "vdd_crosscheck", "generate"), "PASS")
    assert [i["role"] for i in result["inputs"]] == ["frd", "sttm", "vdd"]
    assert result["feeds"] and all(f["written"] for f in result["feeds"])
    kinds = {a["kind"] for a in result["artefacts"]}
    assert {"iig_emit", "ddl_emit", "combined"} <= kinds
    for item in result["artefacts"]:            # paths relative to the run folder, hashed
        path = root / item["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
    # byte-stable: the same pair into another folder gives the same result file
    other = env / "again"
    assert _run("--frd", str(P1_FRD), "--sttm", str(P1_STTM), "--vdd", str(P1_VDD),
                "--out", str(other)) == 0
    assert (other / RESULT_NAME).read_bytes() == (root / RESULT_NAME).read_bytes()


def test_questions_go_to_a_person_and_come_back_as_answers(env):
    root = env / "run"
    assert _run("--frd", str(Q_FRD), "--sttm", str(Q_STTM), "--out", str(root)) == 3
    first = _result(root)
    assert first["outcome"] == "NEEDS_ANSWERS" and first["exit_code"] == 3
    assert first["stages"]["frd_extract"]["status"] == "NEEDS_ANSWERS"
    assert first["stages"]["generate"]["status"] == "SKIPPED"
    asked = [q["key"] for q in first["questions"] if q["blocking"]]
    assert asked and all(q["stage"] == "frd_extract" and q["label"] == "QUESTION"
                         for q in first["questions"])
    assert first["answers_template"] == "answers_template.yaml"
    template = root / "answers_template.yaml"
    filled = yaml.safe_load(template.read_text(encoding="utf-8"))
    assert set(filled["gaps"]) == set(asked)
    # the person fills ONE answer IN PLACE; the re-run into the same folder reads it
    # before clearing that folder, and that question is no longer asked
    answered = asked[0]
    filled["gaps"][answered]["value"] = "LOAD_TS:Timestamp"
    template.write_text(yaml.safe_dump(filled), encoding="utf-8")
    assert _run("--frd", str(Q_FRD), "--sttm", str(Q_STTM), "--out", str(root),
                "--answers", str(template)) == 3
    second = _result(root)
    assert second["answers_given"] is True
    assert answered not in [q["key"] for q in second["questions"]]
    assert set(asked) - {answered} <= {q["key"] for q in second["questions"]}


def test_a_missing_input_runs_nothing(env):
    root = env / "run"
    assert _run("--frd", str(env / "nope.docx"), "--sttm", str(P1_STTM),
                "--out", str(root)) == 2
    assert not (root / RESULT_NAME).exists()


# ------------------------------------------------------------------ the pieces

def test_answers_merge_in_order_and_an_empty_value_never_overrides():
    merged = merge_answers([
        {"gaps": {"a": {"value": "1"}, "b": {"value": "x"}},
         "answers": [{"sheet": "s", "layer": "stage", "role": "table", "column": "C"}],
         "inputs": {"run": {"storage_account": {"value": "acct"}}},
         "pairing": {"S.xlsx": {"frd": "F.docx"}}},
        {"gaps": {"a": {"value": ""}, "b": {"value": "y"}, "c": {"value": ""}},
         "answers": [{"sheet": "s", "layer": "stage", "role": "table", "column": ""},
                     {"sheet": "s", "layer": "stage", "role": "schema", "column": "D"}],
         "inputs": {"run.storage_account": {"value": ""},
                    "feeds": {"f": {"landing_path": {"value": "/p"}}}}},
    ])
    assert merged["gaps"] == {"a": {"value": "1"}, "b": {"value": "y"}, "c": {"value": ""}}
    assert [e["column"] for e in merged["answers"]] == ["C", "D"]
    assert merged["inputs"] == {"run.storage_account": {"value": "acct"},
                                "feeds.f.landing_path": {"value": "/p"}}
    assert merged["pairing"] == {"S.xlsx": {"frd": "F.docx"}}
    assert merge_answers([]) == {}


def test_a_files_answer_counts_as_given():
    merged = merge_answers([{"gaps": {"k": {"files": {"a.txt": "LOB1"}}}},
                            {"gaps": {"k": {"files": {"a.txt": ""}}}}])
    assert merged["gaps"]["k"] == {"files": {"a.txt": "LOB1"}}


def test_open_lines_read_the_cli_answer_line_form():
    out = ("codegen 0.5.8 from x\n"
           f"{'QUESTION':<15}feeds[0].file_format — the FRD states two\n"
           f"{'UNRESOLVED':<15}sheets[1]/stage/table — no column\n"
           f"{'INPUT_NEEDED':<15}run.environment.storage_account — unset\n"
           f"{'NOTE':<15}something — informational\n")
    assert [(q["label"], q["key"], q["blocking"]) for q in open_lines(out)] == [
        ("QUESTION", "feeds[0].file_format", True),
        ("UNRESOLVED", "sheets[1]/stage/table", True),
        ("INPUT_NEEDED", "run.environment.storage_account", False)]


def test_the_plan_is_the_harness_order_with_one_template_for_every_stage(tmp_path):
    template = tmp_path / "answers_template.yaml"
    plan = stage_plan(PairInputs(sttm=Path("S.xlsx"), frd=Path("F.docx"), vdd=Path("V.xlsx"),
                                 answers=Path("A.yaml")),
                      tmp_path, StageOptions(orchestrator="workflow", environment="D1",
                                             answers_template=template))
    assert [(name, args[0]) for name, args in plan] == [
        ("sttm_parse", "layout"), ("frd_extract", "extract-sttm"),
        ("vdd_crosscheck", "extract-vdd"), ("generate", "generate")]
    for name, args in plan:
        if name != "vdd_crosscheck":
            assert args[args.index("--answers") + 1] == "A.yaml"
            assert args[args.index("--answers-template") + 1] == str(template)
    generate = plan[-1][1]
    assert generate[generate.index("--orchestrator") + 1] == "workflow"
    assert generate[generate.index("--environment") + 1] == "D1"
    # without the options the plan is the harness's own (no template, no orchestrator)
    bare = stage_plan(PairInputs(sttm=Path("S.xlsx")), tmp_path, StageOptions())
    assert not any("--answers-template" in a or "--orchestrator" in a for _, a in bare)


def test_the_child_stages_inherit_the_callers_overlays(tmp_path, monkeypatch):
    from codegen.pipeline_run import _child_env

    monkeypatch.setenv("CODEGEN_CONFIG_OVERLAYS", "/x/caller.yaml")
    env = _child_env(tmp_path / "o.yaml", tmp_path / "out")
    assert env["CODEGEN_CONFIG_OVERLAYS"] == f"/x/caller.yaml;{tmp_path / 'o.yaml'}"
    assert env["CODEGEN_STORAGE_OUTPUTS"] == f"local:{(tmp_path / 'out').as_posix()}"
    assert os.environ["CODEGEN_CONFIG_OVERLAYS"] == "/x/caller.yaml"   # the caller's untouched

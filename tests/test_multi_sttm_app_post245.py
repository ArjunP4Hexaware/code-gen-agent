"""post245 (docs/acfc/MULTI_STTM_DESIGN.md): the App's run over one FRD + several STTMs.

The DemoRunner reads each STTM in turn (its layout, its extraction - an FRD feed it has
no sheet for is another STTM's: ``frd_feeds_elsewhere``), resolves each against the FRD
skipping the feeds another STTM maps, and writes ONE combined set named after the FRD -
the same IIG cells as the one-STTM run. The selection records the further STTMs only
when there are any. Synthetic only: the CV-golden workbook split in two, run in a
subprocess with its own output / state folders (no App state of the checkout).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import openpyxl
import pytest

REPO = Path(__file__).resolve().parents[1]
WORKBOOK = REPO / "fixtures" / "workbooks" / "demo_sttm_cv_golden.xlsx"
FRD = REPO / "fixtures" / "contracts" / "FRD_demo_cv_golden.contract.json"

_DRIVER = '''
import json, sys, time
from pathlib import Path
from ui.backend.demo import DemoRunner
from ui.backend.service import GenerationStore

repo, frd, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sttms = [Path(p) for p in sys.argv[4:]]
runner = DemoRunner(GenerationStore(str(repo / "config" / "config.yaml")),
                    index_warmup=False)
runner.selected_workbook, runner.more_workbooks = sttms[0], sttms[1:]
runner.selected_frd, runner.selected_frd_label = frd, frd.name
runner.start_live()
deadline = time.monotonic() + 240
while time.monotonic() < deadline and runner.state not in ("done", "failed",
                                                              "needs_answers"):
    if runner.state == "needs_layout":
        runner.answer_layout({}, proceed=True)
    time.sleep(0.1)
(out / "result.json").write_text(json.dumps({
    "state": runner.state, "outcome": runner.outcome, "error": runner.error,
    "stages": [s["stage"] for s in runner.stages]}))
'''


def _part(tmp: Path, name: str, keep: list[str]) -> Path:
    wb = openpyxl.load_workbook(WORKBOOK)
    for sheet in list(wb.sheetnames):
        if sheet.startswith("MAPPING-") and sheet not in keep:
            del wb[sheet]
    path = tmp / name
    wb.save(path)
    return path


def _app_run(tmp: Path, sttms: list[Path]) -> tuple[dict, Path]:
    overlay = tmp / "overlay.yaml"
    overlay.write_text(f"output:\n  dir: {(tmp / 'out').as_posix()}\n"
                       f"  reports_dir: {(tmp / 'reports').as_posix()}\n", encoding="utf-8")
    driver = tmp / "driver.py"
    driver.write_text(_DRIVER, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(REPO / "src"), str(REPO)]),
           "PYTHONUTF8": "1", "CODEGEN_SKIP_ENV_OVERLAY": "1",
           "CODEGEN_CONFIG_OVERLAYS": str(overlay), "CODEGEN_STATE_DIR": str(tmp / "state"),
           "CODEGEN_FORCE_MOCK_PROVIDER": "1",
           "CODEGEN_NOTIFICATION_EMAILS": "syn.dl.prodsupport@synthetic.example"}
    proc = subprocess.run([sys.executable, str(driver), str(REPO), str(FRD), str(tmp),
                           *map(str, sttms)], capture_output=True, text=True,
                          encoding="utf-8", check=False, env=env, cwd=REPO, timeout=300)
    assert proc.returncode == 0, proc.stderr[-2000:]
    result = json.loads((tmp / "result.json").read_text(encoding="utf-8"))
    runs = sorted((tmp / "out").glob("demo_*"))
    assert len(runs) == 1, (result, proc.stderr[-1500:])
    return result, runs[0]


def _cells(path: Path) -> dict[str, list[tuple]]:
    wb = openpyxl.load_workbook(path, read_only=True)
    out = {ws.title: [tuple(v for v in row if not (isinstance(v, str) and (
        "sha256" in v or "contract" in v.lower() or ".xlsx" in v)))
        for row in ws.iter_rows(values_only=True)] for ws in wb.worksheets}
    wb.close()
    return out


@pytest.fixture(scope="module")
def maps() -> list[str]:
    wb = openpyxl.load_workbook(WORKBOOK, read_only=True)
    names = [s for s in wb.sheetnames if s.startswith("MAPPING-")]
    wb.close()
    assert len(names) == 3
    return names


@pytest.fixture(scope="module")
def one(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("one")
    return _app_run(tmp, [WORKBOOK])


@pytest.fixture(scope="module")
def two(tmp_path_factory, maps):
    tmp = tmp_path_factory.mktemp("two")
    return _app_run(tmp, [_part(tmp, "STTM_part_a.xlsx", maps[:1]),
                          _part(tmp, "STTM_part_b.xlsx", maps[1:])])


def test_two_sttms_in_the_app_give_one_combined_set_named_after_the_frd(two):
    result, run = two
    assert result["state"] == "done" and result["error"] is None, result
    assert sorted(p.name for p in (run / "combined").iterdir()) == [
        "demo_IIG.xlsx", "demo_IIG_REVIEW.xlsx", "demo_LOG.md"]
    feeds = {p.name for p in run.iterdir() if p.is_dir()} - {"combined", "reports"}
    assert feeds == {"cv_community_demographic_risk", "cv_community_risk",
                     "cv_individual_risk"}
    meta = json.loads((run / "run_meta.json").read_text(encoding="utf-8"))
    assert meta["sttm_workbooks"] == ["STTM_part_a.xlsx", "STTM_part_b.xlsx"]
    assert result["stages"].count("resolving layout") == 2      # each STTM's layout
    assert (run / "extracted_sttm_2.contract.json").is_file()
    assert (run / "frd_2.contract.json").is_file()


def test_the_apps_merged_iig_holds_what_the_one_sttm_run_holds(one, two):
    (r1, run1), (r2, run2) = one, two
    assert r1["state"] == r2["state"] == "done"
    one_iig = next((run1 / "combined").glob("*_IIG.xlsx"))
    assert _cells(one_iig) == _cells(run2 / "combined" / "demo_IIG.xlsx")


def test_one_sttm_in_the_app_is_todays_run(one):
    result, run = one
    assert result["state"] == "done"
    assert (run / "combined" / "demo_sttm_cv_golden_IIG.xlsx").is_file()
    meta = json.loads((run / "run_meta.json").read_text(encoding="utf-8"))
    assert "sttm_workbooks" not in meta and meta["sttm_workbook"] == WORKBOOK.name
    assert not list(run.glob("extracted_sttm_*.contract.json"))
    assert result["stages"].count("resolving layout") == 1


def test_the_selection_records_further_sttms_only_when_there_are_any(tmp_path):
    from ui.backend.demo import DemoRunner
    from ui.backend.service import GenerationStore

    runner = DemoRunner(GenerationStore(str(REPO / "config" / "config.yaml")),
                        index_warmup=False)
    runner.selected_workbook = tmp_path / "STTM_a.xlsx"
    assert "sttm_more" not in runner.selection()
    assert len(runner._current_inputs()) == 2                  # noqa: SLF001 - today's pair
    runner.more_workbooks = [tmp_path / "STTM_b.xlsx", tmp_path / "STTM_c.xlsx"]
    assert runner.selection()["sttm_more"] == ["STTM_b.xlsx", "STTM_c.xlsx"]
    assert len(runner._current_inputs()) == 4                  # noqa: SLF001
    runner.remove_more_workbook("STTM_b.xlsx")
    assert runner.selection()["sttm_more"] == ["STTM_c.xlsx"]
    with pytest.raises(FileNotFoundError):
        runner.remove_more_workbook("STTM_b.xlsx")
    runner.clear_workbook()
    assert runner.more_workbooks == [] and "sttm_more" not in runner.selection()


def test_the_extractor_leaves_another_sttms_feeds_to_the_run(tmp_path, maps):
    from codegen.config import load_config
    from codegen.extract import ExtractionError, extract_to_file

    config = load_config(REPO / "config" / "config.yaml")
    part = _part(tmp_path, "STTM_part_a.xlsx", maps[:1])
    with pytest.raises(ExtractionError, match="have no mapping sheet"):
        extract_to_file(part, FRD, tmp_path / "a.json", config)
    contract = extract_to_file(part, FRD, tmp_path / "a.json", config,
                               frd_feeds_elsewhere=True)
    assert len(contract.feeds) == 1

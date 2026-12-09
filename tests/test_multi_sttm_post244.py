"""post244 (Aruna via Soham, 2026-12-09; docs/acfc/MULTI_STTM_DESIGN.md): one FRD mapped
by several STTMs gives ONE combined IIG + DDL, named after the FRD (D13).

`generate --sttm` repeats (one FRD contract, or one per STTM). Each pair skips the FRD
feeds ANOTHER STTM maps; a feed NO STTM maps is reported once (the others still run); a
feed two STTMs map (design shape b) is refused loudly, never a pick. One STTM = today's
run, the combined set named after the STTM. Synthetic only: the CV golden contracts,
their STTM split in two.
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
FRD = REPO / "fixtures" / "contracts" / "FRD_demo_cv_golden.contract.json"
STTM = REPO / "fixtures" / "contracts" / "sttm_mapping_contracts_cv_golden.json"
FEEDS = ["cv_community_demographic_risk", "cv_community_risk", "cv_individual_risk"]


def _part(tmp: Path, name: str, idx: list[int]) -> Path:
    data = json.loads(STTM.read_text(encoding="utf-8"))
    part = dict(data, feeds=[data["feeds"][i] for i in idx], contract_name=name,
                generated_from_workbook=f"STTM_{name}.xlsx")
    path = tmp / f"{name}.json"
    path.write_text(json.dumps(part), encoding="utf-8")
    return path


def _generate(tmp: Path, sttms: list[Path], frds: list[Path] | None = None
              ) -> subprocess.CompletedProcess:
    out = tmp / "out"
    overlay = tmp / "overlay.yaml"
    overlay.write_text(f"output:\n  dir: {out.as_posix()}\n"
                       f"  reports_dir: {(tmp / 'reports').as_posix()}\n", encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(REPO / "src"), "PYTHONUTF8": "1",
           "CODEGEN_SKIP_ENV_OVERLAY": "1", "CODEGEN_CONFIG_OVERLAYS": str(overlay),
           "CODEGEN_NOTIFICATION_EMAILS": "syn.dl.prodsupport@synthetic.example"}
    args = [sys.executable, "-m", "codegen.cli", "generate",
            "--config", str(REPO / "config" / "config.yaml")]
    for frd in frds or [FRD]:
        args += ["--frd", str(frd)]
    for sttm in sttms:
        args += ["--sttm", str(sttm)]
    args += ["--output-mode", "framework", "--skip-tests", "--dry-run", "--layer2", "skip"]
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          check=False, env=env, cwd=REPO)   # iig_v1 reads the demo FRD relatively


def _cells(path: Path) -> dict[str, list[tuple]]:
    """Every sheet's values, banner / provenance cells (contract names, sha256) left out."""
    wb = openpyxl.load_workbook(path, read_only=True)
    keep = {}
    for ws in wb.worksheets:
        keep[ws.title] = [tuple(v for v in row if not (isinstance(v, str) and (
            "sha256" in v or "contract" in v.lower()))) for row in ws.iter_rows(values_only=True)]
    wb.close()
    return keep


@pytest.fixture(scope="module")
def single(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("single")
    return tmp, _generate(tmp, [STTM])


@pytest.fixture(scope="module")
def split(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("split")
    return tmp, _generate(tmp, [_part(tmp, "part_a", [0]), _part(tmp, "part_b", [1, 2])])


def test_two_sttms_give_one_combined_set_named_after_the_frd(split):
    tmp, proc = split
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1500:]
    combined = sorted(p.name for p in (tmp / "out" / "combined").iterdir())
    assert combined == ["demo_IIG.xlsx", "demo_IIG_REVIEW.xlsx", "demo_LOG.md"]
    for feed in FEEDS:
        assert (tmp / "out" / feed).is_dir(), feed
    log = (tmp / "out" / "combined" / "demo_LOG.md").read_text(encoding="utf-8")
    assert "STTM contract: part_a (sha256" in log
    assert "STTM contract: part_b (sha256" in log


def test_the_merged_iig_holds_what_the_one_sttm_run_holds(single, split):
    (one, p1), (two, p2) = single, split
    assert p1.returncode == p2.returncode == 0
    names = [p.name for p in (one / "out" / "combined").iterdir()]
    one_iig = one / "out" / "combined" / next(n for n in names if n.endswith("_IIG.xlsx"))
    assert _cells(one_iig) == _cells(two / "out" / "combined" / "demo_IIG.xlsx")


def test_one_sttm_keeps_todays_name(single):
    tmp, proc = single
    assert proc.returncode == 0
    assert "demo_sttm_cv_golden_IIG.xlsx" in {p.name for p in (tmp / "out" / "combined").iterdir()}


def test_a_feed_no_sttm_maps_is_reported_once_and_the_others_run(tmp_path):
    proc = _generate(tmp_path, [_part(tmp_path, "part_a", [0]), _part(tmp_path, "part_b", [1])])
    assert proc.returncode == 1
    fails = [line for line in proc.stdout.splitlines() if "no STTM of this run maps" in line]
    assert len(fails) == 1 and FEEDS[2] in fails[0]
    assert "feed.frd_only" not in proc.stdout and "has no STTM mapping" not in proc.stdout
    assert (tmp_path / "out" / FEEDS[0]).is_dir() and (tmp_path / "out" / FEEDS[1]).is_dir()
    assert not (tmp_path / "out" / FEEDS[2]).exists()


def test_a_feed_two_sttms_map_is_refused_never_picked(tmp_path):
    proc = _generate(tmp_path, [_part(tmp_path, "part_a", [0, 1]),
                                _part(tmp_path, "part_b", [1, 2])])
    assert proc.returncode == 1
    refused = [line for line in proc.stdout.splitlines() if "is mapped by 2 STTMs" in line]
    assert len(refused) == 1 and FEEDS[1] in refused[0] and "STTM 1, 2" in refused[0]
    assert not (tmp_path / "out" / FEEDS[1]).exists()
    assert (tmp_path / "out" / FEEDS[0]).is_dir() and (tmp_path / "out" / FEEDS[2]).is_dir()


def test_one_frd_contract_per_sttm_or_one_for_all(tmp_path):
    a, b, c = (_part(tmp_path, n, [i]) for i, n in enumerate(["p_a", "p_b", "p_c"]))
    proc = _generate(tmp_path, [a, b, c], frds=[FRD, FRD])
    assert proc.returncode == 1 and "2 --frd for 3 --sttm" in proc.stdout
    proc = _generate(tmp_path, [a, b, c], frds=[FRD, FRD, FRD])
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1500:]


@pytest.mark.parametrize(("name", "expected"), [
    ("demo_frd.docx", "demo"), ("FRD_Pyx_X.docx", "Pyx_X"), ("12_My FRD (2).docx", "My"),
    ("12_Claims Feed (2).docx", "Claims_Feed"),
    ("FRD.docx", "FRD"),
])
def test_frd_name(tmp_path, name, expected):
    from codegen.run_artefacts import frd_name

    path = tmp_path / "c.json"
    path.write_text(json.dumps({"generated_from_frd": name}), encoding="utf-8")
    assert frd_name(path) == expected
    assert frd_name(None) is None

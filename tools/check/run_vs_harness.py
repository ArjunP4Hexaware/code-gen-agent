"""`codegen run` vs the container harness on the real pairs (2026-12-17, post262): the same
pair, mock, framework mode, D1 - the outcome per pair, then generate's artefacts by
relative path (same set? same bytes?). Counts and pair numbers only - no client text.

Run AFTER `tools/check/pair_check.sh run` (it reuses that check's copies), alone:

    .venv-d1/bin/python -I tools/check/run_vs_harness.py <RP> [--pairs 1,2,...]

<RP> = the pair check's dir (default /tmp/t/pairs): pairs/, state_new/, out_new/, work_new/.
Writes the runs under <RP>/run_vs_harness/ (deleted by `pair_check.sh cleanup`).
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "src")]

import container_harness as ch  # noqa: E402


def harness_outcomes(out: Path) -> dict[str, str]:
    reports = [p for p in out.glob("run_*/run_*Z_*.json") if not p.name.endswith(".stub.json")]
    if not reports:
        sys.exit(f"no harness report under {out}")
    pairs = json.loads(reports[0].read_text(encoding="utf-8"))["pairs"]
    if isinstance(pairs, dict):
        pairs = [dict(pair=k, **v) if isinstance(v, dict) else {"pair": k, "outcome": v}
                 for k, v in pairs.items()]
    return {str(p.get("pair") or p.get("name")): p.get("outcome") or p.get("status")
            for p in pairs}


def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()} if root.is_dir() else {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rp", type=Path, nargs="?", default=Path("/tmp/t/pairs"))
    ap.add_argument("--pairs", default="")
    args = ap.parse_args()
    rp = args.rp
    harness = harness_outcomes(rp / "out_new")
    wanted = {f"pair_{int(n):02d}" for n in args.pairs.split(",") if n.strip()}
    state = rp / "run_vs_harness" / "state"
    shutil.rmtree(rp / "run_vs_harness", ignore_errors=True)
    shutil.copytree(rp / "state_new", state)
    env = {**os.environ, "CODEGEN_STATE_DIR": str(state), "PYTHONUTF8": "1",
           "CODEGEN_NOTIFICATION_EMAILS": "syn.dl.prodsupport@synthetic.example"}
    env.pop("CODEGEN_CONFIG_OVERLAYS", None)
    same, changed, kinds = 0, [], collections.Counter()
    for name in sorted(harness):
        if wanted and name not in wanted:
            continue
        pair_dir = rp / "pairs" / f"pair_{int(name.split('_')[1])}"
        docs = ch.discover(pair_dir, state)
        if docs["sttm"] is None:
            kinds["no STTM (harness: same)"] += 1
            continue
        out = rp / "run_vs_harness" / name
        cmd = [sys.executable, "-m", "codegen.cli", "run", "--sttm", str(docs["sttm"]),
               "--out", str(out), "--dry-run", "--environment", "D1",
               "--output-mode", "framework"]
        if docs["frd"]:
            cmd += ["--frd", str(docs["frd"])]
        else:
            kinds["no FRD: not comparable (run needs --frd)"] += 1
            continue
        if docs["vdd"]:
            cmd += ["--vdd", str(docs["vdd"])]
        if docs["answers"]:
            cmd += ["--answers", str(docs["answers"])]
        subprocess.run(cmd, cwd="/tmp", env=env, capture_output=True, text=True)
        result_file = out / "RUN_RESULT.json"
        outcome = (json.loads(result_file.read_text(encoding="utf-8"))["outcome"]
                   if result_file.is_file() else "NO_RESULT")
        if outcome == harness[name]:
            same += 1
        else:
            changed.append(f"{name}: harness {harness[name]} -> run {outcome}")
        mine, theirs = files(out / "out"), files(rp / "work_new" / name / "out")
        if set(mine) != set(theirs):
            kinds["artefact paths differ"] += 1
        else:
            differing = sum(1 for k in mine if mine[k] != theirs[k])
            kinds["identical bytes" if not differing else "same paths, bytes differ"] += 1
            if differing:
                kinds["  differing files"] += differing
    print(f"outcomes: {same} same, {len(changed)} changed")
    for line in changed:
        print("  " + line)
    for kind, n in kinds.items():
        print(f"pairs - {kind}: {n}")
    return 0 if not changed else 1


if __name__ == "__main__":
    sys.exit(main())

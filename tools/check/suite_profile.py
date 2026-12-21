"""Where a suite's wall time goes: per xdist worker, per group, per test.

    .venv/bin/python -I tools/check/suite_profile.py [--venv .venv] [--workers 4]
        [--log /tmp/t/profile_<venv>.log] [--reuse] [--top 25]

Runs `<venv>/bin/python -m pytest -p no:cacheprovider -n <workers> --dist loadgroup
-v --durations=0 tests/` from the repo root (never beside another suite or the pair
check - it uses every CPU), then reports:
- wall time, and each worker's BUSY time (sum of its tests' setup + call + teardown)
  - the busiest worker against the mean is the imbalance a better split could win;
- the heaviest xdist groups (conftest: one per module, except `repo_shared_state`);
- the slowest tests (setup / call / teardown summed per test id).
`--reuse` re-reads an existing --log instead of running. Test ids only, no client text.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import time
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORKER_LINE = re.compile(
    r"^\[(gw\d+)\] \[\s*\d+%\] (?:PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS) (\S+)")
DURATION_LINE = re.compile(r"^([\d.]+)s (setup|call|teardown)\s+(\S+)")
WALL_LINE = re.compile(r" in ([\d.]+)s")


def shared_modules() -> set[str]:
    """conftest's `repo_shared_state` group: tests/shared_state_modules.txt."""
    text = (REPO / "tests" / "shared_state_modules.txt").read_text(encoding="utf-8")
    return {line.split("#")[0].strip() for line in text.splitlines() if line.split("#")[0].strip()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--venv", default=".venv")
    ap.add_argument("--workers", default="4")
    ap.add_argument("--log")
    ap.add_argument("--reuse", action="store_true")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    log = Path(a.log or f"/tmp/t/profile_{Path(a.venv).name.lstrip('.')}.log")
    if not a.reuse:
        log.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.monotonic()
        with log.open("w") as fh:
            subprocess.run([str(REPO / a.venv / "bin" / "python"), "-m", "pytest", "-p",
                            "no:cacheprovider", "-n", a.workers, "--dist", "loadgroup", "-v",
                            "--durations=0", "--durations-min=0", "tests/"],
                           cwd=REPO, stdout=fh, stderr=subprocess.STDOUT)
        print(f"ran in {time.monotonic() - t0:.0f} s -> {log}")
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()

    worker_of: dict[str, str] = {}
    for line in lines:
        m = WORKER_LINE.match(line)
        if m:
            worker_of[m.group(2)] = m.group(1)
    per_test: dict[str, float] = defaultdict(float)
    for line in lines:
        m = DURATION_LINE.match(line)
        if m:
            per_test[m.group(3)] += float(m.group(1))
    wall = next((float(m.group(1)) for line in reversed(lines)
                 if (m := WALL_LINE.search(line))), 0.0)

    shared = shared_modules()
    busy: dict[str, float] = defaultdict(float)
    group_time: dict[str, float] = defaultdict(float)
    group_tests: dict[str, int] = defaultdict(int)
    for test, secs in per_test.items():
        busy[worker_of.get(test, "?")] += secs
        module = Path(test.split("::")[0]).stem
        group = "repo_shared_state" if module in shared else module
        group_time[group] += secs
        group_tests[group] += 1

    total = sum(per_test.values())
    print(f"\nwall {wall:.0f} s; {len(per_test)} tests, {total:.0f} s of test time "
          f"(ideal on {len(busy)} workers: {total / max(len(busy), 1):.0f} s)")
    for w, s in sorted(busy.items()):
        print(f"  {w}: busy {s:6.0f} s")
    print(f"\nheaviest groups (of {len(group_time)}):")
    for g, s in sorted(group_time.items(), key=lambda kv: -kv[1])[:a.top]:
        print(f"  {s:7.1f} s  {group_tests[g]:4d} tests  {g}")
    print("\nslowest tests:")
    for t, s in sorted(per_test.items(), key=lambda kv: -kv[1])[:a.top]:
        print(f"  {s:6.1f} s  {t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

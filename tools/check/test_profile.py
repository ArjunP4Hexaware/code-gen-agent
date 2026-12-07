"""Where the suite's time goes (2026-12-07): read a junit XML of a parallel run and print
per-file seconds, the conftest groups' load, and the time in files that start a
subprocess. Test-file names only (the repo's own) - no client text.

    .venv/bin/python -m pytest -n 4 --dist loadgroup --junitxml=/tmp/t/prof/junit.xml \\
        -o junit_family=xunit1 -p no:cacheprovider -q
    .venv/bin/python -I tools/check/test_profile.py /tmp/t/prof/junit.xml [wall seconds] [workers]
"""
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MARKERS = ("ui.backend", '"inputs"', "inputs/uploads")      # tests/conftest.py's list

junit = Path(sys.argv[1])
wall = float(sys.argv[2]) if len(sys.argv) > 2 else None
workers = int(sys.argv[3]) if len(sys.argv) > 3 else 4

per_file: dict[str, float] = defaultdict(float)
count: dict[str, int] = defaultdict(int)
slowest: list[tuple[float, str]] = []
for case in ET.parse(junit).getroot().iter("testcase"):
    seconds = float(case.get("time") or 0)
    name = (case.get("file") or case.get("classname", "").replace(".", "/") + ".py")
    name = Path(name).name
    per_file[name] += seconds
    count[name] += 1
    slowest.append((seconds, f"{name}::{case.get('name')}"))

text = {}
for name in per_file:
    path = REPO / "tests" / name
    text[name] = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
shared = {n for n, t in text.items() if any(m in t for m in MARKERS)}
spawns = {n for n, t in text.items() if "subprocess" in t or "sys.executable" in t}

total = sum(per_file.values())
group_load = {n: s for n, s in per_file.items() if n not in shared}
shared_sum = sum(per_file[n] for n in shared)
print(f"tests: {sum(count.values())} in {len(per_file)} files; test seconds {total:.0f}"
      + (f"; wall {wall:.0f}s on {workers} workers = {wall * workers:.0f} worker-seconds"
         f" ({100 * total / (wall * workers):.0f}% busy in tests)" if wall else ""))
print(f"ideal wall (test seconds / {workers}): {total / workers:.0f}s")
print(f"repo_shared_state group (ONE worker): {len(shared)} files, {shared_sum:.0f}s"
      + (f" = {100 * shared_sum / wall:.0f}% of the wall" if wall else ""))
print(f"files that start a subprocess: {len(spawns)}, {sum(per_file[n] for n in spawns):.0f}s")
print(f"largest single group outside the shared one: "
      f"{max(group_load.values(), default=0):.0f}s")
print("\nslowest files (seconds, tests, flags):")
for name, seconds in sorted(per_file.items(), key=lambda kv: -kv[1])[:25]:
    flags = ",".join(f for f, s in (("shared", shared), ("subprocess", spawns)) if name in s)
    print(f"  {seconds:7.1f}  {count[name]:4d}  {name}  {flags}")
print("\nslowest tests:")
for seconds, name in sorted(slowest, reverse=True)[:15]:
    print(f"  {seconds:7.1f}  {name}")

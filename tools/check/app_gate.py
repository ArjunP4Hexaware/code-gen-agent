"""Each feed's gate verdict and failed checks on a deployed App's served run (2026-12-09).

    python3 -I tools/check/app_gate.py [app]        # default codegen-agent

Reads GET /api/feeds through tools/check/app_api.py (the OAuth profile) and prints, per
feed: its index, verdict and every failed check with its details - masked through
tools/check/mask.py (feed names, table / column names and file names are client text).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_api import client  # noqa: E402
from mask import mask_line  # noqa: E402


def main(argv: list[str]) -> int:
    app = argv[0] if argv else "codegen-agent"
    status, data = client(app)("GET", "/api/feeds", None)
    if status != 200 or not isinstance(data, dict):
        print(f"GET /api/feeds -> {status}")
        return 1
    feeds = data.get("feeds") or []
    if not feeds:
        print(f"{app}: no served run (0 feeds) - run one first")
    for i, feed in enumerate(feeds):
        failed = [c for c in feed.get("checks") or [] if c.get("passed") is False]
        print(f"feed[{i}] {feed.get('verdict')} - {len(failed)} failed check(s)")
        for check in failed:
            print(f"   {check.get('name')} (not_run: {check.get('not_run')})")
            for line in str(check.get("details") or "").splitlines()[:6]:
                print("      " + mask_line(line))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

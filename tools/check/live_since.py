"""The commit an App runs and when that commit FIRST went live (2026-12-22).

`databricks apps get`'s active deployment is not the deploy that shipped a version: every
App is redeployed each morning (~08:40 UTC, the same commit), so its create_time is the
last restart. This walks `apps list-deployments` (newest first) back over the deployments
of the same commit and prints the oldest one's time:

    python -I tools/check/live_since.py <app>   ->  "<sha7> <YYYY-MM-DD HH:MM> <n>"

(n = the deployments of that commit since; "- - - 0" when the App has none). Read-only; the
profile comes from DATABRICKS_CONFIG_FILE / CODEGEN_OAUTH_PROFILE as in ship.sh.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys


def first_live(deployments: list[dict]) -> tuple[str, str, int]:
    """(commit, first-live time, count) of the newest SUCCEEDED deployment's commit."""
    done = [d for d in deployments if (d.get("status") or {}).get("state") == "SUCCEEDED"]
    done.sort(key=lambda d: d.get("create_time") or "", reverse=True)
    if not done:
        return "-", "- -", 0

    def commit(d: dict) -> str:
        g = d.get("git_source") or {}
        return g.get("resolved_commit") or g.get("commit") or ""

    head = commit(done[0])
    if not head:   # a snapshot / workspace-source deploy: no commit to follow
        return "-", (done[0].get("create_time") or "-")[:16].replace("T", " "), 1
    since, n = done[0], 0
    for d in done:
        if commit(d) != head:
            break
        since, n = d, n + 1
    return head[:7], (since.get("create_time") or "-")[:16].replace("T", " "), n


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        return 2
    profile = os.environ.get("CODEGEN_OAUTH_PROFILE", "codegen-oaut")
    out = subprocess.run(
        ["databricks", "apps", "list-deployments", argv[1], "-p", profile, "-o", "json"],
        capture_output=True, text=True, check=False,
    )
    if out.returncode != 0:
        print("- - - 0")
        return 1
    data = json.loads(out.stdout or "[]")
    if isinstance(data, dict):
        data = data.get("app_deployments") or []
    sha, when, n = first_live(data)
    print(sha, when, n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""Message drafts for Soham to send, kept where they survive a reset (2026-12-22).

Drafts written in chat aged out (D15: two tester messages, 2+ weeks). They are
client-facing text, so never git: they live in the Workspace state folder
(`<CODEGEN_STATE_DIR>/notes/drafts/`, from app.yaml; the Apps mirror only
`environments/` and `overlays/`, never `notes/`). /handoff lists the unsent ones.

    python -I tools/check/drafts.py add <slug> <file>   store <file> as <YYYY-MM-DD>_<slug>.md
    python -I tools/check/drafts.py list                 unsent drafts: name + age (no text)
    python -I tools/check/drafts.py show <name>          print one (for the chat)
    python -I tools/check/drafts.py sent <name>          Soham sent it: delete it

A slug is [a-z0-9-] only (checked) and names no person or client term (NOT checked -
the writer's rule: "unified-agent-refresh", never a name). The OAuth profile as in ship.sh.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})_([a-z0-9-]+)\.md$")


def drafts_dir(app_yaml: Path = REPO / "app.yaml") -> str:
    text = app_yaml.read_text(encoding="utf-8")
    m = re.search(r'name: CODEGEN_STATE_DIR\s*\n\s*value: "(?:workspace:)?([^"]+)"', text)
    if not m:
        raise SystemExit("app.yaml names no CODEGEN_STATE_DIR")
    return m.group(1).rstrip("/") + "/notes/drafts"


def age_days(name: str, today: dt.date) -> int | None:
    m = NAME.match(name)
    return (today - dt.date.fromisoformat(m.group(1))).days if m else None


def _cli(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.setdefault("DATABRICKS_CONFIG_FILE", os.environ.get("CODEGEN_OAUTH_CFG", "/tmp/cgs/oauth.cfg"))
    profile = os.environ.get("CODEGEN_OAUTH_PROFILE", "codegen-oaut")
    return subprocess.run(["databricks", *args, "-p", profile], capture_output=True,
                          text=True, check=False, env=env)


def _names(folder: str) -> list[str]:
    done = _cli("workspace", "list", folder, "-o", "json")
    if done.returncode != 0 or not done.stdout.strip():
        return []
    return sorted(o["path"].rsplit("/", 1)[-1] for o in json.loads(done.stdout)
                  if o.get("object_type") == "FILE")


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    folder = drafts_dir()
    if cmd == "list" and len(argv) == 2:
        today = dt.datetime.now(dt.timezone.utc).date()
        names = [n for n in _names(folder) if NAME.match(n)]
        if not names:
            print("drafts: none unsent")
        for n in names:
            print(f"draft: {n} ({age_days(n, today)} days)")
        return 0
    if cmd == "add" and len(argv) == 4:
        slug, src = argv[2], Path(argv[3])
        if not SLUG.match(slug):
            print("a slug is [a-z0-9-] only (no person, no client term)", file=sys.stderr)
            return 2
        name = f"{dt.datetime.now(dt.timezone.utc).date().isoformat()}_{slug}.md"
        _cli("workspace", "mkdirs", folder)
        done = _cli("workspace", "import", f"{folder}/{name}", "--file", str(src),
                    "--format", "AUTO")
        print(f"draft stored: {name}" if done.returncode == 0 else
              f"not stored: {done.stderr.strip()[:200]}")
        return 0 if done.returncode == 0 else 1
    if cmd in ("show", "sent") and len(argv) == 3:
        name = argv[2]
        if not NAME.match(name):
            print("expected <YYYY-MM-DD>_<slug>.md (see: list)", file=sys.stderr)
            return 2
        if cmd == "sent":
            done = _cli("workspace", "delete", f"{folder}/{name}")
            print(f"removed: {name}" if done.returncode == 0 else "not removed")
            return 0 if done.returncode == 0 else 1
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / name
            done = _cli("workspace", "export", f"{folder}/{name}", "--format", "AUTO",
                        "--file", str(out))
            if done.returncode != 0:
                print("not found", file=sys.stderr)
                return 1
            print(out.read_text(encoding="utf-8"))
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

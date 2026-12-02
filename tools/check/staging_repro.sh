#!/usr/bin/env bash
# Reproduce a tester's staging run locally (AGENTS.md "reproduce a tester's bug on THEIR
# documents first (mock, /tmp)"): copy the pair staging has SELECTED, staging's
# codegen-state (environments + overlays) and its layout cache into a local mock App dir.
# Documents land under neutral names (sttm.xlsx / frd.docx); nothing is printed raw.
#
#   tools/check/staging_repro.sh fetch <dir>            # copies into <dir> (e.g. /tmp/t/rp)
#   LOCAL_APP_DIR=<dir> tools/check/serve_local.sh 8640  # then serve it (mock)
#   rm -rf <dir>                                        # ALWAYS after: client copies
#
# The App's paths are read from app.yaml (the workspace user folder); the OAuth profile
# as in ship.sh. The local App then needs the STTM selected and frd.docx uploaded
# (POST /api/demo/workbook {"name": "sttm.xlsx"}, POST /api/demo/upload kind=frd).
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cmd="${1:-}"; dir="${2:-}"
[ "$cmd" = fetch ] && [ -n "$dir" ] || { sed -n '2,13p' "$0"; exit 2; }
export DATABRICKS_CONFIG_FILE="${CODEGEN_OAUTH_CFG:-/tmp/cgs/oauth.cfg}"
PROFILE="${CODEGEN_OAUTH_PROFILE:-codegen-oaut}"
app="${CODEGEN_REPRO_APP:-codegen-agent-staging}"
mkdir -p "$dir/inputs" "$dir/state/layout_profiles" "$dir/codegen-state/environments" \
         "$dir/codegen-state/overlays"
"$REPO/.venv/bin/python" -I - "$REPO/app.yaml" "$dir" "$app" "$PROFILE" <<'EOF'
import json, re, subprocess, sys
from pathlib import Path

app_yaml, out, app, profile = sys.argv[1], Path(sys.argv[2]), sys.argv[3], sys.argv[4]
text = Path(app_yaml).read_text(encoding="utf-8")


def env(name):
    m = re.search(rf"name: {name}\s*\n\s*value: \"(?:workspace:)?([^\"]+)\"", text)
    return m.group(1)


def cli(*args):
    r = subprocess.run(["databricks", *args, "-p", profile], capture_output=True, text=True)
    return r.returncode, r.stdout


def ls(path):
    code, raw = cli("workspace", "list", path, "-o", "json")
    return json.loads(raw) if code == 0 and raw.strip() else []


def export(src, dst):
    return cli("workspace", "export", src, "--format", "AUTO", "--file", str(dst))[0] == 0


def copy_tree(src, dst):
    n = 0
    dst.mkdir(parents=True, exist_ok=True)
    for o in ls(src):
        name = o["path"].rsplit("/", 1)[-1]
        if o["object_type"] == "DIRECTORY":
            n += copy_tree(o["path"], dst / name)     # a folder exported as a file breaks
        else:                                          # the cache (2026-12-02)
            n += export(o["path"], dst / name)
    return n


state = f"{env('CODEGEN_STORAGE_STATE')}/{app}"
inputs = f"{env('CODEGEN_STORAGE_INPUTS')}/{app}"
code_state = env("CODEGEN_STATE_DIR")
sel_path = out / "selection.json"
export(f"{state}/selection.json", sel_path)
sel = json.loads(sel_path.read_text(encoding="utf-8"))
sel_path.unlink()
want = {sel[k]: k for k in ("sttm", "frd") if sel.get(k)}
stack, got = [inputs], set()
while stack:
    for o in ls(stack.pop()):
        if o["object_type"] == "DIRECTORY":
            stack.append(o["path"])
            continue
        name = o["path"].rsplit("/", 1)[-1]
        if name in want and want[name] not in got:
            ext = name.rsplit(".", 1)[-1]
            got.add(want[name]) if export(o["path"], out / "inputs" / f"{want[name]}.{ext}") else None
print("documents:", sorted(got), "of", sorted(want.values()))
print("layout profiles:", copy_tree(f"{state}/layout_profiles", out / "state" / "layout_profiles"))
for sub in ("environments", "overlays"):
    print(f"{sub}:", copy_tree(f"{code_state}/{sub}", out / "codegen-state" / sub))
EOF

#!/usr/bin/env bash
# Rebuild this repo's dev environment after a container reset (2026-10-23):
# the two venvs (.venv with the deck extra), a fresh apt index under /tmp, the deck fonts, the headless Chromium for browser checks, the git hooks, the
# work branch (from a clean main) and the git push login. Idempotent: every step checks before it acts, so a re-run
# on a working container only verifies. The recipe it automates is
# docs/RESTART.md "After a container reset".
#
#   scripts/dev_bootstrap.sh                 everything
#   scripts/dev_bootstrap.sh --no-d1         skip .venv-d1
#   scripts/dev_bootstrap.sh --no-browser    skip Chromium
#   scripts/dev_bootstrap.sh --no-hooks      leave core.hooksPath alone
#
# Never prompts and never writes outside the repo, /tmp and the venvs. The
# Databricks OAuth login is interactive, so it is printed, not run.
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=$(pwd)

DO_D1=1 DO_BROWSER=1 DO_HOOKS=1
for arg in "$@"; do
    case "$arg" in
        --no-d1) DO_D1=0 ;;
        --no-browser) DO_BROWSER=0 ;;
        --no-hooks) DO_HOOKS=0 ;;
        -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

PW_BROWSERS=/tmp/pw
PW_LIBS=/tmp/pwlibs
PW_DEBS=/tmp/pwdebs
PW_LD="$PW_LIBS/usr/lib/x86_64-linux-gnu:$PW_LIBS/lib/x86_64-linux-gnu"
PW_PACKAGES="libglib2.0-0 libnspr4 libnss3 libatk1.0-0 libatk-bridge2.0-0 libdbus-1-3
libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libxkbcommon0 libasound2
libatspi2.0-0 libwayland-server0 libdrm2 libxi6 libxrender1 libxext6 libx11-6 libxcb1
libxau6 libxdmcp6 libbsd0 libmd0 libxcb-randr0"
GLOBAL_HOOKS=$(git config --global --get core.hooksPath || true)
LOCAL_HOOKS="$REPO/.git/codegen-hooks"

summary=()
step() { printf '\n== %s ==\n' "$1"; }
ok() { summary+=("ok    $1"); }
todo() { summary+=("TODO  $1"); }

# -- work branch: a restored checkout comes back on main (the staging App's branch) --
# Only from a clean main: never moves a checkout with local changes or on another branch.
# FIRST, before the venvs (2026-12-17): they install from this tree's pyproject, and main's
# lacked feature's pytest pin - the venvs came up with the versions post259 rules out.
WORK_BRANCH=feature/multi-table
step "work branch"
current=$(git rev-parse --abbrev-ref HEAD)
if [ "$current" = main ] && [ -z "$(git status --porcelain)" ]; then
    git fetch -q origin "$WORK_BRANCH" && git switch -q "$WORK_BRANCH" \
        && git merge -q --ff-only "origin/$WORK_BRANCH" && ok "switched main -> $WORK_BRANCH" \
        || todo "work branch: could not switch to $WORK_BRANCH (see output above)"
elif [ "$current" = "$WORK_BRANCH" ]; then
    ok "on $WORK_BRANCH"
else
    ok "on $current (left as is)"
fi

# -- venvs (uv: pip's isolated pyspark build failed on 2026-10-23) --------------
venv() {   # <dir> <extras> [constraints]
    local dir=$1 extras=$2 constraints=${3:-}
    step "$dir"
    [ -x "$dir/bin/python" ] || uv venv --python 3.12 "$dir"
    if [ -n "$constraints" ]; then
        uv pip install --quiet --python "$dir/bin/python" -e ".[$extras]" -c "$constraints"
    else
        uv pip install --quiet --python "$dir/bin/python" -e ".[$extras]"
    fi
    "$dir/bin/python" -c "import codegen, pytest, xdist" && ok "$dir ($extras)"
}
command -v uv >/dev/null || { echo "uv is required (https://docs.astral.sh/uv/)" >&2; exit 1; }
venv .venv "dev,ui,live,databricks,deck"
[ "$DO_D1" = 1 ] && venv .venv-d1 "dev,databricks" constraints/acfc_d1.txt

# -- apt index: the image's index goes stale (2026-12-14: libasound2 / libdbus-1-3 -> 404) and is
# root-owned, so `apt-get download` below reads a user-owned index under /tmp, refreshed once per reset.
if [ -z "${APT_CONFIG:-}" ]; then
    APT_DIR=/tmp/apt
    mkdir -p "$APT_DIR/lists/partial" "$APT_DIR/cache/archives/partial"
    printf 'Dir::State::Lists "%s/lists";\nDir::Cache "%s/cache";\nDebug::NoLocking "true";\n' \
        "$APT_DIR" "$APT_DIR" > "$APT_DIR/apt.conf"
    export APT_CONFIG="$APT_DIR/apt.conf"
    ls "$APT_DIR"/lists/*_Packages* >/dev/null 2>&1 || apt-get update -qq >/dev/null 2>&1 \
        || echo "apt index refresh failed - apt-get download may 404" >&2
fi

# -- deck fonts: Carlito (Calibri metrics) for tools/deck/mock_render.py (2026-12-04) ----
step "deck fonts"
FONTS=/tmp/fonts
if ! ls "$FONTS"/Carlito-Regular.ttf >/dev/null 2>&1; then
    mkdir -p "$FONTS"
    ( cd "$FONTS" && apt-get download fonts-crosextra-carlito >/dev/null 2>&1 \
      && dpkg-deb -x fonts-crosextra-carlito*.deb x && find x -name 'Carlito-*.ttf' -exec cp {} . \; \
      && rm -rf x fonts-crosextra-carlito*.deb ) || true
fi
if ls "$FONTS"/Carlito-Regular.ttf >/dev/null 2>&1; then
    ok "deck: .venv has python-pptx; fonts in $FONTS (mock_render.py --fonts $FONTS)"
else
    todo "deck fonts: apt-get download fonts-crosextra-carlito failed - mock_render needs them"
fi

# -- headless Chromium for Playwright checks (no root: libs unpacked to /tmp) ----
chromium() {
    step "chromium"
    command -v node >/dev/null || { todo "chromium: node is not installed"; return; }
    [ -d ui/frontend/node_modules/playwright ] || (cd ui/frontend && npm ci --silent)
    PLAYWRIGHT_BROWSERS_PATH=$PW_BROWSERS node ui/frontend/node_modules/playwright/cli.js \
        install chromium-headless-shell >/dev/null
    local shell
    shell=$(find "$PW_BROWSERS" -type f -name chrome-headless-shell -perm -u+x | head -n 1)
    [ -n "$shell" ] || { todo "chromium: no chrome-headless-shell under $PW_BROWSERS"; return; }
    if LD_LIBRARY_PATH=$PW_LD ldd "$shell" | grep -q "not found"; then
        mkdir -p "$PW_DEBS" "$PW_LIBS"
        # shellcheck disable=SC2086  # the package list is word-split on purpose
        (cd "$PW_DEBS" && apt-get download $PW_PACKAGES >/dev/null)
        for deb in "$PW_DEBS"/*.deb; do dpkg -x "$deb" "$PW_LIBS"; done
    fi
    if LD_LIBRARY_PATH=$PW_LD ldd "$shell" | grep "not found"; then
        todo "chromium: libraries still missing (listed above)"
    else
        ok "chromium: LD_LIBRARY_PATH=$PW_LD PLAYWRIGHT_BROWSERS_PATH=$PW_BROWSERS node <script>"
    fi
}
[ "$DO_BROWSER" = 1 ] && chromium

# -- git hooks: the repo's pre-push guard AND the container's global hooks -------
# The container's global core.hooksPath (its post-commit syncs the Workspace)
# shadows scripts/git-hooks. A local hooks dir inside .git (never tracked) runs
# both: for each hook either side defines, the repo's first, then the global's,
# with the same arguments and stdin; the hook fails if either fails.
hooks() {
    step "git hooks"
    mkdir -p "$LOCAL_HOOKS"
    local names
    # `|| true`: a container with no global hooks path (or an empty one) is not an error
    names=$( { ls scripts/git-hooks; [ -z "$GLOBAL_HOOKS" ] || ls "$GLOBAL_HOOKS"; } 2>/dev/null \
             | sort -u || true)
    for name in $names; do
        cat > "$LOCAL_HOOKS/$name" <<EOF
#!/usr/bin/env bash
# Written by scripts/dev_bootstrap.sh: runs the repo's $name hook, then the global one.
# stdin is buffered in a file, byte for byte: \$(cat) would drop the last newline,
# and pre-push's 'while read' loop then never sees its (only) line.
input=\$(mktemp)
trap 'rm -f "\$input"' EXIT
cat > "\$input"
status=0
# the pre-push suites guard (scripts/git-hooks/pre-push) is on in this container only
export CODEGEN_SUITES_GUARD=1
for hook in "$REPO/scripts/git-hooks/$name" "$GLOBAL_HOOKS/$name"; do
    if [ -x "\$hook" ]; then
        "\$hook" "\$@" < "\$input" || status=\$?
    fi
done
exit \$status
EOF
        chmod +x "$LOCAL_HOOKS/$name"
    done
    git config core.hooksPath "$LOCAL_HOOKS"
    ok "git hooks: $(echo "$names" | tr '\n' ' ')-> $LOCAL_HOOKS (repo first, then ${GLOBAL_HOOKS:-no global})"
}
[ "$DO_HOOKS" = 1 ] && hooks

# -- git push login --------------------------------------------------------------
step "git push"
if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
    gh auth setup-git && ok "git push via the gh login"
else
    todo "git push: run 'gh auth login', then re-run this script"
fi

# -- Databricks AI tools: no auto-install (2026-12-22) ----------------------------
# `databricks auth login` otherwise installs ~18 databricks-* skills into ~/.claude/skills
# (their descriptions ride on every request). The setting lives in HOME, so every reset.
step "databricks aitools"
if command -v databricks >/dev/null && databricks aitools auto-install disable >/dev/null 2>&1; then
    ok "databricks aitools auto-install disabled (before the OAuth login)"
else
    todo "databricks aitools auto-install disable failed - after the login, remove the skills it adds"
fi

# -- things that need a person ----------------------------------------------------
if [ ! -f /tmp/cgs/oauth.cfg ]; then
    # The host is filled in here, never left as a placeholder: '<...>' pasted into a shell is a
    # redirect, and the login was typed with it twice (2026-12-07, 2026-12-08).
    mkdir -p /tmp/cgs
    OAUTH_HOST=$(awk '/^\[/{s=$0} s=="[DEFAULT]" && $1=="host"{print $3}' \
        "${DATABRICKS_CONFIG_FILE:-$HOME/.databrickscfg}" 2>/dev/null || true)
    todo "Databricks OAuth (the App's API): Claude runs tools/check/oauth_login.sh start IN THE \
BACKGROUND (never '!'), Soham opens the URL it prints and pastes back the localhost:8020 URL, \
Claude runs tools/check/oauth_login.sh finish '<that URL>' (host ${OAUTH_HOST:-<no DEFAULT host found>})"
fi
SETTINGS=/app/python/source_code/.claude/settings.json
if [ -f "$SETTINGS" ] && "$REPO/.venv/bin/python" -c "
import json, sys
stop = json.load(open(sys.argv[1])).get('hooks', {}).get('Stop')
sys.exit(0 if stop and 'mlflow' in json.dumps(stop).lower() else 1)" "$SETTINGS"; then
    todo "the MLflow Stop hook is back in $SETTINGS: delete hooks.Stop (docs/RESTART.md)"
fi

printf '\n== summary ==\n'
printf '%s\n' "${summary[@]}"

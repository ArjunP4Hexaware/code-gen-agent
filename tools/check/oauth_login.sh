#!/usr/bin/env bash
# The Databricks OAuth login for the App's API, in two steps (2026-12-22). The login's
# callback listens on localhost:8020 INSIDE this container, so Soham's browser cannot reach
# it: he opens the URL, pastes back where it lands, and this script delivers it. Typed by
# hand it failed twice (a '<host>' placeholder pasted into a shell is a redirect, 2026-12-07
# / -08) - so the host is read from the DEFAULT profile, never typed.
#
#   tools/check/oauth_login.sh start            starts the login detached, prints the URL
#   tools/check/oauth_login.sh finish '<url>'   delivers http://localhost:8020/?code=...,
#                                               waits for the profile, checks current-user
#   tools/check/oauth_login.sh check            is the profile usable?
#   tools/check/oauth_login.sh denylist         (re)copy the leak gate's static denylist
#                                               from the state volume (finish does it too)
#
# Profile: CODEGEN_OAUTH_PROFILE (default codegen-oaut) in CODEGEN_OAUTH_CFG (default
# /tmp/cgs/oauth.cfg) - the same as ship.sh / status.sh. A code works only for the login
# that issued it: after a failed finish, start again.
set -uo pipefail
CFG="${CODEGEN_OAUTH_CFG:-/tmp/cgs/oauth.cfg}"
PROFILE="${CODEGEN_OAUTH_PROFILE:-codegen-oaut}"
DIR="$(dirname "$CFG")"; LOG="$DIR/oauth-login.log"; PID="$DIR/oauth-login.pid"
mkdir -p "$DIR"

check() {
  if DATABRICKS_CONFIG_FILE="$CFG" databricks current-user me -p "$PROFILE" -o json 2>/dev/null \
       | grep -q '"userName"'; then
    echo "OAuth profile $PROFILE: OK"
  else
    echo "OAuth profile $PROFILE: not usable - run: $0 start"; return 1
  fi
}

# The leak gate's static denylist for .claude/hooks/client_term_warn.py (2026-12-22): to
# /tmp only (mode 600), never the repo; terms counted, never printed.
DENY_SRC="${CODEGEN_DENYLIST_SRC:-dbfs:/Volumes/d1_dlk/codegen/state/leakgate/denylist_local.txt}"
DENY_DST="${CODEGEN_LEAKGATE_DENYLIST:-/tmp/cgs/denylist_local.txt}"
HOOK_DST="${CODEGEN_HOOK_DENYLIST:-/tmp/cgs/denylist_hook.txt}"
denylist() {
  ( umask 077
    DATABRICKS_CONFIG_FILE="$CFG" databricks fs cp "$DENY_SRC" "$DENY_DST" --overwrite \
      -p "$PROFILE" >/dev/null 2>&1 ) \
    || { echo "denylist: not copied (no access to the state volume?) - the hook stays silent"; return 1; }
  echo "denylist: $(grep -c -v -E '^[[:space:]]*(#|$)' "$DENY_DST") term line(s) -> $DENY_DST"
  # The hook's copy drops the terms the tracked src/ config/ tools/check/ already spell -
  # public by AGENTS.md "Client documents" (e.g. a catalog name in a volume path), or it
  # warns on every path it prints. Line numbers stay those of the full file.
  ( umask 077; python3 -I - "$DENY_DST" "$HOOK_DST" "$(cd "$(dirname "$0")/../.." && pwd)" <<'PY'
import subprocess, sys
src, dst, repo = sys.argv[1:4]
lines = open(src, encoding="utf-8", errors="replace").read().splitlines()
kept = dropped = 0
out = []
for line in lines:
    term = line.strip()
    if term and not term.startswith("#") and len(term) >= 4:
        hit = subprocess.run(["git", "-C", repo, "grep", "-q", "-i", "-F", term, "--",
                              "src", "config", "tools/check"], check=False).returncode == 0
        if hit:
            dropped += 1
            out.append("# (public in the repo)")
            continue
        kept += 1
    out.append(line)
open(dst, "w", encoding="utf-8").write("\n".join(out) + "\n")
print(f"denylist (hook copy): {kept} term(s), {dropped} public in src/ config/ tools/check skipped -> {dst}")
PY
  )
}

case "${1:-}" in
  start)
    host=$(awk '/^\[/{s=$0} s=="[DEFAULT]" && $1=="host"{print $3}' \
           "${DATABRICKS_CONFIG_FILE:-$HOME/.databrickscfg}" 2>/dev/null)
    [ -n "$host" ] || { echo "no host in the DEFAULT profile (databricks auth profiles)"; exit 1; }
    if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then kill "$(cat "$PID")"; fi
    : > "$LOG"
    BROWSER=echo DATABRICKS_CONFIG_FILE="$CFG" nohup databricks auth login \
      --host "$host" --profile "$PROFILE" > "$LOG" 2>&1 &
    echo $! > "$PID"
    for _ in $(seq 1 30); do
      url=$(grep -o 'https://[^ ]*oidc/v1/authorize[^ ]*' "$LOG" | head -n 1)
      [ -n "$url" ] && break
      sleep 1
    done
    [ -n "${url:-}" ] || { echo "the login printed no URL - see $LOG"; exit 1; }
    echo "Open this URL, sign in, then paste back the http://localhost:8020/?code=... address:"
    echo "$url"
    ;;
  finish)
    cb="${2:-}"
    case "$cb" in
      http://localhost:8020/\?code=*) ;;
      *) echo "expected the http://localhost:8020/?code=... URL"; exit 2 ;;
    esac
    [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null \
      || { echo "no login waiting (it ended or timed out) - run: $0 start"; exit 1; }
    curl -s -o /dev/null "$cb" || true
    for _ in $(seq 1 20); do
      kill -0 "$(cat "$PID")" 2>/dev/null || break
      sleep 1
    done
    grep -q 'successfully saved' "$LOG" || { echo "the login did not save the profile - see $LOG"; exit 1; }
    rm -f "$PID"
    check && denylist
    ;;
  check) check ;;
  denylist) denylist ;;
  *) sed -n '2,17p' "$0"; exit 2 ;;
esac

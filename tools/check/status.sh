#!/usr/bin/env bash
# What runs where, in one call (2026-12-22): every session began by rebuilding this by hand
# (apps get, /api/health, main vs feature), and an unrecorded staging deploy was found only
# that way. Read-only: no deploy, no start / stop, no run.
#
#   tools/check/status.sh            the Apps + the branches + CI
#
# Per App: compute state, the active deployment's commit + time, /api/health's version (an
# ACTIVE App of ours only). Then main / feature (tips, identical trees?, local vs origin),
# the last CI result per branch, and the open wip branches. Needs the OAuth profile
# (CODEGEN_OAUTH_CFG / CODEGEN_OAUTH_PROFILE, as ship.sh); without it the App lines say so.
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export DATABRICKS_CONFIG_FILE="${CODEGEN_OAUTH_CFG:-/tmp/cgs/oauth.cfg}"
PROFILE="${CODEGEN_OAUTH_PROFILE:-codegen-oaut}"
PY="$REPO/.venv/bin/python"

echo "== Apps"
for app in codegen-agent codegen-agent-staging acfc-unified-agent; do
  info=$(databricks apps get "$app" -p "$PROFILE" -o json 2>/dev/null | python3 -c "
import sys, json
a = json.load(sys.stdin)
d = a.get('active_deployment') or {}
g = d.get('git_source') or {}
p = (a.get('pending_deployment') or {}).get('status') or {}
ref = g.get('branch') or ('commit' if g.get('commit') else '') or ('snapshot' if d else '-')
print((a.get('compute_status') or {}).get('state') or '?',
      (g.get('resolved_commit') or g.get('commit') or '-')[:7], ref,
      (d.get('create_time') or '-')[:16].replace('T', '_'),
      (d.get('status') or {}).get('state') or '-',
      ('pending:' + p['state']) if p.get('state') else '')
" 2>/dev/null) || info=""
  if [ -z "$info" ]; then
    printf '%-24s not readable (OAuth login? no access?)\n' "$app"; continue
  fi
  read -r compute sha ref when dstate pending <<<"$info"
  health="-"
  if [ "$compute" = ACTIVE ] && [ "$app" != acfc-unified-agent ] && [ -x "$PY" ]; then
    health=$("$PY" -I "$REPO/tools/check/app_api.py" "$app" GET /api/health --field version 2>/dev/null) \
      || health="no answer"
  fi
  # the commit's FIRST deploy, not the daily ~08:40 UTC redeploy apps get shows (live_since.py)
  read -r lsha since_d since_t n <<<"$(python3 -I "$REPO/tools/check/live_since.py" "$app" 2>/dev/null || echo '- - - 0')"
  if [ "$sha" = "-" ] && [ "$lsha" != "-" ]; then sha=$lsha; ref="last deployment"; fi   # a stopped App
  if [ "$lsha" != "-" ]; then live="live since ${since_d}_${since_t} UTC ($n deploys)"
  else live="last deploy ${since_d}_${since_t} UTC (snapshot - no commit to follow)"; fi
  printf '%-24s %-8s %s (%s) %s %s  health %s %s\n' \
    "$app" "$compute" "$sha" "$ref" "$live" "$dstate" "$health" "$pending"
done

echo "== Branches"
git -C "$REPO" fetch -q origin 2>/dev/null || echo "(fetch failed - origin as last fetched)"
for b in main feature/multi-table; do
  printf '%-22s origin %s  %s\n' "$b" "$(git -C "$REPO" rev-parse --short "origin/$b")" \
    "$(git -C "$REPO" log -1 --format='%ad %s' --date=format:'%m-%d %H:%M' "origin/$b" | cut -c1-90)"
done
if [ "$(git -C "$REPO" rev-parse origin/main^{tree})" = "$(git -C "$REPO" rev-parse origin/feature/multi-table^{tree})" ]; then
  echo "main tree = feature tree (staging can carry feature as is)"
else
  echo "main tree != feature tree: feature is $(git -C "$REPO" rev-list --count origin/main..origin/feature/multi-table) commits on"
fi
for b in main feature/multi-table; do
  v=$(git -C "$REPO" show "origin/$b:pyproject.toml" | sed -n 's/^version = "\(.*\)"/\1/p')
  echo "version on $b: $v"
done
cur=$(git -C "$REPO" branch --show-current)
ab=$(git -C "$REPO" rev-list --left-right --count "origin/$cur...HEAD" 2>/dev/null | awk '{print "behind " $1 ", ahead " $2}')
dirty=$(git -C "$REPO" status --porcelain | wc -l)
echo "local: $cur, ${ab:-no upstream}, $dirty changed file(s)"
wip=$(git -C "$REPO" branch -r --list 'origin/wip/*' | tr -d ' ' | tr '\n' ' ')
echo "wip branches: ${wip:-none}"

echo "== CI"
for b in feature/multi-table main; do
  ci=$(gh run list -R "$(git -C "$REPO" remote get-url origin | sed 's#.*github.com/##; s#\.git$##')" \
         -b "$b" -L 1 --json conclusion,status,headSha \
         -q '.[0] | "\(.status) \(.conclusion) on \(.headSha[:7])"' 2>/dev/null) || ci="unknown (gh?)"
  case "$ci" in null*|"") ci="no runs";; esac
  echo "$b: $ci"
done

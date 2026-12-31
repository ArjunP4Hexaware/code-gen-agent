#!/usr/bin/env bash
# The checks a committed version needs before its push (AGENTS.md "Tests", "Proving a fix"),
# in order, each alone where it must be, ending in ONE summary to paste into BUG_FIX_LOG /
# CHANGELOG (counts, outcomes, kinds - masked; never a client word).
#
#   tools/check/verify.sh [--old <ref>] [--rob <edit>[,<edit>...]] [--no-pairs]
#
#   1. the tree is committed (src/ tests/ config/ scripts/ ui/frontend/src clean)
#   2. ruff on src/ tests/ (+ the changed tools/ files), the newest ruff too, the last CI result
#   3. ui/frontend/src changed vs <old>: vitest + tsc, and dist must be rebuilt (tracked)
#   4. both venvs' full suites (SUITES_MODE: serial = one after the other, each -n 3 -
#      measured faster on this 4-CPU container, 2026-12-04; -n 3 beat -n 4, 2026-12-16; parallel = both at once)
#   5. the pair check (pairs 1-20), alone: tools/check/pair_check.sh run <old>   (--no-pairs skips it -
#      only for a change that cannot move output: tools / docs / UI copy)
#   6. --rob: the robustness check - base + each named edit set on this tree, then compare
#      (tools/check/robustness/run.sh; prepare exports the pairs once)
#   7. the summary: $VERIFY_DIR/summary.txt (default /tmp/t/verify) and stdout
#
# <old> defaults to the last commit whose tree under src/ config/ scripts/ differs from HEAD's
# (the previous version) - never HEAD itself. Client copies: pair_check.sh / run.sh cleanup
# at the session's end (/handoff).
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO"
OUT="${VERIFY_DIR:-/tmp/t/verify}"; mkdir -p "$OUT"
MODE="${SUITES_MODE:-serial}"
# 2026-12-22: the scrub test reads the leak gate's static denylist when it is named; the
# container's copy (oauth_login.sh) is used by default - without it the check ran blind.
if [ -z "${CODEGEN_LEAKGATE_DENYLIST:-}" ] && [ -f /tmp/cgs/denylist_local.txt ]; then
  export CODEGEN_LEAKGATE_DENYLIST=/tmp/cgs/denylist_local.txt
fi
OLD=""; ROB=""; PAIRS=1
while [ $# -gt 0 ]; do
  case "$1" in
    --old) OLD="$2"; shift 2 ;;
    --rob) ROB="$2"; shift 2 ;;
    --no-pairs) PAIRS=0; shift ;;
    *) sed -n '2,20p' "$0"; exit 2 ;;
  esac
done
S="$OUT/summary.txt"; : > "$S"
say() { echo "$*" | tee -a "$S"; }
mask() { python3 -I "$REPO/tools/check/mask.py"; }

# 1 committed
if ! git diff --quiet HEAD -- src tests config scripts ui/frontend/src; then
  echo "verify: uncommitted changes under src/ tests/ config/ scripts/ ui/frontend/src - commit first"; exit 1
fi
if [ -z "$OLD" ]; then
  OLD=$(git log --format=%H -n 1 HEAD~1 -- src config scripts)
  [ -n "$OLD" ] && git diff --quiet "$OLD" HEAD -- src config scripts && OLD="$OLD~1"
fi
say "verify $(git log --oneline -1 HEAD | cut -c1-8) vs $(git rev-parse --short "$OLD") - $(grep -m1 '^version' pyproject.toml)"
say "scrub: static denylist $([ -n "${CODEGEN_LEAKGATE_DENYLIST:-}" ] && echo loaded || echo 'NOT loaded (oauth_login.sh denylist)')"

# 2 lint
if .venv/bin/ruff check src/ tests/ > "$OUT/ruff.log" 2>&1; then say "ruff: clean"
else say "ruff: FAILED (see $OUT/ruff.log)"; exit 1; fi
# 2b the NEWEST ruff: CI and the App install ruff unpinned (`ruff>=0.5`), so a new release
# can add a rule the venv's ruff lacks (2026-12-16: ruff 0.17.7 kept CI red for 5+ days)
if latest=$(timeout 120 uv tool run ruff@latest --version 2>/dev/null); then
  if timeout 120 uv tool run ruff@latest check src/ tests/ > "$OUT/ruff_latest.log" 2>&1; then
    say "ruff latest ($latest): clean"
  else say "ruff latest ($latest): FAILED - CI will fail too (see $OUT/ruff_latest.log)"; exit 1; fi
else say "ruff latest: not checked (no network for uv)"; fi
# 2c the branch's last CI result (red CI went unseen 2026-12-11..16)
ci=$(gh run list -b "$(git branch --show-current)" -L 1 --json conclusion,headSha \
       -q '.[0] | "\(.conclusion) on \(.headSha[:7])"' 2>/dev/null) && say "CI last push: $ci"

# 3 frontend
if ! git diff --quiet "$OLD" HEAD -- ui/frontend/src; then
  ( cd ui/frontend && node node_modules/vitest/vitest.mjs run > "$OUT/vitest.log" 2>&1 \
    && node node_modules/typescript/bin/tsc --noEmit -p . > "$OUT/tsc.log" 2>&1 )
  rc=$?
  say "frontend: $(grep -E 'Tests +[0-9]' "$OUT/vitest.log" | tail -1 | xargs) tsc rc=$rc"
  git diff --quiet "$OLD" HEAD -- ui/frontend/dist && say "frontend: WARNING dist not rebuilt (npm run build)"
  [ $rc -eq 0 ] || exit 1
fi

# 4 suites
run_suite() { timeout 3600 "$1/bin/python" -m pytest -q -n 3 --dist loadgroup > "$2" 2>&1; echo "exit $?" >> "$2"; }
t0=$(date +%s)
if [ "$MODE" = parallel ]; then
  run_suite .venv "$OUT/venv.log" & run_suite .venv-d1 "$OUT/d1.log" & wait
else
  run_suite .venv "$OUT/venv.log"; run_suite .venv-d1 "$OUT/d1.log"
fi
for f in venv d1; do
  name=$([ $f = venv ] && echo .venv || echo .venv-d1)
  say "suite $name: $(grep -E '[0-9]+ passed' "$OUT/$f.log" | tail -1 | sed 's/ in .*//') ($(tail -1 "$OUT/$f.log"))"
done
say "suites: $(( ($(date +%s) - t0) / 60 )) min ($MODE)"
grep -q "^exit 0" "$OUT/venv.log" && grep -q "^exit 0" "$OUT/d1.log" || { say "suites: FAILED - read the logs"; exit 1; }

# 5 pair check (alone)
if [ $PAIRS -eq 1 ]; then
  t0=$(date +%s)
  tools/check/pair_check.sh run "$OLD" > "$OUT/pairs.log" 2>&1
  grep -E "same outcomes|^old: \{|^new: \{|files old/new|only in|REAL changes by pair|^ +[0-9]+ +" "$OUT/pairs.log" \
    | mask | sed 's/^/pairs: /' | tee -a "$S"
  say "pairs: $(( ($(date +%s) - t0) / 60 )) min"
fi

# 6 robustness
if [ -n "$ROB" ]; then
  tools/check/robustness/run.sh prepare > "$OUT/rob.log" 2>&1
  tools/check/robustness/run.sh one base >> "$OUT/rob.log" 2>&1
  for m in ${ROB//,/ }; do tools/check/robustness/run.sh one "$m" >> "$OUT/rob.log" 2>&1; done
  tools/check/robustness/run.sh compare ${ROB//,/ } 2>&1 | grep -E "^##|OUTCOME|VALUES" | sed 's/^/rob: /' | tee -a "$S"
fi
say "summary: $S"

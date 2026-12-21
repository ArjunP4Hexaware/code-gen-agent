#!/usr/bin/env bash
# Repeat a suite until a named test fails, and RECORD every attempt (docs/acfc/FLAKE_LOG.md).
#
#   tools/check/flake_hunt.sh <test-id-substring> [--runs N] [--workers N|auto]
#       [--env d1|full] [--fresh once|each] [--note "<hypothesis>"]
#
# Runs in a throwaway worktree of HEAD (/tmp/t/flakehunt) with its OWN venv, installed
# from that worktree like CI does (uv, `-e ".[<extras>]"`, d1 with constraints/acfc_d1.txt;
# an editable install pointing at the main checkout breaks the CLI tests that locate the
# repo). --fresh each = a new venv per run (no .pyc yet, as on a CI runner); once = one venv.
# Each run: `python -m pytest -p no:cacheprovider -n <workers> --dist loadgroup -v tests/`.
# On a hit the failure section (with conftest's missing-module diagnostics) is kept in
# /tmp/t/flakehunt_hit_<n>.log; the record line goes to stdout and, with FLAKE_RECORD set
# (default docs/acfc/FLAKE_LOG.md of the MAIN checkout), is appended under "## Attempts".
# Never run beside a suite or the pair check (it uses every CPU). Test ids only - no
# client text reaches the record.
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TARGET="${1:?usage: flake_hunt.sh <test-id-substring> [options]}"; shift
RUNS=5; WORKERS=auto; ENVN=d1; FRESH=once; NOTE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --runs) RUNS="$2"; shift 2 ;;
    --workers) WORKERS="$2"; shift 2 ;;
    --env) ENVN="$2"; shift 2 ;;
    --fresh) FRESH="$2"; shift 2 ;;
    --note) NOTE="$2"; shift 2 ;;
    *) sed -n '2,17p' "$0"; exit 2 ;;
  esac
done
RECORD="${FLAKE_RECORD:-$REPO/docs/acfc/FLAKE_LOG.md}"
WT=/tmp/t/flakehunt; VENV=/tmp/t/flakehunt_venv
SHA=$(git -C "$REPO" rev-parse --short HEAD)
if [ "$ENVN" = d1 ]; then EXTRAS="dev,databricks"; CONS=(-c constraints/acfc_d1.txt)
else EXTRAS="dev,ui,live,databricks"; CONS=(); fi

git -C "$REPO" worktree remove --force "$WT" 2>/dev/null
git -C "$REPO" worktree add -q --detach "$WT" HEAD || exit 1
trap 'git -C "$REPO" worktree remove --force "$WT" 2>/dev/null; rm -rf "$VENV"' EXIT

# The container's uv supply-chain cooldown (`[tool.uv] exclude-newer` in a pyproject ABOVE the
# repo) applies only to uv runs inside that directory; this venv is built from /tmp, so the
# cooldown is passed on explicitly (2026-12-16: without it the hunt got pytest-xdist 3.9.0,
# 5 days old, past the 7-day cooldown).
if [ -z "${UV_EXCLUDE_NEWER:-}" ]; then
  d="$REPO"
  while [ "$d" != / ]; do
    d=$(dirname "$d")
    v=$(sed -n 's/^exclude-newer *= *"\(.*\)"/\1/p' "$d/pyproject.toml" 2>/dev/null | head -1)
    [ -n "$v" ] && { export UV_EXCLUDE_NEWER="$v"; echo "flake_hunt: uv cooldown $v (from $d/pyproject.toml)"; break; }
  done
fi

make_venv() {
  rm -rf "$VENV"
  ( cd "$WT" && uv venv -q --python 3.12 "$VENV" \
      && uv pip install -q --python "$VENV/bin/python" -e ".[$EXTRAS]" "${CONS[@]}" ) \
    || { echo "flake_hunt: venv install failed"; exit 1; }
}

hits=0; done_runs=0; secs=()
[ "$FRESH" = once ] && make_venv
for i in $(seq 1 "$RUNS"); do
  [ "$FRESH" = each ] && make_venv
  log=/tmp/t/flakehunt_run.log; t0=$(date +%s)
  ( cd "$WT" && "$VENV/bin/python" -m pytest -p no:cacheprovider -n "$WORKERS" \
      --dist loadgroup -v tests/ ) > "$log" 2>&1
  secs+=($(( $(date +%s) - t0 ))); done_runs=$i
  other=$(grep "^FAILED" "$log" | grep -v -- "$TARGET" | sed 's/ - .*//' | sort -u | tr '\n' ' ')
  if grep -q "^FAILED.*$TARGET" "$log"; then
    hits=$((hits + 1)); cp "$log" "/tmp/t/flakehunt_hit_$hits.log"
    echo "run $i: HIT (log /tmp/t/flakehunt_hit_$hits.log)"
  else
    echo "run $i: no hit - $(tail -1 "$log" | tr -d '=' | xargs)${other:+ | other failures: $other}"
  fi
done

avg=$(( ( $(IFS=+; echo "${secs[*]}") ) / ${#secs[@]} ))
line="| $(date -u +%Y-%m-%d) | $SHA | $ENVN | -n $WORKERS | fresh $FRESH | $hits / $done_runs | ${avg} s | ${NOTE:--} |"
echo "$line"
if [ -f "$RECORD" ] && grep -q "^## Attempts" "$RECORD"; then
  python3 - "$RECORD" "$line" <<'PY'
import sys
path, line = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
head, _, rest = text.partition("## Attempts")
lines = rest.split("\n")
# append after the last table row of the Attempts section
last = max(i for i, l in enumerate(lines) if l.startswith("|"))
lines.insert(last + 1, line)
open(path, "w", encoding="utf-8").write(head + "## Attempts" + "\n".join(lines))
PY
  echo "recorded in $RECORD"
fi

#!/usr/bin/env bash
# The robustness check (2026-11-30, CLAUDE_HISTORY §[H34]): meaning-preserving edits of
# every real pair (mock, framework mode), each run through the container harness and
# compared with the unedited baseline - outcomes, IIG values, DDL lines; counts only.
# Client copies stay under $ROB_DIR (default /tmp/t/rob); `cleanup` deletes them.
# Run it ALONE (beside the suites a pair times out), like the pair check.
#
#   tools/check/robustness/run.sh prepare            # export pairs + state (CLI login)
#   tools/check/robustness/run.sh one <m|base>       # one edit set (base = unedited)
#   tools/check/robustness/run.sh all                # base + every edit set, then compare
#   tools/check/robustness/run.sh compare [<m>...]   # outcomes + value counts vs base
#   tools/check/robustness/run.sh errors <m>...      # masked first error of moved runs
#   tools/check/robustness/run.sh cleanup
#
# Edit sets (mutate.py): s_resave s_header_case s_rows_on_top s_title_row s_col_on_left
# s_blank_sheet_first s_notes_column f_resave f_label_case_colon f_nbsp f_title_on_top.
# One pair, which frame raised: robustness/diag.py. Which columns moved: coldiff.py.
# The baseline's work dir doubles as a reach scan input (tools/check/reach/).
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
T="$REPO/tools/check/robustness"
R="${ROB_DIR:-/tmp/t/rob}"
PY="$REPO/.venv-d1/bin/python"
PAIRS="${ROB_PAIRS:-1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17}"
PROFILE="${DATABRICKS_PROFILE_ARG:-}"
EDITS="s_resave s_header_case s_rows_on_top s_title_row s_col_on_left s_blank_sheet_first s_notes_column f_resave f_label_case_colon f_nbsp f_title_on_top"

prepare() {
  mkdir -p "$R"
  if [ ! -d "$R/src_pairs" ]; then
    me=$(databricks current-user me $PROFILE -o json | python3 -c "import sys,json;print(json.load(sys.stdin)['userName'])")
    databricks workspace export-dir "/Workspace/Users/$me/frd_sttm_pairs" "$R/src_pairs" $PROFILE >/dev/null
  fi
  if [ ! -d "$R/src_state" ]; then
    mkdir -p "$R/src_state"
    for sub in environments overlays leakgate answers; do
      databricks fs cp -r "dbfs:/Volumes/d1_dlk/codegen/state/$sub" "$R/src_state/$sub" $PROFILE >/dev/null
    done
  fi
  echo "pairs: $(ls "$R/src_pairs" | wc -l) dirs; state subdirs: $(ls "$R/src_state" | wc -l)"
}

one() {
  local m=$1
  rm -rf "$R/pairs_$m" "$R/state_$m" "$R/out_$m" "$R/work_$m"
  if [ "$m" = base ]; then
    cp -r "$R/src_pairs" "$R/pairs_$m"
  else
    "$REPO/.venv/bin/python" -I "$T/mutate.py" "$REPO" "$R/src_pairs" "$R/pairs_$m" "$m" \
      > "$R/mutate_$m.log" 2>&1 || { echo "$m: MUTATE FAILED"; tail -3 "$R/mutate_$m.log" | python3 -I "$REPO/tools/check/mask.py"; return 1; }
  fi
  cp -r "$R/src_state" "$R/state_$m"
  if [ "$m" = s_col_on_left ]; then  # saved column answers move with the inserted column
    "$REPO/.venv/bin/python" -I "$T/shift_answers.py" 1 "$R/pairs_$m" "$R/state_$m/answers" \
      >> "$R/mutate_$m.log" 2>&1
  fi
  ( cd /tmp && PYTHONUTF8=1 CODEGEN_NOTIFICATION_EMAILS=syn.dl.prodsupport@synthetic.example \
      timeout 3600 "$PY" "$REPO/scripts/container_harness.py" --pairs-dir "$R/pairs_$m" \
      --state-dir "$R/state_$m" --out "$R/out_$m" --work "$R/work_$m" --label "rob_$m" \
      --pairs "$PAIRS" --dry-run --output-mode framework ) > "$R/harness_$m.log" 2>&1
  local rc=$?
  echo "$m: harness exit $rc ($(tail -1 "$R/mutate_$m.log" 2>/dev/null | python3 -I "$REPO/tools/check/mask.py"))"
}

case "${1:-}" in
prepare) prepare ;;
one) prepare >/dev/null; one "$2" ;;
all)
  prepare
  for m in base $EDITS; do one "$m"; done
  "$REPO/.venv/bin/python" -I "$T/compare.py" "$R" $EDITS ;;
compare) shift; "$REPO/.venv/bin/python" -I "$T/compare.py" "$R" ${@:-$EDITS} ;;
errors) shift; "$REPO/.venv/bin/python" -I "$T/errors.py" "$R" "$@" ;;
cleanup) rm -rf "$R"; echo "deleted $R" ;;
*) sed -n '2,20p' "$0"; exit 2 ;;
esac

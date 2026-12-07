#!/usr/bin/env bash
# One pair's layout bands, base vs edit sets, each on a fresh state copy (robustness dirs).
#   PAIR=pair_2 MUTS="base s_notes_column" tools/check/robustness/layout_bands.sh | python3 -I tools/check/mask.py
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
R="${ROB_DIR:-/tmp/t/rob}"
for m in ${MUTS:-base}; do
  W=$R/diag_$m; rm -rf "$W"; mkdir -p "$W"; cp -r "$R/src_state" "$W/state"
  ( cd /tmp && PYTHONUTF8=1 CODEGEN_PROVIDER=mock CODEGEN_STATE_DIR="$W/state" \
    CODEGEN_NOTIFICATION_EMAILS=syn.dl.prodsupport@synthetic.example \
    PYTHONPATH=$REPO/src:$REPO/scripts "$REPO/.venv-d1/bin/python" -I \
      "$REPO/tools/check/robustness/layout_bands.py" "$R/pairs_$m/${PAIR:-pair_1}" "$W"
  ) 2>&1 | sed "s/^/$m: /"
done

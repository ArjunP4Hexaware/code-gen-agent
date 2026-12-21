#!/usr/bin/env bash
# The Office Script checks of tools/tracker/README.md, in one go (synthetic data only):
# the rules heuristic, lines <= 72, tsc --strict against a minimal ExcelScript
# declaration, then the export script run on a fake workbook (title row, dates, a cell
# long enough to split into continuation rows).
#   tools/tracker/osc_check/check.sh tools/tracker/export_incident_tracker.ts
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
script="$1"
python3 "$repo/tools/tracker/check_office_script.py" "$script"
long=$(awk 'length > 72' "$script" | wc -l)
[ "$long" -eq 0 ] || { echo "lines over 72 characters: $long"; exit 1; }
out="$(mktemp -d)"
cp "$script" "$out/script.ts"
node "$repo/ui/frontend/node_modules/typescript/bin/tsc" --strict --target es2019 \
  --lib es2019 --outDir "$out/js" "$here/excel.d.ts" "$out/script.ts"
echo "tsc --strict: ok"
if [ "$(basename "$script")" = "export_incident_tracker.ts" ]; then
  node "$here/run_export.js" "$out/js/script.js"
fi
rm -rf "$out"

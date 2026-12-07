#!/usr/bin/env bash
# One pair through the container harness, mock, framework mode - the quick re-run of a
# tester's pair on THIS checkout (AGENTS.md "Reproduce a tester's bug on THEIR documents").
# Prints the outcome and the open answer lines (keys with indices masked) - no client words.
#
#   tools/check/one_pair.sh <dir holding pair_1/{frd.docx,sttm.xlsx}> <codegen-state dir>
#   (e.g. the pair from Workspace frd_sttm_pairs/pair_<n>, the state from staging_repro.sh fetch)
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
pairs=$1; state=$2; run=$(mktemp -d /tmp/t/onepair.XXXX)
( cd /tmp && PYTHONUTF8=1 CODEGEN_NOTIFICATION_EMAILS=syn.dl.prodsupport@synthetic.example \
    "$REPO/.venv/bin/python" "$REPO/scripts/container_harness.py" --pairs-dir "$pairs" \
    --state-dir "$state" --out "$run/out" --work "$run/work" --pairs 1 --dry-run \
    --output-mode framework ) > "$run/harness.log" 2>&1 || echo "harness exit $?"
"$REPO/.venv/bin/python" -I - "$run/work/pair_01" "$REPO/tools/check" <<'PY'
import json, re, sys
from pathlib import Path
sys.path.insert(0, sys.argv[2])
from mask import mask_line          # a feed key carries a table name - mask every line
work = Path(sys.argv[1])
print = (lambda *a, _p=print: _p(mask_line(" ".join(str(x) for x in a))))
d = json.loads((work / "out" / "CODEGEN_STAGES.json").read_text())
print("outcome:", d["stages"]["generate"]["status"], "exit", d.get("exit"))
for q in d["questions"]:
    print(" ", q["line"], re.sub(r"\[\d+\]", "[n]", q["key"]), "blocking" if q["blocking"] else "")
PY
echo "work: $run (client copies - rm -rf after)"

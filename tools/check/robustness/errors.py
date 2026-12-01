"""First error line of each run whose outcome moved vs base, through tools/check/mask.py
(words not in the repo's src/ + config/ print as 'w'). usage: errors.py <rob dir> <mutation>..."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mask import mask_line  # noqa: E402

R = Path(sys.argv[1])


def runs(m):
    rep = json.loads((R / f"out_{m}" / f"rob_{m}" / f"rob_{m}.json").read_text())
    return {r["pair"]: r for r in rep["pairs"]}


base = runs("base")
for m in sys.argv[2:]:
    for pair, r in sorted(runs(m).items()):
        if r["outcome"] == base[pair]["outcome"]:
            continue
        bad = [(n, s) for n, s in r["stages"].items() if s["status"] not in ("PASS", "SKIPPED")]
        n, s = bad[0] if bad else ("-", {"first_error_line": r.get("error")})
        print(f"{m:20} {pair} {base[pair]['outcome']}->{r['outcome']} stage {n}: "
              f"{mask_line(s.get('first_error_line') or '')[:220]}")

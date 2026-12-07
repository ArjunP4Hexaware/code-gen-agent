"""The weekly status report's CodeGen lines from a short bullets file - one command a week.

    .venv/bin/python tools/deck/wsr_codegen.py <WSR.pptx> <bullets.yaml> <out.pptx>

bullets.yaml (keep it in /tmp - it is client-facing text; write it from the week's
CHANGELOG_ACFC.md + RESTART "Open, in order", in Soham's voice, short like last week's):

    completed:   [<line>, <line>]        # slide 4, CodeGen panel, COMPLETED
    in_progress: [<line>, <line>]        #                        IN PROGRESS
    next_steps:  [<line>, <line>]        #                        NEXT STEPS
    action_item: <line>                  # slide 6, Action Items column, the CodeGen line
    next_step:   <line>                  # slide 6, Next steps column, the CodeGen line
    footer:      "WSR | Dec 2026"        # optional, slide 4

A missing key leaves that box as it is. Each box is found by its shape name in the team's
deck (as of the Dec 04 copy) AND its current text's start ("•" / "CodeGen:" / "WSR |"), so a
reshaped deck stops the script before anything is written - then find the new names with
tools/deck/dump_shapes.py and update SLOTS. Bullets on slide 4 get the "• " the deck uses.
Lengths: keep each line near last week's (slide 4 ~ 90-125 chars, slide 6 ~ 70-90); the
script prints each line's length. Download / upload: `databricks workspace export|import`.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from swap_text import main as swap  # noqa: E402

# key -> [(slide, shape name, current-text prefix), ...] in bullet order
SLOTS = {
    "completed": [(4, "TextBox 8", "•"), (4, "TextBox 9", "•")],
    "in_progress": [(4, "TextBox 31", "•"), (4, "TextBox 12", "•")],
    "next_steps": [(4, "TextBox 14", "•"), (4, "TextBox 15", "•")],
    "action_item": [(6, "Text 57", "CodeGen:")],
    "next_step": [(6, "Text 72", "CodeGen:")],
    "footer": [(4, "TextBox 30", "WSR |")],
}


def edits_for(bullets: dict) -> list[dict]:
    edits = []
    for key, slots in SLOTS.items():
        if key not in bullets:
            continue
        lines = bullets[key] if isinstance(bullets[key], list) else [bullets[key]]
        if len(lines) != len(slots):
            raise SystemExit(f"{key}: {len(lines)} line(s) for {len(slots)} box(es)")
        for (slide, shape, prefix), line in zip(slots, lines, strict=True):
            line = str(line).strip()
            if prefix == "•" and not line.startswith("•"):
                line = "• " + line
            if prefix == "CodeGen:" and not line.startswith("CodeGen:"):
                line = "CodeGen: " + line
            edits.append({"slide": slide, "shape": shape, "startswith": prefix,
                          "lines": [line]})
    return edits


def main(deck: str, bullets_path: str, out: str) -> None:
    bullets = yaml.safe_load(Path(bullets_path).read_text(encoding="utf-8")) or {}
    unknown = set(bullets) - set(SLOTS)
    if unknown:
        raise SystemExit(f"unknown key(s): {sorted(unknown)} - expected {sorted(SLOTS)}")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "edits.json"
        path.write_text(json.dumps(edits_for(bullets), ensure_ascii=False), encoding="utf-8")
        swap(deck, str(path), out)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])

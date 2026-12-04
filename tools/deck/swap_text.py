"""Swap the text of named shapes in an existing deck, keeping each shape's formatting.

    python tools/deck/swap_text.py <in.pptx> <edits.json> <out.pptx>

edits.json is a list of {"slide": <1-based>, "shape": "<shape name>",
"startswith": "<current text prefix>", "lines": ["para 1", ...]}. "startswith"
picks the one shape when a slide has two with the same name (PowerPoint repeats
names) and guards against editing a shape someone already changed: no match, or
two, stops the script before anything is written. Each paragraph keeps its first
run's formatting; a two-run "Label:  text" paragraph keeps the label run (bold
labels). Extra source paragraphs are removed. Keep the edits file in /tmp when its
text is client-facing; this script holds no deck text. Check the fit with
tools/deck/mock_render.py (one-slide decks) or by length against the old text.
Used for the weekly status report's CodeGen panels (2026-12-04).
"""
from __future__ import annotations

import json
import sys

from pptx import Presentation


def set_lines(shape, lines: list[str]) -> None:
    paras = list(shape.text_frame.paragraphs)
    if len(paras) < len(lines):
        raise SystemExit(f"{shape.name}: {len(lines)} lines for {len(paras)} paragraphs")
    for para, text in zip(paras, lines, strict=False):
        runs = para.runs
        if not runs:
            raise SystemExit(f"{shape.name}: a paragraph with no run to format from")
        if len(runs) == 2 and ":  " in text and runs[0].text.strip().endswith(":"):
            label, rest = text.split(":  ", 1)
            runs[0].text, runs[1].text = label + ":  ", rest
            continue
        runs[0].text = text
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
    for para in paras[len(lines):]:
        para._p.getparent().remove(para._p)


def main(src: str, edits_path: str, out: str) -> None:
    prs = Presentation(src)
    slides = list(prs.slides)
    with open(edits_path, encoding="utf-8") as fh:
        edits = json.load(fh)
    for e in edits:
        hits = [sh for sh in slides[e["slide"] - 1].shapes
                if sh.name == e["shape"] and sh.has_text_frame
                and sh.text_frame.text.startswith(e.get("startswith", ""))]
        if len(hits) != 1:
            raise SystemExit(
                f"slide {e['slide']} {e['shape']!r}: {len(hits)} matches, nothing written")
        set_lines(hits[0], e["lines"])
        print(f"slide {e['slide']} {e['shape']}: {sum(map(len, e['lines']))} chars")
    prs.save(out)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])

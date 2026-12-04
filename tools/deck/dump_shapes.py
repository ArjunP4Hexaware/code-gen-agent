"""Print a deck's slides as shapes (id, name, type, box) and paragraphs (level, run sizes,
text) - to find the shape names tools/deck/swap_text.py edits. Deck text can be
client-facing: read it in the terminal, never commit the output.
usage: python tools/deck/dump_shapes.py <deck.pptx> <slide numbers, e.g. 4,6>
"""
import sys

from pptx import Presentation


def walk(shapes, indent=""):
    for sh in shapes:
        print(f"{indent}-- {sh.shape_id} {sh.name!r} {sh.shape_type} "
              f"{sh.left} {sh.top} {sh.width} {sh.height}")
        if sh.shape_type == 6:  # a group
            walk(sh.shapes, indent + "  ")
        if sh.has_text_frame:
            for para in sh.text_frame.paragraphs:
                sizes = [r.font.size.pt if r.font.size else None for r in para.runs]
                print(f"{indent}   P[{para.level}]{sizes}: {para.text!r}")
        if getattr(sh, "has_table", False) and sh.has_table:
            for r, row in enumerate(sh.table.rows):
                print(f"{indent}   ROW {r} {[c.text for c in row.cells]}")


def main(path: str, which: str) -> None:
    want = {int(x) for x in which.split(",")}
    for i, slide in enumerate(Presentation(path).slides, 1):
        if i in want:
            print("=== SLIDE", i, slide.slide_layout.name)
            walk(slide.shapes)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])

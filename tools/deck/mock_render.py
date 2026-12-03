"""Mock-render a one-slide PPTX to PNG and report text that does not fit its box.

No LibreOffice here (its apt debs crash headless), so this draws an approximation with
PIL: the background picture, shape fills / lines, and every text frame wrapped with
Carlito (Calibri-metric) at its run size. The fit report is the point: a line that
overflows its box width or a frame taller than its box is printed as OVERFLOW.

    python tools/deck/mock_render.py deck.pptx out.png --fonts <dir with Carlito-*.ttf>
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE

PX_PER_IN = 150
EMU_PER_IN = 914400


def px(emu: int) -> float:
    return emu / EMU_PER_IN * PX_PER_IN


def rgb(color) -> tuple | None:
    try:
        return tuple(bytes.fromhex(str(color.rgb)))
    except Exception:  # noqa: BLE001 - theme / no colour
        return None


def fill_of(shape):
    try:
        if shape.fill.type == 1:
            return rgb(shape.fill.fore_color)
    except Exception:  # noqa: BLE001
        pass
    return None


def line_of(shape):
    try:
        if shape.line.fill.type == 1:
            return rgb(shape.line.color)
    except Exception:  # noqa: BLE001
        pass
    return None


def wrap(draw, text: str, font, width: float) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        words, cur = para.split(" "), ""
        for w in words:
            trial = (cur + " " + w) if cur else w
            if draw.textlength(trial, font=font) <= width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def render(path: Path, out: Path, fonts: Path) -> int:
    prs = Presentation(str(path))
    W, H = int(px(prs.slide_width)), int(px(prs.slide_height))
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    problems = 0
    slide = prs.slides[0]
    for sh in slide.shapes:
        x, y, w, h = px(sh.left), px(sh.top), px(sh.width), px(sh.height)
        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
            pic = Image.open(io.BytesIO(sh.image.blob)).convert("RGBA").resize((max(1, int(w)), max(1, int(h))))
            img.paste(pic, (int(x), int(y)), pic)
            continue
        if sh.shape_type == MSO_SHAPE_TYPE.LINE:
            col = line_of(sh) or (150, 150, 150)
            x2, y2 = x + w, y + h
            if sh.begin_x > sh.end_x:
                x, x2 = x2, x
            if sh.begin_y > sh.end_y:
                y, y2 = y2, y
            d.line([(x, y), (x2, y2)], fill=col, width=2)
            continue
        f, ln = fill_of(sh), line_of(sh)
        if sh.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE and (f or ln):
            kind = sh.auto_shape_type
            if kind in (MSO_SHAPE.CHEVRON, MSO_SHAPE.PENTAGON):
                n = h * 0.35
                pts = [(x, y), (x + w - n, y), (x + w, y + h / 2), (x + w - n, y + h), (x, y + h)]
                if kind == MSO_SHAPE.CHEVRON:
                    pts.append((x + n, y + h / 2))
                d.polygon(pts, fill=f, outline=ln)
            else:
                d.rounded_rectangle([x, y, x + w, y + h], radius=min(w, h) * 0.12, fill=f, outline=ln, width=2)
        if not getattr(sh, "has_text_frame", False) or not sh.text_frame.text.strip():
            continue
        tf = sh.text_frame
        bp = tf._txBody.bodyPr
        lins = px(int(bp.get("lIns", 91440))) + px(int(bp.get("rIns", 91440)))
        avail = w - lins
        cy, blocks = 0.0, []
        for para in tf.paragraphs:
            text = "".join(r.text for r in para.runs)
            if not para.runs:
                continue
            r = para.runs[0]
            size = r.font.size.pt if r.font.size else 18
            bold = bool(r.font.bold)
            font = ImageFont.truetype(str(fonts / ("Carlito-Bold.ttf" if bold else "Carlito-Regular.ttf")), int(size / 72 * PX_PER_IN))
            lines = wrap(d, text, font, avail)
            lh = size / 72 * PX_PER_IN * 1.2
            col = rgb(r.font.color) if r.font.color and r.font.color.type else (0, 0, 0)
            blocks.append((lines, font, lh, col, para.alignment))
            cy += lh * len(lines)
            for line in lines:
                if d.textlength(line, font=font) > avail + 1:
                    print(f"OVERFLOW width  {sh.name}: {line!r}")
                    problems += 1
        if cy > h + 2:
            print(f"OVERFLOW height {sh.name}: {cy:.0f}px text in {h:.0f}px box ({len(sum((b[0] for b in blocks), []))} lines)")
            problems += 1
        anchor = bp.get("anchor", "t")
        ty = y + (h - cy) / 2 if anchor == "ctr" else y
        for lines, font, lh, col, align in blocks:
            for line in lines:
                tw = d.textlength(line, font=font)
                tx = x + lins / 2
                if align is not None and int(align) == 2:
                    tx = x + (w - tw) / 2
                elif align is not None and int(align) == 3:
                    tx = x + w - lins / 2 - tw
                d.text((tx, ty), line, font=font, fill=col)
                ty += lh
    img.save(out)
    print(f"{path.name}: {problems} fit problem(s) -> {out}")
    return problems


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx", type=Path)
    ap.add_argument("png", type=Path)
    ap.add_argument("--fonts", type=Path, required=True)
    a = ap.parse_args()
    sys.exit(1 if render(a.pptx, a.png, a.fonts) else 0)

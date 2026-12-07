"""post239 (2026-12-07): does ``extent.load_document`` (the dead rows cut from the XML
before openpyxl reads it) give EXACTLY what a plain ``load_workbook`` + trim gives? Every
.xlsx under the given folders, compared sheet by sheet: cells (value, style), max_row /
max_column, merges, row / column dimensions, the trim report. Counts and indices only -
no file, sheet or cell text.

    .venv/bin/python -I tools/check/load_equivalence.py /tmp/t/pairs/pairs [more dirs]
"""
import sys
import time
from io import BytesIO
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from openpyxl import load_workbook  # noqa: E402

from codegen.layout import extent  # noqa: E402

STOP = 200          # config extractor.used_range_empty_rows


def snapshot(wb):
    out = []
    for ws in wb.worksheets:
        cells = sorted((k, c.value, c.font.b, c.font.color and c.font.color.rgb,
                        c.fill.fgColor.rgb, c.number_format, c.border.left.style,
                        c.alignment.wrap_text)
                       for k, c in ws._cells.items())
        rows = sorted((r, d.height, d.hidden) for r, d in ws.row_dimensions.items())
        cols = sorted((k, d.width, d.hidden) for k, d in ws.column_dimensions.items())
        out.append((ws.title, ws.max_row, ws.max_column, cells, rows, cols,
                    sorted(str(m) for m in ws.merged_cells.ranges)))
    return out, sorted(wb.trim_report.sheets.items())


files = sorted(p for d in sys.argv[1:] for p in Path(d).rglob("*.xlsx")
               if not p.name.startswith("~$"))
same = differ = cut = 0
t_old = t_new = 0.0
for i, path in enumerate(files, 1):
    data = path.read_bytes()
    t = time.time()
    plain = load_workbook(BytesIO(data), data_only=True)
    plain.trim_report = extent.trim_workbook(plain, STOP)
    t_old += time.time() - t
    extent._document_cache.clear()
    t = time.time()
    new = extent.load_document(path, STOP)
    t_new += time.time() - t
    cut += extent.without_dead_rows(data, STOP) != data
    if snapshot(plain) == snapshot(new):
        same += 1
    else:
        differ += 1
        print(f"file [{i}]: DIFFERS")
print(f"files: {len(files)}; identical: {same}; differ: {differ}; XML cut in: {cut}; "
      f"load {t_old:.1f} s -> {t_new:.1f} s")
sys.exit(1 if differ else 0)

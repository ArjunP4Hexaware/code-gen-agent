"""Meaning-preserving edits of a pair's STTM / FRD (robustness check, 2026-11-30).

usage: mutate.py <repo> <src pairs dir> <dst pairs dir> <mutation>   (run.sh drives it)
Copies every pair folder; edits only the STTM (.xlsx starting 'sttm') or the FRD (.docx).
Label / header cells = cells whose normalized text is in the reader's own config
vocabulary. Prints counts only.
"""
import io
import re
import shutil
import sys
import zipfile
from pathlib import Path

import openpyxl
import yaml
from openpyxl.worksheet.cell_range import CellRange

repo, src, dst, mutation = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]

SKIP_KEY = re.compile(r"values|words|markers|tokens|separators|phrases|formats|single_line|"
                      r"audit|pattern|regex|prefix|min_|_row|scan|lob_tokens|equivalence|"
                      r"synonyms_values|blank|yes|no_", re.I)


def norm(text):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(text).lower()).split())


def collect(node, out, key=""):
    if isinstance(node, dict):
        for k, v in node.items():
            if not SKIP_KEY.search(str(k)):
                collect(v, out, str(k))
    elif isinstance(node, list):
        for v in node:
            collect(v, out, key)
    elif isinstance(node, str) and re.search(r"[A-Za-z]{2}", node) and len(node) <= 60:
        out.add(norm(node))


def collect_values(node, out, skipped=False):
    """Every string under a value-list key (yes / no / blank words, markers ...)."""
    if isinstance(node, dict):
        for k, v in node.items():
            collect_values(v, out, skipped or bool(SKIP_KEY.search(str(k))))
    elif isinstance(node, list):
        for v in node:
            collect_values(v, out, skipped)
    elif isinstance(node, str) and skipped:
        out.add(norm(node))


VOCAB, VALUES = set(), set()
for f in (repo / "config/config.yaml", repo / "config/overlays/acfc_env.yaml"):
    data = yaml.safe_load(f.read_text())
    collect(data.get("extractor", {}), VOCAB)
    collect_values(data.get("extractor", {}), VALUES)
VOCAB -= VALUES     # a word that is also a VALUE (e.g. 'mandatory' as a yes word) is never edited
VOCAB.discard("")


def is_label(text):
    return isinstance(text, str) and norm(text) in VOCAB


# ------------------------------------------------------------------ STTM edits
def shift_merges(ws, rows=0, cols=0):
    merged = [CellRange(str(r)) for r in ws.merged_cells.ranges]
    for r in merged:
        ws.unmerge_cells(str(r))
    return merged


def remerge(ws, merged, rows=0, cols=0):
    for r in merged:
        r.shift(col_shift=cols, row_shift=rows)
        ws.merge_cells(str(r))


def header_case(wb):
    n = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if is_label(c.value):
                    c.value = c.value.strip().upper().replace(" ", "_") + ":"
                    n += 1
    return n


def rows_on_top(wb, count=3, title=None):
    for ws in wb.worksheets:
        merged = shift_merges(ws)
        ws.insert_rows(1, count)
        remerge(ws, merged, rows=count)
        if title:
            ws.cell(row=1, column=1, value=title)
    return len(wb.worksheets)


def col_on_left(wb):
    for ws in wb.worksheets:
        merged = shift_merges(ws)
        ws.insert_cols(1, 1)
        remerge(ws, merged, cols=1)
    return len(wb.worksheets)


def blank_sheet_first(wb):
    ws = wb.create_sheet("Notes", 0)
    ws["A1"] = "Notes"
    return 1


def notes_column(wb):
    n = 0
    for ws in wb.worksheets:
        last = ws.max_column
        for row in ws.iter_rows():
            labels = sum(1 for c in row if is_label(c.value))
            if labels >= 3:
                ws.cell(row=row[0].row, column=last + 1, value="Notes")
                n += 1
    return n


STTM_EDITS = {
    "s_resave": lambda wb: 0,
    "s_header_case": header_case,
    "s_rows_on_top": rows_on_top,
    "s_title_row": lambda wb: rows_on_top(wb, 1, "Source to Target Mapping"),
    "s_col_on_left": col_on_left,
    "s_blank_sheet_first": blank_sheet_first,
    "s_notes_column": notes_column,
}

# ------------------------------------------------------------------ FRD edits
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TC = re.compile(r"<w:tc\b.*?</w:tc>", re.S)
T = re.compile(r"(<w:t(?:\s[^>]*)?>)(.*?)(</w:t>)", re.S)


def unxml(s):
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def xml(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def edit_label_cells(doc, fn):
    count = [0]

    def one(m):
        cell = m.group(0)
        texts = T.findall(cell)
        full = "".join(unxml(t[1]) for t in texts)
        if not texts or not is_label(full.strip()):
            return cell
        count[0] += 1
        new = fn(full.strip())
        seen = [False]

        def put(tm):
            if not seen[0]:
                seen[0] = True
                return f'<w:t xml:space="preserve">{xml(new)}</w:t>'
            return f"{tm.group(1)}{tm.group(3)}"
        return T.sub(put, cell)

    return TC.sub(one, doc), count[0]


def title_on_top(doc):
    para = ('<w:p><w:r><w:t>Functional Requirements Document</w:t></w:r></w:p>'
            '<w:p/>')
    new, n = re.subn(r"(<w:body\b[^>]*>)", r"\1" + para, doc, count=1)
    return new, n


FRD_EDITS = {
    "f_resave": lambda d: (d, 0),
    "f_label_case_colon": lambda d: edit_label_cells(d, lambda t: t.upper() + ":"),
    "f_nbsp": lambda d: edit_label_cells(d, lambda t: t.replace(" ", "\u00a0")),
    "f_title_on_top": title_on_top,
}


def edit_docx(path, fn):
    data = path.read_bytes()
    zin = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    hits = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if item.filename == "word/document.xml":
                text, hits = fn(raw.decode("utf-8"))
                raw = text.encode("utf-8")
            zout.writestr(item, raw)
    path.write_bytes(out.getvalue())
    return hits


SI = re.compile(r"<si>.*?</si>", re.S)
XT = re.compile(r"(<t(?:\s[^>]*)?>)(.*?)(</t>)", re.S)


ROW = re.compile(r"<row\b[^>]*>(.*?)</row>", re.S)
CELL = re.compile(r"<c\b([^>]*)>(.*?)</c>", re.S)
VAL = re.compile(r"<v>(\d+)</v>")


def label_only_strings(zin, strings):
    """Shared-string indexes whose EVERY use is a label position: a header row (3+ label
    strings) or the first filled cell of its row (a metadata label). A shared string is
    shared by every cell holding that text, so editing one that is also a VALUE somewhere
    (a segment name "Header", a field name "Record Type", an audit column "LOB") moves
    values - the 2026-12-01 classification of item (d): every header-edit difference on
    pairs 01 / 05 / 11 / 13 and pair_12's GATE_FAIL were such value cells."""
    uses, ok = {}, {}
    for name in zin.namelist():
        if not (name.startswith("xl/worksheets/") and name.endswith(".xml")):
            continue
        for row in ROW.findall(zin.read(name).decode("utf-8", errors="replace")):
            cells = []
            for attrs, body in CELL.findall(row):
                v = VAL.search(body)
                filled = bool(v) or "<is>" in body or "<f" in body
                index = int(v.group(1)) if v and 't="s"' in attrs else None
                if filled:
                    cells.append(index)
            labels = sum(1 for i in cells if i is not None and i < len(strings)
                         and is_label(strings[i]))
            for position, index in enumerate(cells):
                if index is None:
                    continue
                uses[index] = True
                fine = labels >= 3 or position == 0
                ok[index] = ok.get(index, True) and fine
    return {i for i in uses if ok.get(i)}


def edit_xlsx_strings(path, fn):
    """Label edits in the shared-strings table only (fast, nothing else re-saved), and only
    on strings used solely as labels (label_only_strings)."""
    data = path.read_bytes()
    zin = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    hits = [0]
    if "xl/sharedStrings.xml" not in zin.namelist():
        path.write_bytes(data)
        return 0
    table = zin.read("xl/sharedStrings.xml").decode("utf-8")
    strings = ["".join(unxml(t[1]) for t in XT.findall(si)).strip() for si in SI.findall(table)]
    allowed = label_only_strings(zin, strings)
    counter = iter(range(len(strings)))

    def one(m):
        si, index = m.group(0), next(counter)
        full = strings[index]
        if index not in allowed or not is_label(full):
            return si
        hits[0] += 1
        return f'<si><t xml:space="preserve">{xml(fn(full))}</t></si>'

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if item.filename == "xl/sharedStrings.xml":
                raw = SI.sub(one, table).encode("utf-8")
            zout.writestr(item, raw)
    path.write_bytes(out.getvalue())
    return hits[0]


STRING_EDITS = {"s_header_case": lambda t: t.upper().replace(" ", "_") + ":"}
MAX_OPENPYXL_BYTES = 2_000_000

if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(src, dst)
total = files = skipped = 0
for pair in sorted(p for p in dst.iterdir() if p.is_dir()):
    for f in sorted(pair.iterdir()):
        low = f.name.lower()
        if mutation in STTM_EDITS and f.suffix.lower() == ".xlsx" and low.startswith("sttm"):
            if mutation in STRING_EDITS:
                total += edit_xlsx_strings(f, STRING_EDITS[mutation])
            elif f.stat().st_size > MAX_OPENPYXL_BYTES:
                skipped += 1
                (pair / ".rob_skipped").write_text("too large for openpyxl\n")
                continue
            else:
                wb = openpyxl.load_workbook(f)
                total += STTM_EDITS[mutation](wb) or 0
                wb.save(f)
            files += 1
        elif mutation in FRD_EDITS and f.suffix.lower() == ".docx":
            total += edit_docx(f, FRD_EDITS[mutation])
            files += 1
print(f"{mutation}: {files} files edited, {total} edits, {skipped} skipped (size); "
      f"vocabulary {len(VOCAB)} labels")

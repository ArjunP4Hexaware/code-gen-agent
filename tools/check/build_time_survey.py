"""Build the data engineers' time survey: how long the workflow takes without the agent
and with it, one tab per respondent plus a Summary tab that adds them up.

    .venv/bin/python tools/check/build_time_survey.py OUT.xlsx "Name 1" "Name 2" ...

The text is in Soham's voice ("I"). The respondents' names appear only as tab names and
on the Summary rows, so they can be stripped before figures move into a shared sheet
(AGENTS.md: shared text never says whose estimate a figure was). No client values.
"""

from __future__ import annotations

import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

STEPS = [
    ("Read and understand the FRD and STTM",
     "Go through the documents and work out the tables, columns and load rules"),
    ("Clarify questions with the BSA",
     "Emails, calls and waiting time to settle what the documents leave unclear"),
    ("Write the DDL",
     "CREATE TABLE statements for every layer the feed needs"),
    ("Fill in the IIG metadata workbook",
     "Every sheet and cell the framework needs for this feed"),
    ("Write the IIG insert SQL",
     "Turn the workbook into the SQL that loads the metadata"),
    ("Build the PySpark / Delta notebook",
     "Only if your feed needs one - leave blank if not"),
    ("Check and fix your own work",
     "Self-review, test runs, correcting mistakes"),
    ("Fix Code Review findings",
     "Rework after the review step"),
    ("Prepare for deployment",
     "Packaging, hand-over notes, anything before it goes live"),
    ("Other (please describe in Notes)", ""),
]

NAVY = "1F3864"
HEAD = PatternFill("solid", fgColor=NAVY)
INPUT = PatternFill("solid", fgColor="FFF2CC")
CALC = PatternFill("solid", fgColor="E2EFDA")
GREY = PatternFill("solid", fgColor="F2F2F2")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
WHITE_BOLD = Font(bold=True, color="FFFFFF")

FIRST = 9                       # first step row on a respondent tab
LAST = FIRST + len(STEPS) - 1
TOTAL = LAST + 1


def instructions(ws) -> None:
    ws.title = "How to fill in"
    ws.column_dimensions["A"].width = 100
    lines = [
        ("Time with and without the CodeGen agent", Font(bold=True, size=14, color=NAVY)),
        ("", None),
        ("I'd like to understand how long the data engineering work for one feed takes "
         "today, and how long it takes when you use the CodeGen agent. Please fill in "
         "your own tab (it has your name on it). It should take about 10 minutes.", None),
        ("", None),
        ("1. At the top of your tab, describe the feed you are thinking of (one you have "
         "done both ways if you can, or a typical one).", None),
        ("2. For each step, enter the hours it takes WITHOUT the agent and WITH the "
         "agent, for that one feed. Decimals are fine (0.5 = 30 minutes).", None),
        ("3. Count waiting time too (for example waiting on the BSA), and say so in "
         "Notes.", None),
        ("4. If a step is not part of your work, leave both hours blank. If the agent "
         "removes a step completely, enter 0 in the With the agent column.", None),
        ("5. Use Notes for anything the numbers miss: what got faster, what got slower, "
         "what you still do by hand.", None),
        ("", None),
        ("Yellow cells are yours to fill in. Green cells calculate themselves.", None),
        ("Rough estimates are fine - I'd rather have an honest guess than nothing.", None),
    ]
    for i, (text, font) in enumerate(lines, start=1):
        c = ws.cell(row=i, column=1, value=text)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if font:
            c.font = font


def respondent(wb, name: str) -> None:
    ws = wb.create_sheet(name[:31])
    widths = {"A": 38, "B": 52, "C": 16, "D": 16, "E": 14, "F": 12, "G": 50}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    ws["A1"] = f"{name} - time per feed, without and with the agent"
    ws["A1"].font = Font(bold=True, size=13, color=NAVY)
    about = [
        ("Feed / document pair you are thinking of", ""),
        ("Number of tables in that feed", ""),
        ("How complex was it? (Simple / Medium / Complex)", ""),
        ("Have you run this feed through the agent? (Yes / No)", ""),
        ("Roughly how many feeds do you do in a month?", ""),
    ]
    for i, (label, _) in enumerate(about, start=2):
        ws.cell(row=i, column=1, value=label).font = Font(bold=True)
        cell = ws.cell(row=i, column=2)
        cell.fill, cell.border = INPUT, BOX
    complexity = DataValidation(type="list", formula1='"Simple,Medium,Complex"',
                                allow_blank=True)
    yes_no = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    count = DataValidation(type="whole", operator="greaterThanOrEqual", formula1="0",
                           allow_blank=True, error="Please enter a whole number.")
    hours = DataValidation(type="decimal", operator="between", formula1="0",
                           formula2="1000", allow_blank=True,
                           error="Please enter hours as a number, e.g. 1.5")
    for dv in (complexity, yes_no, count, hours):
        ws.add_data_validation(dv)
    complexity.add("B4")
    yes_no.add("B5")
    count.add("B3")
    count.add("B6")

    header = ["Step", "What it covers", "Hours WITHOUT the agent",
              "Hours WITH the agent", "Hours saved", "% saved", "Notes"]
    for c, text in enumerate(header, start=1):
        cell = ws.cell(row=FIRST - 1, column=c, value=text)
        cell.fill, cell.font, cell.border = HEAD, WHITE_BOLD, BOX
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[FIRST - 1].height = 32

    for r, (step, what) in enumerate(STEPS, start=FIRST):
        ws.cell(row=r, column=1, value=step).font = Font(bold=True)
        ws.cell(row=r, column=2, value=what)
        ws.cell(row=r, column=5, value=f'=IF(AND(C{r}<>"",D{r}<>""),C{r}-D{r},"")')
        ws.cell(row=r, column=6,
                value=f'=IF(AND(C{r}<>"",D{r}<>"",C{r}>0),(C{r}-D{r})/C{r},"")')
        for c in range(1, 8):
            cell = ws.cell(row=r, column=c)
            cell.border, cell.alignment = BOX, WRAP
            if c in (3, 4, 7):
                cell.fill = INPUT
            elif c in (5, 6):
                cell.fill = CALC
        ws.cell(row=r, column=3).number_format = "0.0"
        ws.cell(row=r, column=4).number_format = "0.0"
        ws.cell(row=r, column=5).number_format = "0.0"
        ws.cell(row=r, column=6).number_format = "0%"
        hours.add(f"C{r}")
        hours.add(f"D{r}")

    ws.cell(row=TOTAL, column=1, value="Total for the feed").font = Font(bold=True)
    ws.cell(row=TOTAL, column=3, value=f"=SUM(C{FIRST}:C{LAST})")
    ws.cell(row=TOTAL, column=4, value=f"=SUM(D{FIRST}:D{LAST})")
    ws.cell(row=TOTAL, column=5, value=f"=SUMPRODUCT((C{FIRST}:C{LAST}<>\"\")*"
                                       f"(D{FIRST}:D{LAST}<>\"\")*(C{FIRST}:C{LAST}-"
                                       f"D{FIRST}:D{LAST}))")
    ws.cell(row=TOTAL, column=6,
            value=f'=IF(SUMPRODUCT((C{FIRST}:C{LAST}<>"")*(D{FIRST}:D{LAST}<>"")*'
                  f'C{FIRST}:C{LAST})>0,E{TOTAL}/SUMPRODUCT((C{FIRST}:C{LAST}<>"")*'
                  f'(D{FIRST}:D{LAST}<>"")*C{FIRST}:C{LAST}),"")')
    for c in range(1, 8):
        cell = ws.cell(row=TOTAL, column=c)
        cell.border, cell.fill = BOX, GREY
        cell.font = Font(bold=True)
    for c, fmt in ((3, "0.0"), (4, "0.0"), (5, "0.0"), (6, "0%")):
        ws.cell(row=TOTAL, column=c).number_format = fmt

    ws.cell(row=TOTAL + 2, column=1,
            value="Hours saved and % saved count only the steps where both columns are "
                  "filled in.").font = Font(italic=True, color="595959")
    ws.freeze_panes = f"C{FIRST}"


def summary(wb, names: list[str]) -> None:
    ws = wb.create_sheet("Summary", 1)
    for col, w in {"A": 24, "B": 18, "C": 18, "D": 14, "E": 12, "F": 18}.items():
        ws.column_dimensions[col].width = w
    ws["A1"] = "Summary (fills in from each tab - nothing to type here)"
    ws["A1"].font = Font(bold=True, size=13, color=NAVY)
    header = ["Respondent", "Hours WITHOUT the agent", "Hours WITH the agent",
              "Hours saved", "% saved", "Feeds per month"]
    for c, text in enumerate(header, start=1):
        cell = ws.cell(row=3, column=c, value=text)
        cell.fill, cell.font, cell.border = HEAD, WHITE_BOLD, BOX
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[3].height = 32
    for r, name in enumerate(names, start=4):
        tab = "'" + name[:31].replace("'", "''") + "'"
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=f'=IF({tab}!C{TOTAL}=0,"",{tab}!C{TOTAL})')
        ws.cell(row=r, column=3, value=f'=IF({tab}!C{TOTAL}=0,"",{tab}!D{TOTAL})')
        ws.cell(row=r, column=4, value=f'=IF({tab}!C{TOTAL}=0,"",{tab}!E{TOTAL})')
        ws.cell(row=r, column=5, value=f'=IF({tab}!F{TOTAL}="","",{tab}!F{TOTAL})')
        ws.cell(row=r, column=6, value=f'=IF({tab}!B6="","",{tab}!B6)')
        for c, fmt in ((2, "0.0"), (3, "0.0"), (4, "0.0"), (5, "0%")):
            ws.cell(row=r, column=c).number_format = fmt
        for c in range(1, 7):
            ws.cell(row=r, column=c).border = BOX
            if c > 1:
                ws.cell(row=r, column=c).fill = CALC
    last = 3 + len(names)
    avg = last + 1
    ws.cell(row=avg, column=1, value="Average").font = Font(bold=True)
    for c, letter in ((2, "B"), (3, "C"), (4, "D")):
        ws.cell(row=avg, column=c,
                value=f'=IFERROR(AVERAGE({letter}4:{letter}{last}),"")').number_format = "0.0"
    ws.cell(row=avg, column=5,
            value=f'=IFERROR(AVERAGE(E4:E{last}),"")').number_format = "0%"
    for c in range(1, 7):
        cell = ws.cell(row=avg, column=c)
        cell.border, cell.fill = BOX, GREY
        cell.font = Font(bold=True)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    out, names = argv[0], argv[1:]
    wb = Workbook()
    instructions(wb.active)
    for name in names:
        respondent(wb, name)
    summary(wb, names)
    wb.save(out)
    print(f"{out}: {len(names)} respondent tab(s) + Summary")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

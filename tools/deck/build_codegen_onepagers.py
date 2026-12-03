"""Build the CodeGen Agent's two one-slide decks from the STTM Agent's as templates.

    python tools/deck/build_codegen_onepagers.py <STTM_Agent_Architecture_One_Slide.pptx> \
        <STTM_Agent_External_Connections.pptx> <out_dir>

The STTM Agent's slides (its owner's Workspace, presentations/sttm_agent/) carry the
program's look: the ACFC background, logo, footer, colours and fonts. This script keeps
every shape's position and formatting and swaps the text shape by shape (by the shape's
name in the source), so the two agents' slides read as one family. Moved / added /
removed shapes are listed in code below. Check the fit with tools/deck/mock_render.py
(no LibreOffice in this container): copy is short on purpose - shorten text, never grow
boxes. Content as of the date in CONN_SUBTITLE; update it from docs/RESTART.md.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor

GREEN, AMBER, GREY = "78A22F", "F8971D", "9AA5AE"
GREY_TEXT = "5A6875"


# ----------------------------------------------------------------- helpers
def shapes_by_name(slide) -> dict:
    return {sh.name: sh for sh in slide.shapes}


def set_text(shape, *lines: str) -> None:
    """Replace a text frame's text, keeping the first run's formatting per paragraph."""
    tf = shape.text_frame
    paras = list(tf.paragraphs)
    while len(paras) < len(lines):  # clone the last paragraph
        new = copy.deepcopy(paras[-1]._p)
        paras[-1]._p.addnext(new)
        paras = list(tf.paragraphs)
    for p, text in zip(paras, lines):
        runs = p.runs
        runs[0].text = text
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
    for p in paras[len(lines):]:
        p._p.getparent().remove(p._p)


def recolor_text(shape, hex_rgb: str) -> None:
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            r.font.color.rgb = RGBColor.from_string(hex_rgb)


def fill(shape, hex_rgb: str) -> None:
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(hex_rgb)


def remove(shape) -> None:
    shape._element.getparent().remove(shape._element)


def clone_onto(slide, shape, dx: int = 0, dy: int = 0):
    el = copy.deepcopy(shape._element)
    slide.shapes._spTree.append(el)
    new = slide.shapes[-1]
    new.left, new.top = shape.left + dx, shape.top + dy
    return new


def recenter(tag, label, width: int) -> None:
    """Resize a tag (pill + its label box) about its centre."""
    centre = tag.left + tag.width // 2
    for s in (tag, label):
        s.width = width
        s.left = centre - width // 2


TAG_W = {"RULES": 457200, "AI": 292608, "RULES + AI": 676656}


# ------------------------------------------------------- architecture slide
def build_architecture(src: Path, out: Path) -> None:
    prs = Presentation(str(src))
    slide = prs.slides[0]
    s = shapes_by_name(slide)

    def t(n: int, *lines: str) -> None:
        set_text(s[f"TextBox {n}"], *lines)

    def tag(rect_n: int, text_n: int, kind: str) -> None:
        recenter(s[f"Rounded Rectangle {rect_n}"], s[f"TextBox {text_n}"], TAG_W[kind])
        fill(s[f"Rounded Rectangle {rect_n}"], "0093D0" if kind == "AI" else GREEN)
        t(text_n, kind)

    t(2, "CodeGen Agent architecture  |  On one page")
    t(5, "An approved FRD + STTM in, framework-ready DDL and IIG out: every value traced, and a data engineer reviews it")
    t(6, "Read left to right. The loop at the bottom is how earlier runs make later ones faster. Nothing is created or run in Databricks.")

    # inputs (left)
    t(13, "A DATA ENGINEER GIVES")
    t(16, "FRD (.docx)"); t(17, "The approved FRD: feed, file, load rules")
    t(21, "STTM (.xlsx)"); t(22, "The approved mapping, from the STTM Agent")
    t(26, "Vendor data dictionary"); t(27, "Optional: fixed-width file layouts")
    t(31, "Environment"); t(32, "D1, A2 or PR: containers, catalogs")
    t(35, "It reads, read-only"); t(36, "Workspace folders; the state volume's profiles and word lists")

    # the agent (middle)
    t(39, "CodeGen Agent")
    s["TextBox 40"].left += 320040
    t(40, "a Databricks App: codegen-agent")
    steps = [(42, "1  Choose", 43, 44, "RULES"), (46, "2  Read", 47, 48, "RULES + AI"),
             (50, "3  Answer", 51, 52, "RULES + AI"), (54, "4  Generate", 55, 56, "RULES"),
             (58, "5  Review", 59, 60, "RULES")]
    for text_n, label, rect_n, tag_n, kind in steps:
        t(text_n, label)
        tag(rect_n, tag_n, kind)
    gate = s["Rounded Rectangle 61"]
    recenter(gate, s["TextBox 62"], 1371600)
    t(62, "Data engineer review")
    t(64, "CORE PIPELINE  (steps 2 and 4)")
    t(66, "Read"); t(69, "FRD and STTM by code; a model maps a new layout: labels, never data rows")
    tag(67, 68, "RULES + AI")
    t(71, "Resolve"); t(74, "Joins the FRD and the STTM; each value cited, each gap a question")
    t(77, "Render"); t(80, "Fixed templates: DDL, test cases, IIG. Same inputs, same bytes")
    # The model calls (2026-12-03): the core cards shortened so the model box can list
    # every call kind; the run-folder box, connectors and arrows follow.
    card_h = 676656
    for n in (65, 70, 76):
        s[f"Rounded Rectangle {n}"].height = card_h
    card_top = s["Rounded Rectangle 65"].top
    mid = card_top + card_h // 2
    for n in (75, 81, 113):
        s[f"Connector {n}"].top = mid
    box_top = card_top + card_h + 91440
    box_bottom = s["Rounded Rectangle 82"].top + s["Rounded Rectangle 82"].height
    for n in (85, 86):
        s[f"Connector {n}"].top = card_top + card_h
        s[f"Connector {n}"].height = box_top - (card_top + card_h)
    for box, head, body in ((82, 83, 84), (87, 88, 89)):
        s[f"Rounded Rectangle {box}"].top = box_top
        s[f"Rounded Rectangle {box}"].height = box_bottom - box_top
        s[f"TextBox {head}"].top = box_top + 36576
        s[f"TextBox {body}"].top = box_top + 265176
        s[f"TextBox {body}"].height = box_bottom - box_top - 265176 - 36576
    t(83, "Model calls (Claude Opus 5.5): 0 on a known pair, 1 to 3 on a new one")
    t(84, "Layout (step 2): 0-1 per STTM, FRD and VDD; labels in, positions out; cached",
          "Cell locate (step 2): 0-1 per FRD cell the reader refused; a line number; cached",
          "Advice (step 3): 1 per click, only when the data engineer asks for it",
          "Rule review (Layer 2): off. Code checks every answer; no model text reaches a file")
    t(88, "Each run's folder"); t(89, "Inputs, answers, files, LOG.md. Never Unity Catalog")

    # outputs (right)
    t(90, "WHAT IT WRITES  (per feed)")
    t(93, "Source  landing file")
    t(95, "STG  Stage table")
    t(97, "STD  Standard table")
    for n in (103, 107, 108):  # the STD -> EDH / BSL fan: the boxes below are files, not layers
        remove(s[f"Connector {n}"])
    t(101, "DDL"); t(102, "+ its test cases")
    t(105, "IIG"); t(106, "+ the review copy")
    t(109, "The DDL creates both tables; the IIG drives the loads")
    t(111, "Open items")
    t(112, "Every value no document states: blank and flagged")

    # kinds of run (bottom left)
    t(114, "KINDS OF RUN")
    t(116, "Framework run: DDL, test cases, IIG (the default)")
    t(118, "Notebook run: adds a PySpark + Delta notebook")
    t(120, "Many tables or a segmented file: one feed each")
    t(122, "A re-run with the answers filled in")

    # learning loop (bottom)
    t(126, "Learned conventions")
    t(127, "Learned from production IIGs and proven on pairs they were not learned from; never copied as values")
    t(130, "Cached layouts")
    t(131, "A document's layout, once mapped, is reused: no model call the next time")
    t(134, "Learned labels")
    t(135, "A label a run could not read is proposed; approved once, every later run reads it")
    t(141, "guide later runs")
    t(142, "reused")
    prs.save(str(out))


# --------------------------------------------------------- connections slide
CONN_SUBTITLE = ("As of 3 Dec 2026.  Left: what the agent reads. Middle: the Databricks services it runs on. "
                 "Right: where its files go. Each card says what it still needs; the stripe is its status (key at the bottom).")


def card(s, stripe_n: int, title_n: int, desc_n: int, need_n: int | None,
         status: str, title: str, desc: str, need: str | None = None) -> None:
    fill(s[f"Rounded Rectangle {stripe_n}"], {"green": GREEN, "amber": AMBER, "grey": GREY}[status])
    set_text(s[f"TextBox {title_n}"], title)
    set_text(s[f"TextBox {desc_n}"], desc)
    if need_n is not None:
        set_text(s[f"TextBox {need_n}"], need)
        recolor_text(s[f"TextBox {need_n}"], {"green": GREEN, "amber": AMBER, "grey": GREY_TEXT}[status])


def build_connections(src: Path, out: Path) -> None:
    prs = Presentation(str(src))
    slide = prs.slides[0]
    s = shapes_by_name(slide)
    set_text(s["TextBox 2"], "CodeGen Agent  |  External connections")
    set_text(s["TextBox 5"], "The agent reads an approved FRD + STTM read-only, writes only its own folders, and hands the DDL and IIG on")
    set_text(s["TextBox 6"], CONN_SUBTITLE)

    # READS
    card(s, 9, 10, 11, 12, "green", "FRD, STTM and VDD in Workspace folders",
         "The approved pairs folder and the App's own uploads, listed and downloaded through the Workspace API.",
         "Has  Can Read on the pairs folder and Can Manage on its inputs folder, granted to the App's service principal")
    card(s, 15, 16, 17, 18, "amber", "State volume d1_dlk.codegen.state",
         "Environment profiles (D1, A2, PR), the ACFC overlay and the leak-gate word list, copied before each run.",
         "Needs  USE CATALOG, USE SCHEMA and READ VOLUME on it; until then the App reads a Workspace copy")
    card(s, 21, 22, 23, 24, "amber", "SharePoint documents",
         "FRDs and STTMs picked from a document library through Microsoft Graph, then run like an upload.",
         "Needs  An Entra ID app registration with Graph read access (Graph refuses the App today)")
    card(s, 27, 28, 29, 30, "amber", "Unity Catalog volumes",
         "FRDs and STTMs listed and fetched from named volumes (Files API). Off in ACFC: no volume is named yet.",
         "Needs  ACFC names the volumes; READ VOLUME on them for the App's service principal")
    card(s, 33, 34, 35, 36, "grey", "Approved STTMs from the STTM Agent",
         "The STTM Agent's approved STTM and its FRD handed straight over. Today the data engineer brings both files.",
         "Needs  CodeGen checks the STTM Agent's layout (template v1.6); then the hand-off is built")

    # RUNS ON
    set_text(s["TextBox 39"], "CodeGen Agent")
    set_text(s["TextBox 40"], "Databricks Apps codegen-agent and codegen-agent-staging, each its own service principal")
    card(s, 43, 44, 45, None, "green", "Model Serving: Claude Opus 5.5",
         "Maps a new document's layout: labels in, positions out. Never a data row")
    card(s, 47, 48, 49, None, "green", "Workspace folders",
         "codegen/inputs, state and outputs: uploads, runs and files (Workspace API)")
    card(s, 51, 52, 53, None, "green", "Databricks Apps sign-in (OAuth)",
         "Works; the data engineers test on the staging App")
    card(s, 55, 56, 57, None, "grey", "SQL warehouse: EXPLAIN only",
         "Built to dry-check a DDL, not used. Running DDL tests from the App waits on a decision")

    # HANDS OFF TO: four cards (one more than the template), the ground rules shortened below them
    card(s, 60, 61, 62, 63, "green", "Download from the App",
         "Per feed: the DDL, its test cases, the IIG and its review copy. The data engineer takes them to deployment.",
         "Has  Works today; the CI/CD pipeline applies the DDL after approval")
    card(s, 66, 67, 68, 69, "amber", "SharePoint publishing",
         "A feed's reviewed files uploaded, on confirm, to the folder the data engineer picks (Microsoft Graph).",
         "Needs  The same app registration, with write access to that folder")
    card(s, 72, 73, 74, 75, "grey", "Code Review agent",
         "Reviews the generated code. The notebook template is checked against its rules; no automatic hand-off.",
         "Needs  A hand-off agreed with the Code Review agent's owner")
    step = s["Rounded Rectangle 71"].top - s["Rounded Rectangle 65"].top  # card pitch
    new = {name: clone_onto(slide, s[name], dy=step) for name in
           ("Rounded Rectangle 71", "Rounded Rectangle 72", "TextBox 73", "TextBox 74", "TextBox 75")}
    set_text(new["TextBox 73"], "Workflow job file (DAB)")
    set_text(new["TextBox 74"], "A job file per feed for ACFC's ingestion bundle, for Workflow runs. Assessed, not built.")
    set_text(new["TextBox 75"], "Needs  ACFC confirms the bundle and the job naming; then it is built")
    conn = clone_onto(slide, s["Connector 76"])
    conn.height = (new["Rounded Rectangle 71"].top + new["Rounded Rectangle 71"].height // 2) - conn.top

    box = s["Rounded Rectangle 77"]
    box.top = new["Rounded Rectangle 71"].top + step
    box.height = s["Rounded Rectangle 32"].top + s["Rounded Rectangle 32"].height - box.top
    s["TextBox 78"].top = box.top + 64008
    rules = s["TextBox 79"]
    rules.top = box.top + 283464
    rules.height = box.height - 283464 - 45720
    set_text(rules,
             "Read-only: creates no tables, runs no jobs; EXPLAIN is its only SQL.",
             "The model sees layout labels, never data; no model text reaches a file.",
             "Grants go to each App's own service principal; /api/health probes them.")

    set_text(s["TextBox 86"], "Staging App on post232 since 2 Dec 2026; every release is re-checked on 17 real FRD + STTM pairs.")
    prs.save(str(out))


if __name__ == "__main__":
    arch_src, conn_src, out_dir = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    out_dir.mkdir(parents=True, exist_ok=True)
    build_architecture(arch_src, out_dir / "CodeGen_Agent_Architecture_One_Slide.pptx")
    build_connections(conn_src, out_dir / "CodeGen_Agent_External_Connections.pptx")
    print("written:", *sorted(p.name for p in out_dir.glob("CodeGen_*.pptx")))

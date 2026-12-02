"""Replay one pair's harness steps in-process (mock) and record every located() refusal and
every TemplateGapError with the raising code frame. Prints code locations + reason codes only.
AGENTS.md "Proving a fix": name a break's cause only after this names the raising frame.

usage: .venv-d1/bin/python -I tools/check/robustness/diag.py <pair dir> <state dir> <work dir>
"""
import contextlib
import inspect
import io
import os
import sys
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))
pair, state, work = map(Path, sys.argv[1:4])
os.chdir(REPO)
work.mkdir(parents=True, exist_ok=True)
overlay = work / "output_overlay.yaml"
overlay.write_text(f"output:\n  dir: {(work / 'out').as_posix()}\n  reports_dir: "
                   f"{(work / 'reports').as_posix()}\n")
os.environ.update({"CODEGEN_PROVIDER": "mock", "CODEGEN_STATE_DIR": str(state),
                   "CODEGEN_CONFIG_OVERLAYS": str(overlay), "PYTHONUTF8": "1",
                   "CODEGEN_NOTIFICATION_EMAILS": "syn.dl.prodsupport@synthetic.example"})
for v in ("CODEGEN_ENVIRONMENTS_DIR", "CODEGEN_STATE_OVERLAYS_DIR", "CODEGEN_SKIP_ENV_OVERLAY"):
    os.environ.pop(v, None)

import codegen.run_errors as re_mod  # noqa: E402
from codegen.emit import context as ctx  # noqa: E402

events = []


def frame_of(skip):
    for fr in inspect.stack()[skip:]:
        if "/src/codegen/" in fr.filename and "run_errors.py" not in fr.filename:
            return f"{fr.filename.split('/src/')[1]}::{fr.function}:{fr.lineno}"
    return "?"


orig = re_mod.located


def located(exc, coord, reason=None, **kw):
    events.append(("located", type(exc).__name__, reason, frame_of(2)))
    return orig(exc, coord, reason, **kw)


re_mod.located = located
for mod in list(sys.modules.values()):
    if getattr(mod, "__name__", "").startswith("codegen") and getattr(mod, "located", None) is orig:
        mod.located = located
orig_init = ctx.TemplateGapError.__init__


def gap_init(self, *a, **k):
    events.append(("gap", "TemplateGapError", None, frame_of(2)))
    orig_init(self, *a, **k)


ctx.TemplateGapError.__init__ = gap_init

# patch modules imported lazily later too: wrap at import time via sys.modules hook
import builtins  # noqa: E402

from container_harness import discover  # noqa: E402

import codegen.cli as cli  # noqa: E402

real_import = builtins.__import__


def hook(name, *a, **k):
    m = real_import(name, *a, **k)
    for mod in list(sys.modules.values()):
        if getattr(mod, "__name__", "").startswith("codegen") and \
                getattr(mod, "located", None) is orig:
            mod.located = located
    return m


builtins.__import__ = hook

docs = discover(pair, state)
answers = ["--answers", str(docs["answers"])] if docs["answers"] else []
frd_c = work / "frd.contract.json"
steps = [
    ("layout", ["layout", "--workbook", str(docs["sttm"]), "--frd", str(docs["frd"]),
                *(["--vdd", str(docs["vdd"])] if docs["vdd"] else []),
                "--profile-out", str(work / "sttm.layout.json"),
                "--report-unresolved", str(work / "unresolved.md"),
                "--frd-contract-out", str(frd_c), "--dry-run", *answers]),
    ("extract", ["extract-sttm", "--workbook", str(docs["sttm"]), "--frd-contract", str(frd_c),
                 "--out", str(work / "sttm.contract.json"),
                 "--layout", str(work / "sttm.layout.json"), *answers]),
    ("generate", ["generate", "--frd-contract", str(frd_c),
                  "--sttm-contract", str(work / "sttm.contract.json"),
                  "--output-mode", "framework", "--skip-tests", "--profile", "acfc_prx",
                  "--iig-template", "iig_v2", "--environment", "D1", "--dry-run", *answers]),
]
for name, argv in steps:
    before = len(events)
    sink = io.StringIO()
    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            code = cli.main(argv)
    except SystemExit as e:
        code = e.code
    except Exception as e:  # noqa: BLE001
        tb = traceback.extract_tb(e.__traceback__)[-1]
        code = f"raised {type(e).__name__} at {tb.filename.split('/')[-1]}:{tb.name}:{tb.lineno}"
    new = events[before:]
    print(f"  {name}: exit {code}")
    for kind, typ, reason, where in new[-4:]:
        print(f"      {kind} {typ} {reason or ''} @ {where}")
    if code not in (0, 3):
        break

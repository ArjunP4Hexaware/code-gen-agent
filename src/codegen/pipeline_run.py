"""One pair, one call, one result file (2026-12-17, docs/acfc/PIPELINE_ENTRY_DESIGN.md):
the entry point another program drives (``codegen run``, a Databricks job task).

    codegen run --frd F.docx --sttm S.xlsx [--vdd V.xlsx] [--answers A.yaml ...]
                --out DIR [--environment D1] [--orchestrator adf|workflow]
                [--output-mode framework] [--dry-run]

The stages are the CLI's own - ``layout -> extract-sttm -> extract-vdd -> generate`` - each
a ``python -m codegen.cli`` child, in the order and with the stop rule of the container
harness (``scripts/container_harness.py`` builds its stages from :func:`stage_plan` too):
a stage exiting 3 ends the run as NEEDS_ANSWERS, any other non-zero exit ends it.

``DIR`` afterwards:

- ``RUN_RESULT.json`` - the contract a caller reads (:data:`SCHEMA_VERSION`): the outcome
  (``codegen.run_stages.OUTCOMES``), each stage's exit, every open line (``QUESTION`` /
  ``UNRESOLVED`` = blocking, ``INPUT_NEEDED`` = not), the feeds and every artefact with
  its sha256. No timestamps; paths relative to ``DIR``; lists sorted.
- ``answers_template.yaml`` - the open questions with empty values (the stages' own
  template, ``codegen.layout.answers_template``) when a stage asked any. The person fills
  it; the caller re-runs with ``--answers <filled file>`` (and the earlier answers file:
  ``--answers`` repeats, merged in order - a filled entry wins, an empty one never
  overrides, :func:`merge_answers`).
- ``out/`` - generate's outputs (``CODEGEN_STAGES.json``, the feeds, ``combined/``);
  ``work/`` - the contracts, the layout profile, the merged answers, each stage's log.

Nothing is decided here: every value still comes from a document, a cited constant or an
answer, and the questions are the lines the stages print. Exit: generate's codes (0 / 3 /
1, ``docs/ACFC_DEPLOY.md``); 2 when the inputs are unusable (nothing ran).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

SCHEMA_VERSION = 1
RESULT_NAME = "RUN_RESULT.json"
NEEDS_ANSWERS = 3
BAD_INPUT = 2
STAGES = ("sttm_parse", "frd_extract", "vdd_crosscheck", "generate")
_LABEL_LINE = re.compile(r"^(QUESTION|UNRESOLVED|INPUT_NEEDED)\s+(.+?)(?:\s+—\s+(.*))?$")
_BLOCKING = ("QUESTION", "UNRESOLVED")


# --------------------------------------------------------------------------- #
# The stage plan (shared with the container harness)


@dataclass(frozen=True)
class PairInputs:
    sttm: Path
    frd: Path | None = None
    vdd: Path | None = None
    answers: Path | None = None


@dataclass(frozen=True)
class StageOptions:
    output_modes: tuple[str, ...] = ("framework",)
    environment: str | None = None
    dry_run: bool = False
    profile: str = "acfc_prx"
    iig_template: str = "iig_v2"
    orchestrator: str | None = None
    answers_template: Path | None = None   # every stage's template in ONE file


def stage_plan(docs: PairInputs, work: Path, opts: StageOptions) -> list[tuple[str, list[str]]]:
    """``[(stage, cli args)]`` for one pair - the harness's plan (moved here 2026-12-17)."""
    answers = ["--answers", str(docs.answers)] if docs.answers else []
    template = (["--answers-template", str(opts.answers_template)]
                if opts.answers_template else [])
    dry = ["--dry-run"] if opts.dry_run else []
    frd_contract = work / "frd.contract.json"
    plan: list[tuple[str, list[str]]] = [
        ("sttm_parse", ["layout", "--workbook", str(docs.sttm),
                        *(["--frd", str(docs.frd)] if docs.frd else []),
                        *(["--vdd", str(docs.vdd)] if docs.vdd else []),
                        "--profile-out", str(work / "sttm.layout.json"),
                        "--report-unresolved", str(work / "unresolved.md"),
                        *(["--frd-contract-out", str(frd_contract)] if docs.frd else []),
                        *dry, *answers, *template]),
        ("frd_extract", ["extract-sttm", "--workbook", str(docs.sttm),
                         "--frd-contract", str(frd_contract),
                         "--out", str(work / "sttm.contract.json"),
                         "--layout", str(work / "sttm.layout.json"), *answers, *template]),
    ]
    if docs.vdd:
        plan.append(("vdd_crosscheck", ["extract-vdd", "--vdd", str(docs.vdd),
                                        "--out", str(work / "vdd.contract.json")]))
    plan.append(("generate", [
        "generate", "--frd-contract", str(frd_contract),
        "--sttm-contract", str(work / "sttm.contract.json"),
        *(["--vdd", str(work / "vdd.contract.json")] if docs.vdd else []),
        *[a for mode in opts.output_modes for a in ("--output-mode", mode)],
        "--skip-tests", "--profile", opts.profile, "--iig-template", opts.iig_template,
        *(["--environment", opts.environment] if opts.environment else []),
        *(["--orchestrator", opts.orchestrator] if opts.orchestrator else []),
        *dry, *answers, *template]))
    return plan


def output_overlay(work: Path, out: Path) -> Path:
    """The config overlay that sends generate's outputs into ``out`` (the harness's)."""
    overlay = work / "output_overlay.yaml"
    overlay.write_text(f"output:\n  dir: {out.as_posix()}\n  reports_dir: "
                       f"{(work / 'reports').as_posix()}\n", encoding="utf-8")
    return overlay


# --------------------------------------------------------------------------- #
# Answers files: merged in order


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _filled(entry) -> bool:
    """An answer someone gave (a template entry left empty is none)."""
    if not isinstance(entry, dict):
        return not _blank(entry)
    if any(not _blank(entry.get(k)) for k in ("value", "column", "choice", "standard")):
        return True
    files = entry.get("files")
    return isinstance(files, dict) and any(not _blank(v) for v in files.values())


def _answer_identity(entry) -> tuple:
    if not isinstance(entry, dict):
        return ("raw", json.dumps(entry, sort_keys=True, default=str))
    return (entry.get("document") or "sttm", entry.get("sheet"), entry.get("layer"),
            entry.get("role"))


def _take(merged: dict, key, entry) -> None:
    if _filled(entry) or key not in merged:
        merged[key] = entry


def merge_answers(files: list[dict]) -> dict:
    """Answers files (raw YAML mappings), in order -> one: a filled entry replaces an
    earlier one, an empty one never does. ``inputs`` are merged by their flat keys
    (``run.<name>`` / ``feeds.<feed>.<name>``, which the loader reads as written);
    ``pairing`` entries: later wins."""
    from codegen.layout.answers_template import flatten_inputs

    answers: dict = {}
    gaps: dict = {}
    inputs: dict = {}
    pairing: dict = {}
    for raw in files:
        for entry in raw.get("answers") or []:
            _take(answers, _answer_identity(entry), entry)
        for key, entry in (raw.get("gaps") or {}).items():
            _take(gaps, str(key), entry)
        for key, entry in flatten_inputs(raw.get("inputs") or {}).items():
            _take(inputs, str(key), entry)
        pairing.update(raw.get("pairing") or {})
    out: dict = {}
    if answers:
        out["answers"] = list(answers.values())
    if gaps:
        out["gaps"] = gaps
    if inputs:
        out["inputs"] = inputs
    if pairing:
        out["pairing"] = pairing
    return out


def read_answer_files(paths: list[Path]) -> dict:
    """Read and merge ``paths``; a file that is not a mapping is a ValueError."""
    raws = []
    for path in paths:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        if not isinstance(raw, dict):
            raise ValueError(f"answers file {Path(path).name}: not a mapping")
        raws.append(raw)
    return merge_answers(raws)


# --------------------------------------------------------------------------- #
# The run


@dataclass
class StageResult:
    exit: int | None = None
    status: str = "SKIPPED"
    error: str | None = None
    lines: list[dict] = field(default_factory=list)


def open_lines(stdout: str) -> list[dict]:
    """The QUESTION / UNRESOLVED / INPUT_NEEDED lines a stage printed
    (``cli.answer_line``'s form: label padded, key, `` — ``, reason)."""
    found = []
    for line in stdout.splitlines():
        m = _LABEL_LINE.match(line.strip())
        if m:
            found.append({"label": m.group(1), "key": m.group(2).strip(),
                          "reason": (m.group(3) or "").strip(),
                          "blocking": m.group(1) in _BLOCKING})
    return found


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _artefacts(root: Path, out: Path, manifest: dict) -> list[dict]:
    """Every file generate left under ``out``, with the emit stage the manifest names
    for it (``combined`` for the run's combined set; else ``other``)."""
    if not out.is_dir():
        return []
    stage_of: dict[str, str] = {}
    for feed in manifest.get("feeds") or []:
        for stage, paths in (feed.get("artefacts") or {}).items():
            for rel in paths:
                stage_of[rel] = stage
    items = []
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = path.relative_to(out).as_posix()
        kind = stage_of.get(rel) or ("combined" if rel.startswith("combined/") else "other")
        items.append({"path": path.relative_to(root).as_posix(), "kind": kind,
                      "sha256": _sha256(path)})
    return items


def _feeds(manifest: dict) -> list[dict]:
    return [{"n": f.get("n"), "of": f.get("of"), "status": f.get("status"),
             "written": bool(f.get("written")),
             **({"quarantine": f["quarantine"]} if f.get("quarantine") else {})}
            for f in manifest.get("feeds") or []]


def _child_env(overlay: Path, out: Path) -> dict:
    from codegen._srcpath import child_env

    env = child_env()
    extra = env.get("CODEGEN_CONFIG_OVERLAYS", "").strip()
    env["CODEGEN_CONFIG_OVERLAYS"] = ";".join(p for p in (extra, str(overlay)) if p)
    env["CODEGEN_STORAGE_OUTPUTS"] = f"local:{out.as_posix()}"
    env.setdefault("PYTHONUTF8", "1")
    return env


def _clear(root: Path) -> None:
    """The managed parts of a previous run in ``root`` (a re-run into the same folder)."""
    for name in ("work", "out"):
        shutil.rmtree(root / name, ignore_errors=True)
    for name in (RESULT_NAME, "answers_template.yaml"):
        (root / name).unlink(missing_ok=True)


def run_pair(frd: Path | None, sttm: Path, root: Path, *, vdd: Path | None = None,
             answers: list[Path] | None = None, opts: StageOptions | None = None,
             timeout_sec: float | None = None) -> dict:
    """Run one pair into ``root``; write and return the RUN_RESULT."""
    from codegen.build_info import codegen_version
    from codegen.run_errors import first_error_line
    from codegen.run_stages import pair_outcome, read_stage_manifest

    root = Path(root).resolve()
    merged = read_answer_files(list(answers or []))   # before _clear: a filled template
    _clear(root)                                       # may live inside root
    work, out = root / "work", root / "out"
    work.mkdir(parents=True, exist_ok=True)
    answers_file = None
    if merged:
        answers_file = work / "answers.yaml"
        answers_file.write_text(yaml.safe_dump(merged, sort_keys=False, allow_unicode=True),
                                encoding="utf-8", newline="\n")
    template = root / "answers_template.yaml"
    opts = opts or StageOptions()
    opts = StageOptions(**{**opts.__dict__, "answers_template": template})
    docs = PairInputs(sttm=Path(sttm).resolve(), frd=Path(frd).resolve() if frd else None,
                      vdd=Path(vdd).resolve() if vdd else None, answers=answers_file)
    env = _child_env(output_overlay(work, out), out)
    stages = {name: StageResult() for name in STAGES}
    steps: dict[str, int] = {}
    deadline = time.monotonic() + timeout_sec if timeout_sec else None
    for name, args in stage_plan(docs, work, opts):
        stage = stages[name]
        timeout = max(1.0, deadline - time.monotonic()) if deadline else None
        try:
            done = subprocess.run([sys.executable, "-m", "codegen.cli", *args], env=env,
                                  capture_output=True, text=True, timeout=timeout,
                                  encoding="utf-8", errors="replace")
            rc, stdout, stderr = done.returncode, done.stdout, done.stderr
        except subprocess.TimeoutExpired as exc:
            rc = -1
            stdout = exc.stdout if isinstance(exc.stdout, str) else ""
            stderr = exc.stderr if isinstance(exc.stderr, str) else ""
        (work / f"{name}.log").write_text(f"$ codegen {' '.join(args[:1])}\n--- stdout\n"
                                          f"{stdout}\n--- stderr\n{stderr}", encoding="utf-8")
        stage.exit = rc
        stage.status = ("TIMEOUT" if rc == -1 else "PASS" if rc == 0
                        else "NEEDS_ANSWERS" if rc == NEEDS_ANSWERS else "FAIL")
        stage.error = first_error_line(rc, stderr, stdout) if rc not in (0, -1) else None
        stage.lines = open_lines(stdout)
        steps[args[0]] = rc
        if rc != 0:
            break                                   # exit 3 or a failure ends the run
    manifest = (read_stage_manifest(out) or {}) if "generate" in steps else {}
    outcome = pair_outcome(steps, out) if "generate" in steps else pair_outcome(steps)
    if any(s.status == "TIMEOUT" for s in stages.values()):
        outcome = "FAIL"
    questions: dict[str, dict] = {}
    for name in STAGES:
        for line in stages[name].lines:
            questions.setdefault(line["key"], {**line, "stage": name})
    result = {
        "schema_version": SCHEMA_VERSION,
        "codegen_version": codegen_version(),
        "outcome": outcome,
        "exit_code": exit_code_for(outcome),
        "inputs": sorted(
            ({"role": role, "name": p.name, "sha256": _sha256(p)}
             for role, p in (("frd", docs.frd), ("sttm", docs.sttm), ("vdd", docs.vdd))
             if p is not None),
            key=lambda i: i["role"]),
        "answers_given": bool(merged),
        "stages": {name: {"status": s.status, "exit": s.exit,
                          **({"error": s.error} if s.error else {})}
                   for name, s in stages.items()},
        "questions": sorted(questions.values(),
                            key=lambda q: (not q["blocking"], q["stage"], q["key"])),
        "answers_template": template.name if template.is_file() else None,
        "feeds": _feeds(manifest),
        "artefacts": _artefacts(root, out, manifest),
    }
    (root / RESULT_NAME).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                    encoding="utf-8", newline="\n")
    return result


def exit_code_for(outcome: str) -> int:
    """The CLI's code for a run outcome (``docs/ACFC_DEPLOY.md`` "CLI exit codes")."""
    if outcome in ("PASS", "PASS_WITH_OPEN_INPUTS"):
        return 0
    return NEEDS_ANSWERS if outcome == "NEEDS_ANSWERS" else 1


def add_parser(subparsers) -> None:
    run = subparsers.add_parser(
        "run", help="one pair end to end -> <out>/RUN_RESULT.json (for a calling program)")
    run.add_argument("--frd", type=Path, required=True)
    run.add_argument("--sttm", type=Path, required=True)
    run.add_argument("--vdd", type=Path, default=None)
    run.add_argument("--answers", type=Path, action="append", default=None,
                     help="an answers file; repeat to merge (later filled entries win)")
    run.add_argument("--out", type=Path, required=True,
                     help="the run's folder: RUN_RESULT.json, answers_template.yaml, out/, work/")
    run.add_argument("--environment", default=None)
    run.add_argument("--orchestrator", default=None, help="as generate --orchestrator")
    run.add_argument("--output-mode", choices=["notebook", "framework"], action="append",
                     default=None)
    run.add_argument("--profile", default="acfc_prx")
    run.add_argument("--iig-template", default="iig_v2")
    run.add_argument("--dry-run", action="store_true", help="force the mock provider")
    run.add_argument("--timeout-min", type=float, default=None)


def main(args) -> int:
    """``codegen run``: prints one OUTCOME line and the result path."""
    missing = [f"--{role}" for role, p in (("frd", args.frd), ("sttm", args.sttm),
                                           ("vdd", args.vdd), *[("answers", a) for a in
                                                                args.answers or []])
               if p is not None and not Path(p).is_file()]
    if missing:
        print(f"{'FAILED':<15}run — input not found: {', '.join(sorted(set(missing)))}",
              file=sys.stderr)
        return BAD_INPUT
    try:
        opts = StageOptions(output_modes=tuple(args.output_mode or ["framework"]),
                            environment=args.environment, dry_run=args.dry_run,
                            profile=args.profile, iig_template=args.iig_template,
                            orchestrator=args.orchestrator)
        result = run_pair(args.frd, args.sttm, args.out, vdd=args.vdd, answers=args.answers,
                          opts=opts, timeout_sec=args.timeout_min * 60 if args.timeout_min
                          else None)
    except (ValueError, yaml.YAMLError) as exc:
        print(f"{'FAILED':<15}run — {exc}", file=sys.stderr)
        return BAD_INPUT
    blocking = sum(1 for q in result["questions"] if q["blocking"])
    print(f"{'OUTCOME':<15}{result['outcome']} — {blocking} blocking question(s), "
          f"{len(result['artefacts'])} artefact(s); {Path(args.out) / RESULT_NAME}")
    return result["exit_code"]

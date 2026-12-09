"""Render the template set for one feed into ``out/<feed_slug>/``.

Also assembles ``<feed_slug>.ipynb`` — the whole pipeline as one runnable
Databricks notebook (see :mod:`codegen.emit.notebook`).

Deterministic: templates receive a fully-materialized context, files are
written LF/UTF-8, and nothing here consults a clock. Unknown spec features
raise :class:`TemplateGapError` so the gate FAILs instead of emitting a
half-covered pipeline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from jinja2 import Environment, PackageLoader, StrictUndefined

from codegen.emit.comment_text import comment1
from codegen.emit.context import TemplateGapError
from codegen.emit.notebook import build_notebook
from codegen.run_errors import Coord, located

# The only audit columns the generated audit module knows how to populate.
_KNOWN_AUDIT_COLUMNS = {
    "LOB", "FILE_TYPE", "SRC_FILE_NAME", "REC_CREATION_TIME", "REC_UPDATED_TIME",
}


def _py_literal(value: Any) -> str:
    """Render a value as a Python literal (tojson emits JSON's null/true/false)."""
    if value is None:
        return "None"
    if value is True:
        return "True"
    if value is False:
        return "False"
    return json.dumps(value)


# Mirrors ``line-length`` in templates/ruff.toml.j2: a generated module must
# pass the lint config emitted next to it.
_LINE_LENGTH = 100
_INDENT = "    "


def _py_const(value: str, name: str) -> str:
    """``NAME = "literal"`` — or, when that line would exceed the emitted ruff
    line length (a free-text FRD value such as a long 'Data Source' cell), the
    same literal as a parenthesized implicit concatenation split at word
    boundaries. The text is transcribed verbatim either way (JSON escaping,
    exactly what ``tojson`` emitted before)."""
    literal = json.dumps(value)
    line = f"{name} = {literal}"
    if len(line) <= _LINE_LENGTH:
        return line
    budget = _LINE_LENGTH - len(_INDENT)
    words = [w for w in re.split(r"(?<=\s)", value) if w]
    chunks: list[str] = []
    current = ""
    for word in words:
        if current and len(json.dumps(current + word)) > budget:
            chunks.append(current)
            current = word
        else:
            current += word
    if current:
        chunks.append(current)
    body = "\n".join(f"{_INDENT}{json.dumps(c)}" for c in chunks)
    return f"{name} = (\n{body}\n)"


def jinja_environment() -> Environment:
    env = Environment(
        loader=PackageLoader("codegen", "templates"),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    env.filters["py"] = _py_literal
    env.filters["pyconst"] = _py_const
    # post159 (P1-5): document text in the README's markdown table, made inert
    from codegen.report.generation_report import md_cell

    env.filters["mdcell"] = lambda v: md_cell(str(v))
    # post159 (P1-4): document text inside a one-line comment / banner line
    env.filters["comment1"] = comment1
    return env


def unknown_audit_columns(audit_columns) -> list[str]:
    """Audit columns (``(name, type)`` pairs or AuditColumn models) no
    pipeline template knows how to populate."""
    names = [a[0] if isinstance(a, tuple) else a.column for a in audit_columns]
    return [name for name in names if name not in _KNOWN_AUDIT_COLUMNS]


def _check_gaps(context: dict[str, Any], framework_only: bool = False) -> None:
    unknown_audit = unknown_audit_columns(context["audit_columns"])
    if unknown_audit and not framework_only:
        raise located(TemplateGapError(
            f"no template populates audit column(s) {unknown_audit}; "
            f"known: {sorted(_KNOWN_AUDIT_COLUMNS)} \u2014 the notebook pipeline cannot write "
            "them; generate --output-mode framework (the framework populates audit columns) "
            "or rename them in the STTM to a known audit column"
        ), Coord("contract"), "template.gap")


class UnsafeOutputPathError(ValueError):
    """post158 (pentest PPL-1): an output file name built from document values
    (schema / table names) would leave its folder - refused, nothing written."""


def _inside(folder: Path):
    """A name -> path function for ``folder`` that refuses a name with a path
    separator, a NUL or ``..``, or one that resolves outside ``folder``. The
    resolver already refuses such names (``check_table_names``); this keeps the
    emitter safe on its own."""
    root = folder.resolve()

    def child(name: str) -> Path:
        path = folder / name
        if ("/" in name or "\\" in name or "\0" in name or ".." in Path(name).parts
                or Path(name).is_absolute() or not path.resolve().is_relative_to(root)):
            raise UnsafeOutputPathError(
                f"output file name {name!r} would leave {folder.name}/ - not written")
        return path
    return child


def emit_feed(context: dict[str, Any], output_root: Path,
              framework_only: bool = False) -> list[Path]:
    """Render every applicable template; returns the written paths.
    ``framework_only`` (Chunk B): the render is the scratch tree of a
    framework-mode run (only ddl/ is kept): an audit column no pipeline
    template populates is carried by the DDL / IIG as the STTM names it (the
    framework populates audit columns) instead of stopping the run."""
    _check_gaps(context, framework_only)
    env = jinja_environment()
    feed_dir = output_root / context["feed"]["slug"]

    # (template, output path, extra context) — order fixed for determinism.
    renders: list[tuple[str, Path, dict[str, Any]]] = []

    ddl_dir = feed_dir / "ddl"
    inside = _inside(ddl_dir)
    qualified_prefix = f"{context['default_catalog']}." if context["default_catalog"] else ""
    for seg in context.get("stage_tables", context["segments"]):
        renders.append(
            (
                "ddl/stage_table.sql.j2",
                inside(f"{context['stage_schema']}.{seg['stage_table']}.sql"),
                # Per-segment audit columns override the feed-wide set (equal
                # on flat feeds, so their rendering is byte-identical).
                {"seg": seg, "qualified_prefix": qualified_prefix,
                 "audit_columns": seg["audit_columns"]},
            )
        )
    renders.append(
        (
            "ddl/errors_table.sql.j2",
            inside(f"{context['stage_schema']}.{context['errors_table']}.sql"),
            {"qualified_prefix": qualified_prefix},
        )
    )
    renders.append(
        (
            "ddl/processed_files_table.sql.j2",
            inside(f"{context['stage_schema']}.{context['processed_files_table']}.sql"),
            {"qualified_prefix": qualified_prefix},
        )
    )
    if context["recycle"]:
        renders.append(
            (
                "ddl/recycle_table.sql.j2",
                inside(f"{context['stage_schema']}.{context['recycle']['table']}.sql"),
                {"qualified_prefix": qualified_prefix},
            )
        )
    # One standard DDL per standard table: flat feeds carry exactly one; a
    # segmented feed maps each segment to its own table in BOTH layers.
    for standard in context["standard_tables"]:
        standard_prefix = f"{standard['catalog']}." if standard["catalog"] else ""
        renders.append(
            (
                "ddl/standard_table.sql.j2",
                inside(f"{standard['schema']}.{standard['table']}.standard.sql"),
                {"standard": standard, "standard_qualified_prefix": standard_prefix,
                 "audit_columns": standard.get("audit_columns",
                                               context["audit_columns"])},
            )
        )

    pipeline_dir = feed_dir / "pipeline"
    modules = ["feed_spec", "masking", "reader", "drift", "mapping", "audit", "rejects"]
    if context["is_segmented"]:
        modules.insert(3, "segments")
    if context["recycle"]:
        modules += ["reference", "recycle"]
    modules += ["writer", "dq", "run_report", "orchestrator"]
    renders.append(("pyspark/__init__.py.j2", pipeline_dir / "__init__.py", {}))
    for module in modules:
        renders.append((f"pyspark/{module}.py.j2", pipeline_dir / f"{module}.py", {}))

    job_dir = feed_dir / "job"
    renders.append(("job/workflow.json.j2", job_dir / "workflow.json", {}))
    renders.append(("job/notebook_entrypoint.py.j2", job_dir / "notebook_entrypoint.py", {}))

    tests_dir = feed_dir / "tests"
    renders.append(("tests/conftest.py.j2", tests_dir / "conftest.py", {}))
    for module in modules:
        renders.append((f"tests/test_{module}.py.j2", tests_dir / f"test_{module}.py", {}))

    renders.append(("fixtures/make_fixtures.py.j2", feed_dir / "tools" / "make_fixtures.py", {}))
    renders.append(("ruff.toml.j2", feed_dir / "ruff.toml", {}))
    renders.append(("readme.md.j2", feed_dir / "README.md", {}))

    written: list[Path] = []
    rendered_by_path: dict[Path, str] = {}
    for template_name, output_path, extra in renders:
        template = env.get_template(template_name)
        rendered = template.render({**context, **extra})
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8", newline="\n")
        rendered_by_path[output_path] = rendered
        written.append(output_path)

    # Consolidated single-notebook artifact, assembled from the sources just
    # rendered so it can never drift from the module files.
    notebook_text = build_notebook(
        context,
        module_sources=[(m, rendered_by_path[pipeline_dir / f"{m}.py"]) for m in modules],
        ddl_sources=[
            (path.name, rendered_by_path[path])
            for _template, path, _extra in renders
            if path.parent == ddl_dir
        ],
        entrypoint_source=rendered_by_path[job_dir / "notebook_entrypoint.py"],
    )
    notebook_path = feed_dir / f"{context['feed']['slug']}.ipynb"
    notebook_path.write_text(notebook_text, encoding="utf-8", newline="\n")
    written.append(notebook_path)
    return written

"""Shared fixtures: the real config and both resolved contract pairs.

These tests exercise the GENERATOR (no Spark). Generated-code tests live in
``out/<feed>/tests`` and run under the gate.

2026-08-22: the contract/workbook/replay fixtures were removed from the repo
(no client documents, raw or derived, in the repository). Everything that
needs them SKIPS when they are absent instead of failing -- see
``require_fixture_files`` / ``_pair_paths`` below. Restore anonymized fixtures
at the configured paths and the full suite runs again unchanged.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from codegen.config import load_config
from codegen.resolve.resolver import resolve_pair
from codegen.resolve.resolver import resolve_pair as resolve_contracts

REPO = Path(__file__).resolve().parents[1]

# The committed ACFC environment overlay (config/overlays/acfc_env.yaml) is
# ALWAYS applied by load_config unless CODEGEN_SKIP_ENV_OVERLAY=1; the suite
# asserts the SHIPPED config (goldens, inventories), so it opts out here — at
# import, before any module-level load_config. Tests that want the overlay
# pass overlays= or monkeypatch the env.
os.environ["CODEGEN_SKIP_ENV_OVERLAY"] = "1"
os.environ.pop("CODEGEN_CONFIG_OVERLAYS", None)
# 2026-10-15: the out-of-tree, per-workspace files (codegen-state/environments/
# <name>.yaml, codegen-state/overlays/<profile>.yaml) never reach the suite.
# The environment profiles are the suite's own synthetic ones (a complete D1:
# tests/environment_profiles/d1.yaml); a test of the missing-value QUESTION
# points CODEGEN_ENVIRONMENTS_DIR at an empty folder (no_environment_profiles).
os.environ["CODEGEN_ENVIRONMENTS_DIR"] = str(REPO / "tests" / "environment_profiles")
os.environ["CODEGEN_STATE_OVERLAYS_DIR"] = str(REPO / "tests" / "_no_state_overlays")
# post81: ACTIVE_START_DATE defaults to the run date; the suite pins it so emitted
# workbooks stay byte-stable (test_run_date_default unsets it)
os.environ["CODEGEN_RUN_DATE"] = "2026-01-02"

# 2026-10-13: the suite NEVER opens a live model connection. Every live call
# site (codegen.reasoning.mode.guard_live_call) raises LiveModelBlocked while
# this is set — a BaseException, so no ``except Exception`` can hide it —
# unless CODEGEN_ALLOW_LIVE_TESTS=1 opts a deliberate live run in. The
# provider switch starts at its default (mock) whatever the operator's shell
# says: fixtures and the real SD documents at home stay mock-only.
os.environ["CODEGEN_BLOCK_LIVE_MODEL"] = "1"


# 2026-10-23 (parallel runs, `pytest -n 3 --dist loadgroup`): every test module
# is its own xdist group (loadscope: module fixtures built once), except the
# modules that share REPO-level files (inputs/, ui/backend/state/, out/) - they form
# ONE group and run one after another on one worker. Since 2026-12-16 that group is
# the list in tests/shared_state_modules.txt (measured by tools/check/repo_writes.py),
# no longer every module that mentions `ui.backend`. Without xdist the marks are inert.
SHARED_STATE_GROUP = "repo_shared_state"


def shared_state_modules() -> frozenset[str]:
    text = (REPO / "tests" / "shared_state_modules.txt").read_text(encoding="utf-8")
    return frozenset(line.split("#")[0].strip() for line in text.splitlines()
                     if line.split("#")[0].strip())


# tryfirst (2026-12-16): xdist turns the mark into the nodeid's `@group` suffix in ITS
# collection hook, and ours ran after it - no test was ever grouped (loadgroup acted as
# `load`: the shared-state modules ran in parallel, module fixtures rebuilt per worker).
# It also needs pytest < 9.2 or pytest-xdist >= 3.9 (xdist #1386: pytest 9.2's node ids
# ignore xdist 3.8's `_nodeid` rewrite); tests/test_xdist_grouping.py checks both.
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    if not config.pluginmanager.hasplugin("xdist"):
        return
    shared = shared_state_modules()
    for item in items:
        stem = Path(str(item.fspath)).stem
        item.add_marker(pytest.mark.xdist_group(SHARED_STATE_GROUP if stem in shared else stem))


# 2026-12-16: an intermittent d1 CI failure ("No module named 'databricks'" with
# databricks-sdk installed; docs/acfc/FLAKE_LOG.md) cannot be reproduced locally, so a
# failure that names a missing module carries the import state and the tests THIS
# worker ran before it - the next CI hit then names its cause. Inert otherwise.
_RAN_ON_THIS_WORKER: list[str] = []


def pytest_runtest_logfinish(nodeid, location):
    _RAN_ON_THIS_WORKER.append(nodeid)


def _import_state(top: str) -> str:
    import importlib.util
    import sys

    lines = [f"cwd: {_safe(os.getcwd)}", "sys.path:"]
    lines += [f"  {p!r}" for p in sys.path]
    mods = sorted(m for m in sys.modules if m == top or m.startswith(top + "."))
    lines.append(f"sys.modules[{top}*]: {len(mods)}")
    for m in mods[:15]:
        mod = sys.modules[m]
        lines.append(f"  {m}: {type(mod).__name__} file={getattr(mod, '__file__', None)!r} "
                     f"path={list(getattr(mod, '__path__', []) or [])!r}")
    lines.append(f"find_spec({top!r}): {_safe(lambda: importlib.util.find_spec(top))}")
    lines.append(f"meta_path: {[type(f).__name__ for f in sys.meta_path]}")
    return "\n".join(lines)


def _safe(fn):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001 - a diagnostic never raises
        return f"<{type(exc).__name__}: {exc}>"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if not report.failed or call.excinfo is None:
        return
    import re

    found = re.search(r"No module named '([A-Za-z0-9_]+)", str(call.excinfo.value))
    if found is None:
        return
    report.sections.append(("missing-module diagnostics (FLAKE_LOG.md)",
                            _import_state(found.group(1))))
    earlier = _RAN_ON_THIS_WORKER[-400:]
    report.sections.append((f"tests this worker ran before ({len(_RAN_ON_THIS_WORKER)})",
                            "\n".join(earlier)))


# post68: EVERY notebook a test emits is validated (nbformat.validate) as it is
# built or resynced; an invalid one fails that test. Counted per session for
# tests/test_notebook_validation.py. Without nbformat (an install that predates
# the dev extra) nothing is wrapped - that test then fails, never silently.
NOTEBOOKS_VALIDATED = {"count": 0}


def _validate_notebook_text(text: str) -> None:
    import nbformat

    nbformat.validate(nbformat.reads(text, as_version=4))
    NOTEBOOKS_VALIDATED["count"] += 1


@pytest.fixture(autouse=True)
def _validate_every_emitted_notebook(monkeypatch):
    try:
        import nbformat  # noqa: F401
    except ImportError:
        yield
        return
    from codegen.emit import emitter, notebook

    build, resync = emitter.build_notebook, notebook.resync_notebook

    def built(*args, **kwargs):
        text = build(*args, **kwargs)
        _validate_notebook_text(text)
        return text

    def resynced(notebook_path, feed_dir):
        resync(notebook_path, feed_dir)
        _validate_notebook_text(Path(notebook_path).read_text(encoding="utf-8"))

    from codegen.emit import notebook_v2

    write_v2 = notebook_v2.write

    def written_v2(nb, feed_dir, slug):         # post69: the v2 notebook too
        _validate_notebook_text(nb.ipynb)
        return write_v2(nb, feed_dir, slug)

    monkeypatch.setattr(emitter, "build_notebook", built)
    monkeypatch.setattr(notebook, "resync_notebook", resynced)
    monkeypatch.setattr(notebook_v2, "write", written_v2)
    yield


def offer_notebooks(config):
    """post91: ``config`` with notebooks offered in the App again
    (output.app_options both) - what turning them back on does."""
    return config.model_copy(update={"output": config.output.model_copy(
        update={"app_options": ["notebook", "framework"]})})


@pytest.fixture
def notebooks_in_app(monkeypatch):
    """post91: the App with notebooks offered again, for the tests of its notebook
    behaviour - so it keeps working while the shipped config hides it. Every config
    the App loads offers them, and so does the App's already-loaded store."""
    import contextlib
    import sys

    import codegen.config as config_mod

    real = config_mod.load_config

    def offering(*args, **kwargs):
        return offer_notebooks(real(*args, **kwargs))

    monkeypatch.setattr(config_mod, "load_config", offering)
    with contextlib.suppress(ImportError, AttributeError):
        monkeypatch.setattr("ui.backend.service.load_config", offering)
    main = sys.modules.get("ui.backend.main")
    if main is not None and getattr(main, "store", None) is not None:
        monkeypatch.setattr(main.store, "config", offer_notebooks(main.store.config))


@pytest.fixture
def no_environment_profiles(tmp_path, monkeypatch):
    """No profile file: the overlay blocks alone (D1's storage account a placeholder)."""
    folder = tmp_path / "no_environment_profiles"
    folder.mkdir()
    monkeypatch.setenv("CODEGEN_ENVIRONMENTS_DIR", str(folder))
    return folder
# post47b: what the operator asked for is remembered (never acted on) — the
# live-only D1 placeholder check (tests/test_d1_placeholders.py) reads it.
os.environ["CODEGEN_PROVIDER_REQUESTED"] = os.environ.pop("CODEGEN_PROVIDER", "") or ""

# Importing ui.backend.main (test_demo_ui and friends) runs load_dotenv as an
# import side effect, which can put the OPERATOR'S machine-local env overrides
# (e.g. CODEGEN_NOTIFICATION_EMAILS — a client value) into this process. The
# suite must run against the tracked config's synthetic values only, so the
# override is stripped before every test.
# Databricks runtime markers flip the Layer-2 transport to the Foundation
# Model endpoint (codegen.reasoning.transport); a developer shell that carries
# DATABRICKS_HOST must not change what the suite asserts.
_MACHINE_LOCAL_ENV = ("CODEGEN_NOTIFICATION_EMAILS", "DATABRICKS_HOST", "DATABRICKS_APP_PORT",
                      "DATABRICKS_APP_NAME", "DATABRICKS_RUNTIME_VERSION")


@pytest.fixture(autouse=True, scope="session")
def _strip_machine_local_env():
    # Session-scoped + autouse: runs after collection (when ui.backend.main's
    # import-time load_dotenv may have fired) and before any other session
    # fixture builds a Config.
    for name in _MACHINE_LOCAL_ENV:
        os.environ.pop(name, None)
    yield


@pytest.fixture(autouse=True)
def _restrip_machine_local_env_after_each_test():
    # cli.main() runs load_dotenv() too: a CLI test re-imports the operator's
    # machine-local overrides mid-session, and a session fixture built after it
    # (pair1_config / pair4_config) would carry them — the full-cell IIG checks
    # (EMAIL_TO) caught exactly that (2026-10-08). Strip again after every test.
    yield
    for name in _MACHINE_LOCAL_ENV:
        os.environ.pop(name, None)

FIXTURES_REMOVED = (
    "contract/workbook fixtures are not in the repo (removed 2026-08-22 -- no "
    "client documents in the repository); restore anonymized fixtures to run"
)


def require_fixture_files(*paths: Path) -> None:
    """Skip the calling test/fixture unless every path exists."""
    missing = [p for p in paths if not p.exists()]
    if missing:
        pytest.skip(f"{FIXTURES_REMOVED}: missing {', '.join(p.name for p in missing)}")


@pytest.fixture(scope="session")
def config():
    return load_config(REPO / "config" / "config.yaml")


PAIR1_OVERLAY = REPO / "fixtures" / "acfc_shapes" / "pair_1" / "config_overlay.yaml"


@pytest.fixture(scope="session")
def pair1_config():
    """The shipped config + the pair-1 fixture overlay (M5): the client-shaped
    IIG template rows live in fixtures/, never in config/config.yaml."""
    return load_config(REPO / "config" / "config.yaml", overlays=[PAIR1_OVERLAY])


def _pair_paths(config, index: int) -> tuple[Path, Path]:
    if len(config.contracts.pairs) <= index:
        pytest.skip(f"{FIXTURES_REMOVED}: config.contracts.pairs[{index}] not configured")
    pair = config.contracts.pairs[index]
    contracts_dir = REPO / config.contracts.dir
    frd, sttm = contracts_dir / pair.frd, contracts_dir / pair.sttm
    require_fixture_files(frd, sttm)
    return frd, sttm


@pytest.fixture(scope="session")
def mids_specs(config):
    frd, sttm = _pair_paths(config, 0)
    return resolve_pair(frd, sttm, config)


@pytest.fixture(scope="session")
def caqh_spec(config):
    frd, sttm = _pair_paths(config, 1)
    specs = resolve_pair(frd, sttm, config)
    assert len(specs) == 1
    return specs[0]


@pytest.fixture(scope="session")
def specs_by_id(mids_specs, caqh_spec):
    return {spec.feed_id: spec for spec in [*mids_specs, caqh_spec]}


ACFC_SHAPES = REPO / "fixtures" / "acfc_shapes"
LAYOUT_PROFILES = REPO / "fixtures" / "layout_profiles"


@pytest.fixture(scope="session")
def pair1_spec(pair1_config, tmp_path_factory):
    """Pair 1 end to end (M9.4): the real-shape fixtures resolve by synonyms
    alone — the mock provider is offered and must never be called, no answers
    file — then STTM + FRD(docx) + VDD contracts. The FRD's Object Name cell
    lists the files (the patterns); the STTM supplies segments, schema and
    catalog; the layout stage names the feed after the stage band."""
    config = pair1_config
    tmp = tmp_path_factory.mktemp("pair1_contracts")
    import json

    from codegen.extract import contract_to_json as sttm_to_json
    from codegen.extract import extract_contract
    from codegen.extract.frd_docx import contract_to_json as frd_to_json
    from codegen.extract.vdd import contract_to_json as vdd_to_json
    from codegen.extract.vdd import extract_vdd_contract
    from codegen.layout.model import MockLayoutProvider
    from codegen.layout.resolve import resolve_pair as resolve_layout_pair

    provider = MockLayoutProvider([LAYOUT_PROFILES / "mock", LAYOUT_PROFILES])
    pair = resolve_layout_pair(
        ACFC_SHAPES / "sttm" / "pair_1_family_a.xlsx",
        ACFC_SHAPES / "frd" / "f1_pair_1.docx", config, provider=provider,
        cache_dirs=[tmp / "cache"], generated_date="2026-01-01",
        vdd_path=ACFC_SHAPES / "vdd" / "pair_1_v1_segments.xlsx")
    assert pair.provider_calls == 0 and provider.requests == [] and pair.questions == []
    frd_json = tmp / "frd.contract.json"
    frd_json.write_text(frd_to_json(pair.frd_contract), encoding="utf-8")
    frd_feed = json.loads(frd_json.read_text(encoding="utf-8"))["feeds"][0]
    assert frd_feed["feed_name"] == "vnd_p_accum_client"       # named after the stage band
    assert len(frd_feed["file_name_patterns"]) == 4            # the Object Name cell's lines
    sttm_json = tmp / "sttm.contract.json"
    contract = extract_contract(ACFC_SHAPES / "sttm" / "pair_1_family_a.xlsx", frd_json, config,
                                generated_date="2026-01-01", layout=pair.sttm.profile)
    sttm_json.write_text(sttm_to_json(contract), encoding="utf-8")
    vdd_json = tmp / "vdd.contract.json"
    vdd_contract, _ = extract_vdd_contract(ACFC_SHAPES / "vdd" / "pair_1_v1_segments.xlsx", config,
                                           generated_date="2026-01-01")
    vdd_json.write_text(vdd_to_json(vdd_contract), encoding="utf-8")
    (spec,) = resolve_contracts(frd_json, sttm_json, config, vdd_path=vdd_json)
    return spec


# ---- multi-table Phase C (docs/acfc/MULTI_TABLE_DESIGN.md §6): pair 4 + pair 1 IIG payloads

@pytest.fixture(scope="session")
def pair4_config():
    from multi_table_golden import PAIR4_OVERLAY

    return load_config(REPO / "config" / "config.yaml", overlays=[PAIR4_OVERLAY])


@pytest.fixture(scope="session")
def pair4_spec(pair4_config, tmp_path_factory):
    """Pair 4 (multi-table fixture): STTM extracted by synonyms, resolved
    against its FRD contract under the pair-4 environment overlay."""
    from acfc_shapes import FIXTURE_ROOT, pair4_nb
    from codegen.extract import contract_to_json, extract_contract

    sttm = extract_contract(FIXTURE_ROOT / pair4_nb.STTM_PATH, FIXTURE_ROOT / pair4_nb.FRD_PATH,
                            pair4_config, generated_date="2026-10-07")
    path = tmp_path_factory.mktemp("pair4_spec") / "sttm.contract.json"
    path.write_text(contract_to_json(sttm), encoding="utf-8")
    (spec,) = resolve_contracts(FIXTURE_ROOT / pair4_nb.FRD_PATH, path, pair4_config)
    return spec


@pytest.fixture(scope="session")
def pair4_payload(pair4_config, pair4_spec):
    from acfc_shapes import FIXTURE_ROOT, pair4_nb
    from codegen.metadata_sheet import metadata_sheet_payload

    return metadata_sheet_payload(pair4_config, REPO, specs=[pair4_spec],
                                  frd_path=FIXTURE_ROOT / pair4_nb.FRD_PATH, template="iig_v2",
                                  conventions_profile="acfc_prx")


@pytest.fixture(scope="session")
def pair4_golden() -> dict:
    from multi_table_golden import load_golden

    return load_golden()


@pytest.fixture(scope="session")
def pair1_payload(pair1_config, pair1_spec, tmp_path_factory):
    """Pair 1's iig_v2 payload from its resolved spec (the preview FRD carries
    only the feed-level facts the spec already has)."""
    import json

    from codegen.metadata_sheet import metadata_sheet_payload

    spec = pair1_spec
    frd = tmp_path_factory.mktemp("pair1_payload") / "frd.contract.json"
    feed = {"feed_name": spec.feed_name, "source_system": spec.source_system,
            "file_name_patterns": spec.file_name_patterns, "file_format": spec.file_format,
            "delimiter": spec.delimiter, "record_segments": [], "frequency": spec.frequency,
            "load_windows_sla": [], "lobs": spec.lobs, "domain": spec.domain,
            "sub_domain": spec.sub_domain, "landing_location": spec.landing_location,
            "stage_target": {"catalog": None, "schema": None, "tables": [], "load_strategy": None},
            "standard_target": {"catalog": None, "schema": None, "tables": [],
                                "load_strategy": None},
            "validation_rules": [], "recycle_rule": None, "history_backfill": None,
            "archive_retention": None, "phi_pii_notes": None, "sttm_reference": None,
            "requirement_ids": []}
    frd.write_text(json.dumps({
        "contract_name": "pair-1 preview", "generated_from_frd": "x", "status": "PASS",
        "generated_date": "2026-01-01T00:00:00+00:00", "generator": "test",
        "project": {"project_id": None, "project_name": "x", "business_context_summary": None},
        "in_scope": [], "out_of_scope": [], "assumptions_constraints_dependencies": [],
        "feeds": [feed], "system_interfaces": [], "open_items": []}), encoding="utf-8")
    return metadata_sheet_payload(pair1_config, REPO, specs=[spec], frd_path=frd,
                                  template="iig_v2", conventions_profile="acfc_prx")


@pytest.fixture
def landing_autoset_off(tmp_path, monkeypatch):
    """post84: acfc_env.yaml writes the landing convention by default
    (landing_autoset); a test of the landing QUESTION turns that off with an
    overlay applied last (CODEGEN_CONFIG_OVERLAYS)."""
    path = tmp_path / "landing_autoset_off.yaml"
    path.write_text("metadata:\n  templates:\n    iig_v2:\n      landing_autoset: false\n",
                    encoding="utf-8")
    monkeypatch.setenv("CODEGEN_CONFIG_OVERLAYS", str(path))
    return path

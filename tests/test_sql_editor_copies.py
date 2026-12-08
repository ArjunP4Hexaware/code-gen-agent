"""post240 (Soham, 2026-12-08, Venu's option 1): "Open in Databricks".

The combined DDL and DDL test cases are also written byte for byte as ``.sql``
(``combined.sql_editor_copy_extension``) - a Workspace ``.sql`` file opens in the
Databricks SQL editor, a ``.txt`` in the file editor - and GET /api/feeds links each
shown file to its copy when the run is stored in a Workspace folder. The engineer
clicks Run there; the App runs nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from codegen.config import load_config
from codegen.run_artefacts import KeptFeed, write_combined

REPO = Path(__file__).resolve().parents[1]
DDL = "--stage table\nCREATE TABLE IF NOT EXISTS c.s.t (A STRING);\n"
TESTS = "-- case 1\nSELECT COUNT(*) FROM c.s.t;\n"


def _combined(tmp_path: Path, config):
    feed = tmp_path / "feed"
    feed.mkdir()
    (feed / "SYN_DDL.txt").write_text(DDL, encoding="utf-8", newline="")
    (feed / "SYN_DDL_TestCases.txt").write_text(TESTS, encoding="utf-8", newline="")
    artefacts = SimpleNamespace(files=[feed / "SYN_DDL.txt", feed / "SYN_DDL_TestCases.txt"])
    out = tmp_path / "out"
    block = write_combined(out, "STTM_Syn", [KeptFeed("syn", "PASS", artefacts)], [], config,
                           [("FRD contract", "x")], None)
    return out / "combined", block


@pytest.fixture(scope="module")
def config():
    return load_config(REPO / "config" / "config.yaml")


def test_the_shipped_config_writes_sql_copies(config):
    assert config.combined.sql_editor_copy_extension == ".sql"


def test_each_copy_is_the_txt_byte_for_byte(tmp_path, config):
    folder, block = _combined(tmp_path, config)
    files = block["files"]
    assert files["ddl_sql"] == "STTM_Syn_DDL.sql"
    assert files["ddl_tests_sql"] == "STTM_Syn_DDL_TestCases.sql"
    for kind in ("ddl", "ddl_tests"):
        assert (folder / files[f"{kind}_sql"]).read_bytes() == (folder / files[kind]).read_bytes()
    log = (folder / files["log"]).read_text(encoding="utf-8")
    assert "`STTM_Syn_DDL.sql` | `STTM_Syn_DDL.txt` byte for byte" in log
    assert "the agent never runs it" in log


def test_no_extension_writes_no_copy(tmp_path, config):
    off = config.model_copy(update={"combined": config.combined.model_copy(
        update={"sql_editor_copy_extension": None})})
    folder, block = _combined(tmp_path, off)
    assert not {"ddl_sql", "ddl_tests_sql"} & set(block["files"])
    assert not list(folder.glob("*.sql"))


# -- the link ---------------------------------------------------------------------

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from ui.backend import main  # noqa: E402
from ui.backend import stores as ui_stores  # noqa: E402

ROOT = "/Workspace/Users/someone@synthetic.example/codegen/outputs/codegen-agent-staging"
HOST = "adb-1234567890.12.azuredatabricks.net"
FILES = {"ddl": "STTM Syn_DDL.txt", "ddl_tests": "STTM Syn_DDL_TestCases.txt",
         "ddl_sql": "STTM Syn_DDL.sql", "ddl_tests_sql": "STTM Syn_DDL_TestCases.sql",
         "iig": "STTM Syn_IIG.xlsx", "log": "STTM Syn_LOG.md"}


def _client(monkeypatch, tmp_path, scheme="workspace", host=HOST, copies=True):
    run = tmp_path / "work" / "demo_20261208_120000"
    folder = run / "combined"
    folder.mkdir(parents=True)
    for kind, name in FILES.items():
        if copies or not kind.endswith("_sql"):
            (folder / name).write_bytes(name.encode())
    (run / "CODEGEN_STAGES.json").write_text(json.dumps({"combined": [
        {"sttm": "STTM Syn", "dir": "combined", "files": FILES}]}), encoding="utf-8")
    store = SimpleNamespace(out_root=run, runs={}, failures=[], mode="live",
                            label=run.name, model_usage=[], load_decisions=lambda: {},
                            config=SimpleNamespace(output=SimpleNamespace(
                                app_options=["framework"],
                                app_files=["ddl", "ddl_tests", "iig", "log"],
                                app_assign_ids={})))
    outputs = SimpleNamespace(is_local=scheme == "local", workdir=tmp_path / "work",
                              backend=SimpleNamespace(scheme=scheme, root=ROOT))
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(ui_stores, "get_stores", lambda _config: SimpleNamespace(
        outputs=outputs))
    if host is None:
        monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    else:
        monkeypatch.setenv("DATABRICKS_HOST", host)
    return TestClient(main.app)


def _block(client):
    (block,) = client.get("/api/feeds").json()["combined"]
    return block


def test_the_ddl_and_its_tests_link_to_their_sql_copies(monkeypatch, tmp_path):
    block = _block(_client(monkeypatch, tmp_path))
    assert block["files"] == [FILES["ddl"], FILES["ddl_tests"], FILES["iig"], FILES["log"]]
    base = ("https://adb-1234567890.12.azuredatabricks.net/?o=1234567890#workspace/Users/"
            "someone@synthetic.example/codegen/outputs/codegen-agent-staging/"
            "demo_20261208_120000/combined/")
    assert block["open_in_databricks"] == {
        FILES["ddl"]: base + "STTM%20Syn_DDL.sql",
        FILES["ddl_tests"]: base + "STTM%20Syn_DDL_TestCases.sql"}


def test_the_sql_copies_are_not_listed_for_download(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    assert not [n for n in _block(client)["files"] if n.endswith(".sql")]
    assert client.get("/api/combined/STTM%20Syn_DDL.sql").status_code == 404


@pytest.mark.parametrize("case", ["local outputs", "volume outputs", "no host", "no copies"])
def test_no_link_unless_the_copy_is_in_a_workspace_folder(monkeypatch, tmp_path, case):
    kwargs = {"local outputs": {"scheme": "local"}, "volume outputs": {"scheme": "volume"},
              "no host": {"host": None}, "no copies": {"copies": False}}[case]
    assert "open_in_databricks" not in _block(_client(monkeypatch, tmp_path, **kwargs))


def test_the_url_form():
    assert main.workspace_editor_url("https://adb-7.8.azuredatabricks.net/",
                                     "/Workspace/Users/a@b.c/x y/f.sql") == (
        "https://adb-7.8.azuredatabricks.net/?o=7#workspace/Users/a@b.c/x%20y/f.sql")
    assert main.workspace_editor_url("dbc-1.cloud.databricks.com", "/Workspace/Shared/f.sql") \
        == "https://dbc-1.cloud.databricks.com/#workspace/Shared/f.sql"

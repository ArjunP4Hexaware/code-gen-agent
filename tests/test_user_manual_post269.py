"""post269: the header's "User manual" button downloads a PDF that ships with the App
(public/ -> dist/, built by tools/docs/build_user_manual.py from the manual's .docx), as
the unified console's STTM agent does. Only a PDF ships - never the Word copy."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
NAME = "codegen-agent-user-manual.pdf"
PUBLIC = REPO / "ui" / "frontend" / "public" / NAME
DIST = REPO / "ui" / "frontend" / "dist"


def test_the_pdf_ships_in_public_and_in_the_built_dist():
    assert PUBLIC.read_bytes().startswith(b"%PDF-")
    assert (DIST / NAME).read_bytes() == PUBLIC.read_bytes(), "rebuild: npm run build"
    assert not list(DIST.glob("*.docx")) and not list(PUBLIC.glob("*.docx"))


def test_the_pdf_is_byte_stable_and_carries_no_build_date():
    data = PUBLIC.read_bytes()
    # reportlab's invariant mode: the fixed creation date, no build machine's clock
    dates = set(re.findall(rb"/CreationDate \(D:(\d{8})", data))
    assert dates <= {b"20000101"}, dates


def test_the_header_links_to_it_right_of_the_theme_toggle():
    app = (REPO / "ui" / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert app.index("<ThemeToggle />") < app.index("<ManualLink />")
    link = (REPO / "ui" / "frontend" / "src" / "components" / "ManualLink.tsx").read_text(
        encoding="utf-8")
    assert f'"/{NAME}"' in link


def test_the_app_serves_the_pdf(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEGEN_STATE_DIR", str(tmp_path))
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from ui.backend import main

    if not (DIST / "index.html").exists():
        pytest.skip("no built frontend")
    got = TestClient(main.app).get(f"/{NAME}")
    assert got.status_code == 200
    assert got.headers["content-type"] == "application/pdf"
    assert got.content == PUBLIC.read_bytes()

"""tools/check/drafts.py (2026-12-22): drafts live in the Workspace state folder's
notes/drafts (never git); the names carry their date, so /handoff can give each an age."""

from __future__ import annotations

import datetime as dt
import importlib.util
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "check" / "drafts.py"
_spec = importlib.util.spec_from_file_location("drafts", _PATH)
drafts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(drafts)


def test_the_folder_is_the_state_dirs_notes_drafts(tmp_path):
    app = tmp_path / "app.yaml"
    app.write_text('env:\n  - name: CODEGEN_STATE_DIR\n    value: "workspace:/W/state/cs/"\n')
    assert drafts.drafts_dir(app) == "/W/state/cs/notes/drafts"


def test_age_and_slug_rules():
    assert drafts.age_days("2026-12-08_tester-gatefail.md", dt.date(2026, 12, 22)) == 14
    assert drafts.age_days("notes.md", dt.date(2026, 12, 22)) is None
    assert drafts.SLUG.match("unified-agent-refresh")
    assert not drafts.SLUG.match("Bad Slug") and not drafts.SLUG.match("../x")

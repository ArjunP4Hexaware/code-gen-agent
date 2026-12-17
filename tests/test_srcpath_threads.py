"""``ensure_src_first`` runs on background threads: it must never move a
``sys.path`` entry left (FLAKE_LOG F1, 2026-12-17). No fastapi - d1 runs it."""

from __future__ import annotations

import sys


def test_ensure_src_first_never_moves_an_entry_left(monkeypatch):
    """FLAKE_LOG F1 (2026-12-17): the document parser's start calls
    ensure_src_first on a background thread while another thread's import walks
    sys.path by index; an entry moved left (a duplicate src removed before it)
    made that walk skip site-packages - "No module named 'databricks'" in d1 CI."""
    from codegen import _srcpath

    src = str(_srcpath.SRC)
    before = ["/x", src, "/a", src, "/site-packages"]
    monkeypatch.setattr(sys, "path", list(before))
    _srcpath.ensure_src_first()
    assert sys.path[0] == src
    for i, entry in enumerate(before):
        assert sys.path.index(entry, i) >= i, f"{entry!r} moved left"
    already = list(sys.path)
    _srcpath.ensure_src_first()
    assert sys.path == already            # src first already: no change at all

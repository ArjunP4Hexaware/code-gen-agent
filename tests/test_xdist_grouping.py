"""The xdist groups conftest sets are REAL (2026-12-16).

`pytest -n 4 --dist loadgroup` keeps a module on one worker and the shared-state modules
(`repo_shared_state`) one after another on one worker - only if the test id carries xdist's
`@<group>` suffix. It silently did not for ~7 weeks: conftest's mark came after xdist's
hook (fixed by `tryfirst`), and pytest 9.2 ignores xdist 3.8's id rewrite (xdist #1386;
pyproject caps pytest < 9.2 until xdist >= 3.9 is the floor). Without xdist / loadgroup
this test has nothing to check.
"""

from __future__ import annotations

import os

import pytest


def test_this_test_id_carries_its_xdist_group(request):
    if not os.environ.get("PYTEST_XDIST_WORKER"):
        pytest.skip("not under xdist")
    if not request.config.getvalue("loadgroup"):
        pytest.skip("not --dist loadgroup")
    assert request.node.nodeid.endswith("@test_xdist_grouping"), (
        f"{request.node.nodeid!r}: no xdist group suffix - every test runs as its own unit "
        "(check conftest's tryfirst and the pytest / pytest-xdist versions)")

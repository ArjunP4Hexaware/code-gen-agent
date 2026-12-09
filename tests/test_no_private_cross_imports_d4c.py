"""D4(c) 2026-12-04: no src module imports a private name (`_x`) from another codegen
module - a helper another module needs is public where it is defined. The one exception is
`codegen._build`, a generated build-stamp MODULE (not a name). Tests may still import a
module's private helpers to test them; this guards src/ only."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "check"))
import private_imports  # noqa: E402

ALLOWED = {("codegen", "_build")}


def test_no_src_module_imports_another_modules_private_name():
    found = private_imports.scan([private_imports.SRC])
    offenders = sorted(f"{mod}.{name}" for mod, name in found if (mod, name) not in ALLOWED)
    assert offenders == [], offenders

"""post244 / post245: one FRD + several STTMs -> ONE combined set (docs/acfc/MULTI_STTM_DESIGN.md).

The run's plan, shared by the CLI (``cli._run_pairs``) and the App (``ui.backend.demo``):
each pair (the FRD contract, one STTM contract) skips the FRD feeds ANOTHER STTM maps; a
feed NO STTM maps is reported once; a feed two STTMs map (the design's shape b, one feed's
tables across STTMs) is refused - never a pick - until a real example shows it. The
combined set is named after the FRD (D13).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from codegen.config import Config


@dataclass(frozen=True)
class Plan:
    combined_name: str | None
    skips: list[frozenset[str]]                       # per pair, in order
    uncovered: list[str] = field(default_factory=list)
    doubled: dict[str, list[int]] = field(default_factory=dict)   # feed -> 0-based pairs

    def uncovered_line(self) -> str | None:
        if not self.uncovered:
            return None
        return f"FRD feed(s) no STTM of this run maps: {self.uncovered}"

    def doubled_lines(self) -> list[tuple[int, str]]:
        """(the first pair's 0-based index, the line) per feed two STTMs map."""
        return [(where[0], f"FRD feed {feed!r} is mapped by {len(where)} STTMs (STTM "
                           f"{', '.join(str(i + 1) for i in where)}): one feed across several "
                           "STTMs is not built yet (docs/acfc/MULTI_STTM_DESIGN.md, shape b) "
                           "- not generated")
                for feed, where in self.doubled.items()]


def plan(pairs: list[tuple[Path, Path]], config: Config) -> Plan:
    """The plan for ``pairs`` = [(FRD contract, STTM contract), ...] (2+ pairs)."""
    from codegen.resolve.resolver import feed_coverage
    from codegen.run_artefacts import frd_name

    coverage = []
    for frd_path, sttm_path in pairs:
        try:
            coverage.append(feed_coverage(frd_path, sttm_path, config))
        except ValueError:                      # an invalid contract: its pair reports it
            coverage.append(([], set()))
    by_feed: dict[str, list[int]] = {}
    for i, (_frd_ids, mapped) in enumerate(coverage):
        for feed in mapped:
            by_feed.setdefault(feed, []).append(i)
    frd_ids = list(dict.fromkeys(f for ids, _m in coverage for f in ids))
    uncovered = [f for f in frd_ids if f not in by_feed]
    doubled = {f: i for f, i in by_feed.items() if len(i) > 1 and f in frd_ids}
    skips = [frozenset(f for f in frd_ids if f not in mapped or f in doubled)
             for _ids, mapped in coverage]
    return Plan(frd_name(pairs[0][0]), skips, uncovered, doubled)

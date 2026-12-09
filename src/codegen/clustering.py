"""post241 (a tester's Feedback suggestion, 2026-12-08; Soham's yes 2026-12-09): the data
engineer may choose the liquid-clustering columns of a table instead of the profile's
``CLUSTER BY AUTO``.

No FRD / STTM states clustering keys, so it is a RUN choice, like the orchestrator
(``codegen.orchestrator``): the App's Advanced options or ``generate --cluster-by``,
stored on ``conventions.cluster_columns``. Each line is one rule:

- ``TABLE: COL_A, COL_B`` - that table (its bare name or its three-part name, either
  layer's, the reject table's too) is clustered on those columns;
- ``COL_A, COL_B`` - every table that has ALL of them (the first such line wins).

A table no rule reaches keeps the profile's clause (``cluster_by``, ``CLUSTER BY AUTO``).
Every column must be one of the table's own columns (compared case-blind, written as the
table spells it) - a table rule naming a column the table lacks keeps the profile's
clause and is flagged, never half-applied; so does a column past the table's first
``conventions.cluster_stats_columns`` (Delta has no statistics on it). At most
``conventions.cluster_columns_max`` columns per rule (Databricks: up to four keys).
The clause is the profile's ``cluster_by_columns`` template; a profile without one
refuses the choice with a flag.
No choice = the output is byte-identical to before."""

from __future__ import annotations

import re
from dataclasses import dataclass

from codegen.config import Config

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_TABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,2}$")
CHOSEN = "ddl_cluster_by_chosen"
REFUSED = "ddl_cluster_by_refused"


@dataclass(frozen=True)
class Rule:
    line: str                       # the rule as the engineer wrote it (normalised spaces)
    table: str | None               # None = every table that has all the columns
    columns: tuple[str, ...]


def parse(lines: list[str] | None, max_columns: int | None) -> list[Rule]:
    """The rules of ``lines`` (blank lines skipped). ValueError names the first bad line."""
    rules: list[Rule] = []
    for number, raw in enumerate(lines or [], 1):
        text = " ".join(str(raw).split())
        if not text:
            continue
        table, sep, rest = text.partition(":")
        table = table.strip() if sep else None
        names = [c.strip() for c in (rest if sep else text).split(",")]
        where = f"clustering line {number}"
        if table is not None and not _TABLE.match(table):
            raise ValueError(f"{where}: {table!r} is not a table name (TABLE or "
                             "catalog.schema.TABLE)")
        if not names or any(not c for c in names):
            raise ValueError(f"{where}: name the columns, separated by commas")
        bad = [c for c in names if not _IDENT.match(c)]
        if bad:
            raise ValueError(f"{where}: {', '.join(repr(c) for c in bad)} is not a column "
                             "name (letters, digits, _)")
        if len({c.upper() for c in names}) != len(names):
            raise ValueError(f"{where}: a column is named twice")
        if max_columns is not None and len(names) > max_columns:
            raise ValueError(f"{where}: {len(names)} columns - Databricks clusters a table "
                             f"on at most {max_columns}")
        if table is not None and any(r.table and r.table.upper() == table.upper()
                                     for r in rules):
            raise ValueError(f"{where}: table {table!r} has a rule already")
        rules.append(Rule(text, table, tuple(names)))
    return rules


def with_clustering(config: Config, lines: list[str] | str | None) -> Config:
    """``config`` carrying the run's clustering choice (None / empty = the config's)."""
    if lines is None:
        return config
    if isinstance(lines, str):
        lines = lines.splitlines()
    lines = [" ".join(str(x).split()) for x in lines if str(x).strip()]
    if not lines:
        return config
    parse(lines, config.conventions.cluster_columns_max)          # raises ValueError
    conventions = config.conventions.model_copy(update={"cluster_columns": lines})
    return config.model_copy(update={"conventions": conventions})


def rules_of(config: Config | None) -> list[Rule]:
    if config is None:
        return []
    return parse(config.conventions.cluster_columns, config.conventions.cluster_columns_max)


def _matches(rule: Rule, qualified: str) -> bool:
    name = rule.table.upper()
    full = qualified.upper()
    return full == name or full.rpartition(".")[2] == name


def clause(qualified: str, columns: list[str], default: str | None, profile,
           rules: list[Rule], flags: list[str] | None,
           stats_columns: int | None = None) -> str | None:
    """The CLUSTER BY clause of the table ``qualified`` whose CREATE lists ``columns``
    (in order): a rule's when one reaches it (flagged ``ddl_cluster_by_chosen``), else
    ``default``. A rule that reaches the table but cannot apply - a column the table
    lacks, one past the first ``stats_columns`` (no statistics, so the CREATE would
    fail), a profile with no ``cluster_by_columns`` - keeps ``default``, flagged
    ``ddl_cluster_by_refused``."""
    if not rules:
        return default
    have = {c.upper(): c for c in columns}
    rule = next((r for r in rules if r.table and _matches(r, qualified)), None)
    if rule is None:
        rule = next((r for r in rules if r.table is None
                     and all(c.upper() in have for c in r.columns)), None)
        if rule is None:
            return default
    position = {c.upper(): i for i, c in enumerate(columns, 1)}
    missing = [c for c in rule.columns if c.upper() not in have]
    late = [c for c in rule.columns if stats_columns is not None
            and position.get(c.upper(), 0) > stats_columns]
    template = getattr(profile, "cluster_by_columns", None)
    why = (f"names column(s) {', '.join(missing)} the table does not have" if missing
           else f"names column(s) {', '.join(late)} after the table's first {stats_columns} "
                "(Delta collects statistics on those only; the CREATE would fail)" if late
           else "this conventions profile writes no chosen columns" if template is None
           else "")
    kept = default or "no CLUSTER BY"
    if why:
        if flags is not None:
            flags.append(f"{REFUSED}:{qualified} — the run's clustering choice "
                         f"'{rule.line}' {why}; {kept} kept")
        return default
    chosen = template.format(columns=", ".join(have[c.upper()] for c in rule.columns))
    if flags is not None:
        flags.append(f"{CHOSEN}:{qualified} — {chosen}: the data engineer's run choice "
                     f"'{rule.line}' (in place of {kept})")
    return chosen


def unmatched(rules: list[Rule], flags: list[str]) -> list[Rule]:
    """The rules no table of the run reached (read from the feeds' gate flags, which
    quote each rule's line): a table name no feed defines, columns no table has."""
    ours = [f for f in flags if f.startswith((CHOSEN + ":", REFUSED + ":"))]
    return [r for r in rules if not any(f"'{r.line}'" in f for f in ours)]


__all__ = ["CHOSEN", "REFUSED", "Rule", "clause", "parse", "rules_of", "unmatched",
           "with_clustering"]

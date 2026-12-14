"""The shadow resolver: READER_GENERALIZATION Phase 2 (docs/acfc/READER_GENERALIZATION.md §3
Steps B-D) for the single-value FRD fields - format, delimiter, frequency.

From the FRD's statements (`codegen.statements`, Phase 1) it builds a second set of values
beside today's reader, using only data:
- Step B, fields as vocabulary: `shadow_reader.fields` in config names each field's value
  TYPE and the label lists that state it (today's reader's own lists, by config path).
  A statement states a field when the last label of its path is one of those labels and
  its value passes the type's validator.
- Step C, one binding: every statement keeps its scope; a scope binds to a feed by identity
  evidence (feed name, file patterns, tables, requirement ids) - unique or not at all. With
  one feed every scope binds to it. Never by elimination.
- Step D, one conflict policy: for each (feed, field) the bound candidates' values, compared
  case-folded and whitespace-collapsed: one -> the value + its statements (the citation);
  several -> a conflict listing them; none -> unstated. Candidates no scope binds make the
  field `unbound`, never a guess.

Nothing on the run path imports this module: it changes no output. Its users are
tools/check/reach/shadow_diff.py (today's contract vs the shadow, counts only) and its
tests. Values carry document text: they stay in memory, never in a report or the repo.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from codegen.statements import Scope, Statement, norm

_SKIP_PATH = re.compile(r"^\[\d+\]$|^<>$")      # a list line / a token: not a label


@dataclass(frozen=True)
class Candidate:
    field: str
    value: str
    statement: Statement


@dataclass(frozen=True)
class ShadowValue:
    """One (feed, field) the shadow decided. ``status``: value | conflict | none | unbound."""
    feed: int
    field: str
    status: str
    value: str | None
    candidates: tuple[Candidate, ...] = ()

    @property
    def values(self) -> list[str]:
        """The distinct candidate values, first-seen order."""
        seen: dict[str, str] = {}
        for c in self.candidates:
            seen.setdefault(norm(c.value), c.value)
        return list(seen.values())


def _label_key(text: str) -> str:
    """Labels compare as today's reader compares them (case, whitespace, trailing colon)."""
    from codegen.extract.frd_docx import normalize_label

    return normalize_label(text)


def config_path(config, dotted: str):
    """``extractor.frd.labels.frequency`` -> that config value (attributes, then keys)."""
    node = config
    for part in dotted.split("."):
        if isinstance(node, dict):
            if part not in node:
                raise KeyError(f"shadow_reader: no config value at {dotted!r} ({part!r})")
            node = node[part]
        elif hasattr(node, part):
            node = getattr(node, part)
        else:
            raise KeyError(f"shadow_reader: no config value at {dotted!r} ({part!r})")
    return node


def field_labels(config) -> dict[str, set[str]]:
    """Each shadow field -> the normalised labels that state it."""
    out: dict[str, set[str]] = {}
    for name, spec in config.shadow_reader.fields.items():
        labels: set[str] = set()
        for dotted in spec.labels:
            value = config_path(config, dotted)
            items = [value] if isinstance(value, str) else list(value or [])
            labels.update(_label_key(v) for v in items if str(v).strip())
        out[name] = labels
    return out


# ------------------------------------------------------------------ Step B: types


class _Types:
    """One validator per value type; each returns the value or None (not this type).
    Each type is read by the reader the run path already uses for it (pipeline rules:
    one reader per value type) - `resolve.gapfill.is_format_text` (format tokens),
    `resolve.gapfill.delimiter_reading` (the ONE character a value names) and
    `metadata_template.frequency_token` (the ONE cadence a text names, post210)."""

    def __init__(self, config):
        frd = config.extractor.frd
        self.blank = {_label_key(b) for b in frd.blank_values}
        self.pointers = [p.lower() for p in frd.pointer_phrases]
        self.format_tokens = list(frd.format_tokens)
        self.delimiter_words = dict(config.extractor.delimiter_words)
        self.max_chars = config.shadow_reader.max_value_chars

    def _plain(self, value: str, lines_ok: bool = False) -> str | None:
        text = value.strip()
        if not text or ("\n" in text and not lines_ok):
            return None
        if any(len(line.strip()) > self.max_chars for line in text.splitlines()):
            return None                      # a line that long is a sentence
        if _label_key(text) in self.blank:
            return None
        lowered = text.lower()
        if any(p in lowered for p in self.pointers):
            return None
        return text

    def format(self, value: str) -> str | None:
        from codegen.resolve.gapfill import is_format_text

        text = self._plain(value)
        return text if text is not None and is_format_text(text, self.format_tokens) else None

    def delimiter(self, value: str) -> str | None:
        text = self._plain(value)
        return text if text is not None and self.delimiter_char(text) is not None else None

    def delimiter_char(self, text: str | None) -> str | None:
        from codegen.resolve.gapfill import delimiter_reading

        return delimiter_reading(text, self.delimiter_words)

    def key(self, kind: str, text: str | None) -> str:
        """How two values of a type compare: a delimiter by the character it names
        (pipeline rules: "compare delimiters as characters"), a cadence by its token, the
        rest case-folded."""
        if kind == "delimiter":
            char = self.delimiter_char(text)
            if char is not None:
                return char
        if kind == "cadence":
            token = self.cadence_token(text)
            if token is not None:
                return token
        if kind == "format":
            named = self.format_words(text)
            if named:
                return " ".join(named)
        return norm(text or "")

    def format_words(self, text: str | None) -> list[str]:
        """The ``extractor.frd.format_tokens`` a text names, sorted (".csv" == "CSV")."""
        lowered = (text or "").lower()
        return sorted({t.lower() for t in self.format_tokens if re.search(
            r"(?<![a-z0-9])" + re.escape(t.lower()) + r"(?![a-z0-9])", lowered)})

    @staticmethod
    def cadence_token(text: str | None) -> str | None:
        from codegen.metadata_template import frequency_token

        return frequency_token(text) if text else None

    def cadence(self, value: str) -> str | None:
        """A cadence: a text (lines too - the reader takes the leading token) that names
        ONE frequency token."""
        text = self._plain(value, lines_ok=True)
        return text if text is not None and self.cadence_token(text) is not None else None


def reads_as(kind: str, text: str | None, config) -> bool:
    """Whether a value is one of ``kind`` by the type's reader (blank / pointer = no)."""
    return bool(text) and getattr(_Types(config), kind)(str(text)) is not None


def candidates(statements: Iterable[Statement], config) -> list[Candidate]:
    """Every statement that states a shadow field (Step B), in document order."""
    labels = field_labels(config)
    types = _Types(config)
    out: list[Candidate] = []
    for s in statements:
        path = [p for p in s.path if not _SKIP_PATH.match(p)]
        if not path or len(path) != len(s.path):
            continue                       # a list line / token restates its cell's value
        last = _label_key(path[-1])
        for name, spec in config.shadow_reader.fields.items():
            if last not in labels[name]:
                continue
            value = getattr(types, spec.type)(s.value)
            if value is not None:
                out.append(Candidate(name, value, s))
    return out


# ------------------------------------------------------------------ Step C: binding


def feed_identities(contract: dict) -> list[set[str]]:
    """Per feed of an FRD contract (its JSON), the names that identify it."""
    out = []
    for feed in contract.get("feeds") or []:
        names = [feed.get("feed_name") or ""]
        names += feed.get("file_name_patterns") or []
        names += feed.get("requirement_ids") or []
        for layer in ("stage_target", "standard_target"):
            names += (feed.get(layer) or {}).get("tables") or []
        out.append({norm(n) for n in names if isinstance(n, str) and norm(n)})
    return out


def bind(scopes: Sequence[Scope], identities: Sequence[set[str]]) -> dict[str, int | None]:
    """Scope id -> the feed index it binds to, or None. One feed: every scope binds to it.
    Several: a scope binds to the ONE feed its identity evidence names; none or several
    -> unbound (never by elimination)."""
    if len(identities) == 1:
        return {s.id: 0 for s in scopes}
    out: dict[str, int | None] = {}
    for scope in scopes:
        evidence = {norm(e) for e in scope.evidence if norm(e)}
        hits = [i for i, names in enumerate(identities) if evidence & names]
        out[scope.id] = hits[0] if len(hits) == 1 else None
    return out


# ------------------------------------------------------------------ Step D: conflicts


def resolve(scopes: Sequence[Scope], statements: Iterable[Statement], identities:
            Sequence[set[str]], config) -> list[ShadowValue]:
    """Every (feed, field) of the shadow: value / conflict / none / unbound."""
    found = candidates(statements, config)
    binding = bind(scopes, identities)
    types = _Types(config)
    out: list[ShadowValue] = []
    for feed in range(len(identities)):
        for name, spec in config.shadow_reader.fields.items():
            mine = tuple(c for c in found if c.field == name
                         and binding.get(c.statement.scope) == feed)
            loose = tuple(c for c in found if c.field == name
                          and binding.get(c.statement.scope) is None)
            distinct = {types.key(spec.type, c.value) for c in mine}
            if len(distinct) == 1:
                out.append(ShadowValue(feed, name, "value", mine[0].value, mine))
            elif distinct:
                out.append(ShadowValue(feed, name, "conflict", None, mine))
            elif loose:
                out.append(ShadowValue(feed, name, "unbound", None, loose))
            else:
                out.append(ShadowValue(feed, name, "none", None))
    return out


def shadow_frd(frd: Path, contract: dict, config) -> list[ShadowValue]:
    """The shadow's values for one FRD (.docx), bound to the feeds of today's contract."""
    from codegen.statements import frd_statements

    scopes, statements = frd_statements(Path(frd))
    return resolve(scopes, statements, feed_identities(contract), config)


# ------------------------------------------------------------------ the comparison

KINDS = ("equal", "both_none", "differ", "old_only", "shadow_only", "conflict", "unbound")


def compare(old: str | None, new: ShadowValue, config) -> str:
    """How today's value and the shadow's compare (one of KINDS); values of a type
    compare as the type does (a delimiter by its character)."""
    kind = config.shadow_reader.fields[new.field].type
    types = _Types(config)
    old_text = old if isinstance(old, str) and old.strip() else None
    if new.status == "conflict":
        return "conflict"
    if new.status == "unbound":
        return "unbound" if old_text is None or types.key(kind, old_text) not in {
            types.key(kind, v) for v in new.values} else "equal"
    if new.status == "none":
        return "both_none" if old_text is None else "old_only"
    if old_text is None:
        return "shadow_only"
    return "equal" if types.key(kind, old_text) == types.key(kind, new.value) else "differ"

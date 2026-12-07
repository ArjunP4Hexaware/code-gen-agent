"""FRD gap handling — the fallback chain shared by the layout stage (the
`needs_layout` dialog) and the contract resolver (the CLI path).

Per field, when the FRD is silent:

* file format   ← STTM meta row ("File Format"), then the VDD FILES sheet
* delimiter     ← the same chain
* stage load strategy    ← STTM meta row "Load Strategy" when it states one
                            per layer, then the FAQ ``load_mode``
* standard load strategy ← STTM meta row only when stated per layer
* domain / subdomain      stay FRD-only (blank-and-flag if unstated)
* stage catalog / schema / tables: the STTM stage band is authoritative;
  never asked.

Every fill carries a provenance flag naming the source cell. Disagreement
between sources, or an ambiguous single source (one "Load Strategy" with no
layer, several VDD files of different formats), is a QUESTION for the
person — never a silent choice.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from codegen.layout.discover import normalize

LOAD_STRATEGIES = ("Truncate and Load", "Append", "Upsert")
_TRAILING_PARENTHETICAL = re.compile(r"\s*\([^()]*\)\s*$")
# FAQ load_mode vocabulary -> LoadStrategy literal (inverse of faq._LOAD_STRATEGY_TO_MODE).
_LOAD_MODE_TO_STRATEGY = {
    "truncate_and_load": "Truncate and Load",
    "append": "Append",
    "merge_on_keys": "Upsert",
    "upsert": "Upsert",
}


@dataclass(frozen=True)
class Statement:
    """One document's statement of a field: the value, which document, the cell."""

    value: str
    source: str      # "STTM" | "VDD" | "FRD" | "FAQ" | "user"
    cell: str


def strategy_reading(text: str | None, synonyms: dict[str, str], *,
                     leading: bool = False) -> tuple[str | None, str]:
    """post199: THE load-strategy reader for every document and answer -
    ``(strategy, rest)``: the text as one of LOAD_STRATEGIES or a spelling of
    ``extractor.frd.load_strategy_synonyms`` (the ONE alias table, config), compared
    with :func:`normalize` (punctuation-free), as written or without a trailing
    parenthetical ("Truncate & Load (delete ...)"); with ``leading`` (post196, a Load
    Type block line) also a text that STARTS with one ("Upsert using keys A" ->
    Upsert, rest "using keys A"). ``(None, "")`` otherwise."""
    if not text or not normalize(text):
        return None, ""
    known = {normalize(literal): literal for literal in LOAD_STRATEGIES}
    known.update({normalize(k): v for k, v in (synonyms or {}).items()})
    stripped = _TRAILING_PARENTHETICAL.sub("", text).strip()
    for candidate in dict.fromkeys([text, stripped]):
        if normalize(candidate) in known:
            return known[normalize(candidate)], ""
    if leading:
        words = text.split()
        for spelling in sorted(known, key=len, reverse=True):
            for count in range(1, len(words)):
                if normalize(" ".join(words[:count])) == spelling:
                    return known[spelling], " ".join(words[count:])
    return None, ""


def canonical_strategy(text: str | None, synonyms: dict[str, str]) -> str | None:
    """A LoadStrategy literal for any spelling the config's alias table knows, else
    None (post199: the table is config, ``extractor.frd.load_strategy_synonyms``)."""
    return strategy_reading(text, synonyms)[0]


def parse_load_strategy_text(text: str | None, markers: dict[str, list[str]],
                             synonyms: dict[str, str]) -> dict[str, str]:
    """Parse an STTM "Load Strategy" cell.

    ``{"stage": v, "standard": v}`` when the text states one per layer
    ("STG: Append; STD: Upsert"), ``{"any": v}`` when it states ONE value
    with no layer ("Append" — ambiguous: the person says which layer), ``{}``
    when nothing parses. ``markers`` = extractor.frd.target_schema_markers.
    """
    if not text:
        return {}
    marker_layer = {normalize(m): layer for layer, words in markers.items() for m in words}
    out: dict[str, str] = {}
    unlabelled: list[str] = []
    for segment in re.split(r"[;\n]+", text):
        segment = segment.strip()
        if not segment:
            continue
        match = re.match(r"^\s*([A-Za-z][A-Za-z ()]{0,20}?)\s*[:=\-]\s*(.+)$", segment)
        layer = marker_layer.get(normalize(match.group(1))) if match else None
        if match and layer:
            value = canonical_strategy(match.group(2), synonyms)
            if value:
                out[layer] = value
            continue
        value = canonical_strategy(segment, synonyms)
        if value:
            unlabelled.append(value)
    if out:
        return out
    if len(set(unlabelled)) == 1:
        return {"any": unlabelled[0]}
    return {}


def strategy_from_faq(faq) -> Statement | None:
    """The FAQ's load_mode as a stage load strategy, when answered."""
    answer = getattr(faq, "load_mode", None)
    if answer is None or answer.source == "unknown":
        return None
    literal = _LOAD_MODE_TO_STRATEGY.get(str(answer.value))
    if literal is None:
        return None
    return Statement(literal, "FAQ", f"load_mode = {answer.value!r} (source: {answer.source})")


def delimiter_in_format(text: str | None, words: dict[str, str]) -> str | None:
    """The delimiter a FORMAT cell names in so many words (Chunk B): "<word>
    delimited / separated" ("Pipe delimited (|)", "CSV, comma delimited",
    "tab-delimited") through ``extractor.delimiter_words``, else a character
    in parentheses right after "delimited" - never a stray comma of the
    sentence ("Fixed width, 120 bytes" names none)."""
    if not text or not words:
        return None
    named = re.search(r"\b(" + "|".join(re.escape(w) for w in words) + r")\s*-?\s*"
                      r"(?:delimited|separated|delimiter)\b", text, re.IGNORECASE)
    if named:
        return words[named.group(1).lower()]
    quoted = re.search(r"delimit\w*\s*\(\s*([|,;^~:])\s*\)", text, re.IGNORECASE)
    return quoted.group(1) if quoted else None


_DELIMITER_CHARS = "|,;^~:"
_SENTENCE_PUNCT = ",;:"


def delimiter_reading(text: str | None, words: dict[str, str]) -> str | None:
    """post204: THE reader of a stated delimiter value (a delimiter cell, an STTM meta
    row, an answer, either side of an agreement check) - the ONE character it names:
    a single character as is, ``\\t``, every ``extractor.delimiter_words`` word and every
    delimiter character it holds ("Pipe (|)", "pipe|", "csv, comma delimited") - when
    they all name ONE character; None when it names none ("File Data Ingestion"), or two
    ("Comma or pipe" - never a pick). A ``, ; :`` followed by a space or ending the text
    is the sentence's punctuation, never a delimiter ("Fixed width, 120 bytes")."""
    if text is None or text == "":
        return None
    if len(text) == 1:
        return text
    t = text.strip()
    if len(t) == 1:
        return t
    if t.lower() == "\\t":
        return "\t"
    found = {words[w] for w in re.findall(r"[a-z]+", t.lower()) if w in (words or {})}
    for i, c in enumerate(t):
        if c not in _DELIMITER_CHARS:
            continue
        following = t[i + 1] if i + 1 < len(t) else ""
        if c in _SENTENCE_PUNCT and (not following or following.isspace()):
            continue
        found.add(c)
    return found.pop() if len(found) == 1 else None


def is_format_text(text: str | None, tokens: list[str]) -> bool:
    """Round 7: a 'format' cell states a FILE FORMAT only when it names one of
    ``extractor.frd.format_tokens`` as a whole word ("File Data Ingestion" names
    none — an ingestion type). An empty token list keeps the old reading
    (every cell counts)."""
    if not text or not text.strip():
        return False
    if not tokens:
        return True
    return any(re.search(r"(?<![a-z0-9])" + re.escape(t.lower()) + r"(?![a-z0-9])",
                         text.lower()) for t in tokens)


def implied_format_delimiter(file_format: str | None, formats: dict[str, str]) -> str | None:
    """post235: the delimiter a file-format cell implies through
    ``extractor.format_delimiters`` - the cell as a whole ("csv", "PSV"), a leading dot
    dropped (".csv", a tester's FRD). Deliberately NOT :func:`format_delimiter`: that
    also reads delimiter words inside free text ("txt (pipe delimited |)"), which would
    override a blank answer (post170) - a separate decision."""
    key = (file_format or "").strip().lower()
    return formats.get(key[1:] if key.startswith(".") else key)


def format_delimiter(text: str | None, words: dict[str, str],
                     formats: dict[str, str] | None = None) -> str | None:
    """The delimiter a format statement implies: a format name ("csv", "PSV";
    ``extractor.format_delimiters``, post204), a bare delimiter word ("pipe"), or
    "<word> delimited" — None when it names none ("Delimited", "Fixed Width",
    "File Data Ingestion")."""
    if not text:
        return None
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in (formats or {}):
            return formats[word]
    if text.strip().lower() in words:
        return words[text.strip().lower()]
    return delimiter_in_format(text, words)


def _delimiter_of(text: str, words: dict[str, str]) -> str | None:
    """The delimiter character a value states - :func:`delimiter_reading` (post204: was
    its own narrower reading, so '|' and 'Pipe (|)' disagreed in an agreement check)."""
    return delimiter_reading(text, words)


def same_value(a: str | None, b: str | None, words: dict[str, str] | None = None) -> bool:
    """Agreement as the cross-checks judge it: equal or one contains the other.

    post113 (codeflow audit #8): a punctuation-only value ('|', ',') normalizes to
    '' — it used to disagree with an identical value, and to "agree" with any
    other ('' is in every string). Such a value is compared as written, or, with
    ``words`` (``extractor.delimiter_words``), as the delimiter character each
    side states ('|' = 'Pipe' = 'pipe delimited', never ',')."""
    na, nb = normalize(a), normalize(b)
    if not na or not nb:
        ta, tb = str(a or "").strip(), str(b or "").strip()
        if not ta or not tb:
            return False
        if words:
            da, db = _delimiter_of(ta, words), _delimiter_of(tb, words)
            if da is not None or db is not None:
                return da == db
        return ta == tb
    return na == nb or na in nb or nb in na


_BARE_EXTENSION_RE = re.compile(r"^\.?[A-Za-z0-9]{2,5}$")


def is_extension_only(value: str | None) -> bool:
    """True for a "file format" cell that names only a file EXTENSION
    (".dat", ".txt") — it says how the file is named, not how it is laid
    out."""
    text = (value or "").strip()
    return text.startswith(".") and bool(_BARE_EXTENSION_RE.match(text))


def format_statements(statements: list[Statement]) -> list[Statement]:
    """File-format statements worth comparing (M9.0): an extension-only cell
    (the real pair-1 STTM reads ".dat") is set aside whenever another
    document states a format — it cannot disagree with "Fixed Width". When it
    is the ONLY statement it stays (the last resort, as before)."""
    real = [s for s in statements if not is_extension_only(s.value)]
    return real or statements


def distinct(statements: list[Statement],
             words: dict[str, str] | None = None) -> list[Statement]:
    """Statements with pairwise-different values (first spelling kept); ``words``
    as in ``same_value``."""
    out: list[Statement] = []
    for s in statements:
        if not any(same_value(s.value, o.value, words) for o in out):
            out.append(s)
    return out


# The answers-file keys of a target the STTM leaves blank (first ACFC run):
# the extractor reports a held-back feed with one of these (NEEDS_ANSWERS),
# the layout stage writes the answer into the FRD feed, and the extractor's
# FRD link then reads it (flag sttm_target_missing).
TARGET_KEY_RE = re.compile(
    r"^feeds\[\d+\]\.(stage|standard)_target\.(schema|tables|catalog)$")


def blank_sheet_feed_name(sheet: str) -> str:
    """The feed a mapping sheet whose TableName cells are ALL blank stands
    for, named after the sheet (``MAPPING-VC_X`` -> ``VC_X``): the layout
    stage derives it, the extractors pair the sheet back to it by this name."""
    return re.sub(r"^mapping[-_ ]*", "", sheet.strip(), flags=re.IGNORECASE) or sheet.strip()


def fill_flag(field: str, statement: Statement) -> str:
    return (f"frd_unstated:{field} source_used:{statement.source} {statement.cell}: "
            f"{statement.value!r}")


__all__ = [
    "LOAD_STRATEGIES",
    "Statement",
    "canonical_strategy",
    "delimiter_in_format",
    "distinct",
    "fill_flag",
    "format_delimiter",
    "format_statements",
    "is_extension_only",
    "is_format_text",
    "parse_load_strategy_text",
    "same_value",
    "strategy_from_faq",
]

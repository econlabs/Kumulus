"""Free-text helpers: case-insensitive regex matching, the sentence around a match, accent folding.

All phrase lists in rules.json are regular expressions. They are compiled once (cached) and always matched
case-insensitively and per line, so a pattern like ``^thanks`` works on every line of a message.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Iterable


@lru_cache(maxsize=None)
def rx(pattern: str) -> re.Pattern:
    """Compile a pattern case-insensitively and in multiline mode; cached, because the same phrase lists
    are matched against every message of every claim."""
    return re.compile(pattern, re.IGNORECASE | re.MULTILINE)


def first_match(patterns: Iterable[str], text: str | None) -> re.Match | None:
    """Return the match of the first pattern (in list order) that occurs in ``text``, or None.

    The order matters where a list goes from specific to general: the first hit is the one quoted as evidence.
    """
    if not text:
        return None
    for p in patterns:
        m = rx(p).search(text)
        if m:
            return m
    return None


def matches_any(patterns: Iterable[str], text: str | None) -> bool:
    """True if at least one of the patterns occurs in ``text``."""
    return first_match(patterns, text) is not None


def snippet(text: str, m: re.Match | None, width: int = 70) -> str:
    """Return the sentence around a regex match, used as the quoted evidence for a flag or a signal.

    Takes up to ``width`` characters on each side of the match, then trims to the nearest sentence or line
    boundary inside that window, and collapses whitespace.
    """
    if not m:
        return ""
    start = max(0, m.start() - width)
    end = min(len(text), m.end() + width)
    # Move the left edge to just after the last full stop or line break before the match, if there is one.
    left = max(text.rfind(".", start, m.start()), text.rfind("\n", start, m.start()))
    if left != -1:
        start = left + 1
    # Move the right edge to the first full stop or line break after the match, if there is one.
    right_candidates = [i for i in (text.find(".", m.end(), end), text.find("\n", m.end(), end)) if i != -1]
    if right_candidates:
        end = min(right_candidates) + 1
    return " ".join(text[start:end].split())


def clean(value):
    """Strip strings and turn empty strings into None; other values pass through unchanged.

    The export has empty cells as '' in CSV and as None in xlsx; after ``clean`` both are None.
    """
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def fold(text: str | None) -> str:
    """Lower-case and strip accents, e.g. 'Hadžić' -> 'hadzic', so names compare across spellings."""
    if not text:
        return ""
    # NFKD splits 'ž' into 'z' plus a combining caron; dropping the combining marks leaves the base letter.
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()

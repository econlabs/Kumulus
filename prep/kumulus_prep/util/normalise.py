"""Identifiers and amounts in the form the matcher compares them.

The export spells the same thing in many ways: plates with or without dashes and spaces, phone numbers
with +49 or 0, names with or without accents, amounts with thousands separators. These helpers reduce
each to one canonical form. ``osa_distance`` measures how far two plates are apart, so a plate the voice
agent misheard by one character still finds its policy (SPEC P12: "one character differs").
"""

from __future__ import annotations

import re

from .text import clean, fold


def to_int(value) -> int | None:
    """Read an integer from a cell that may hold an int, a float, '1,250' or nothing; None if unreadable."""
    value = clean(value)
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    try:
        return int(float(str(value).replace(",", "")))
    except ValueError:
        return None


def norm_plate(value) -> str | None:
    """Plate in canonical form: upper case, only letters (incl. umlauts) and digits ('m-ax 1743e' -> 'MAX1743E')."""
    value = clean(value)
    return re.sub(r"[^A-Z0-9ÄÖÜ]", "", str(value).upper()) if value else None


def norm_phone(value) -> str | None:
    """Phone number as digits only, or None if there are none."""
    value = clean(value)
    digits = re.sub(r"\D", "", str(value)) if value else ""
    return digits or None


def norm_email(value) -> str | None:
    """E-mail address in lower case; None for anything without an '@'."""
    value = clean(value)
    return str(value).lower() if value and "@" in str(value) else None


def norm_name(value) -> str | None:
    """Name folded (lower case, no accents) with single spaces, e.g. ' Emma  Hofmann' -> 'emma hofmann'."""
    value = clean(value)
    return re.sub(r"\s+", " ", fold(value)).strip() if value else None


# German plates: district (1-3 letters), letters (1-2), digits (1-4), optional 'E' for electric cars.
PLATE_RX = re.compile(r"\b([A-Za-zÄÖÜäöü]{1,3})-([A-Za-z]{1,2}) ?(\d{1,4}E?)\b")


def plates_in(text: str | None) -> list[str]:
    """Find German plates like 'M-AX 1743E' or 'm-J 4279' in free text, returned normalised."""
    if not text:
        return []
    return [norm_plate(f"{a}{b}{c}") for a, b, c in PLATE_RX.findall(text)]


def osa_distance(a: str, b: str) -> int:
    """Optimal string alignment distance: Levenshtein plus swaps of two neighbouring characters.

    'MJG8991' vs 'MJK8991' is 1 (one character differs); 'MAX1743' vs 'MXA1743' is 1 (two swapped).
    """
    la, lb = len(a), len(b)
    # d[i][j] = distance between the first i characters of a and the first j characters of b.
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            # Deletion, insertion or substitution ...
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            # ... or a transposition of the last two characters.
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[la][lb]


def eur(value: str | None) -> float | None:
    """Read a euro amount captured from a text ('3,860' or '3860.50'); None if it isn't a number."""
    if not value:
        return None
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def fmt_eur(value: float | None) -> str:
    """Format an amount for a message or a reason: '€3,860', or '€3,860.50' when there are cents; '?' if unknown."""
    if value is None:
        return "?"
    return f"€{value:,.0f}" if float(value).is_integer() else f"€{value:,.2f}"


def district_of(location: str | None, aliases: dict[str, str]) -> str | None:
    """The district of a location 'street, district' under its canonical name ('Messestadt Riem' -> 'Riem')."""
    if not location:
        return None
    district = location.rsplit(",", 1)[-1].strip()
    return aliases.get(district, district)

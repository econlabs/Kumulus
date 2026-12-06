"""Small shared helpers: config, regex matching, normalisation, dates and working days."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Iterable

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEFAULT_RULES = Path(__file__).resolve().parent.parent / "rules.json"


DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config.yaml"


def load_config(path: str | Path | None = None) -> dict:
    """config.yaml: numbers, switches and the case setting (SPEC I12)."""
    import yaml
    with open(path or DEFAULT_CONFIG, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_rules(path: str | Path | None = None, config: str | Path | dict | None = None) -> dict:
    """rules.json merged with config.yaml. The code keeps reading rules["snapshot"], rules["calendar"] and
    rules["thresholds"]; their values come only from config.yaml."""
    with open(path or DEFAULT_RULES, encoding="utf-8") as fh:
        rules = json.load(fh)
    cfg = config if isinstance(config, dict) else load_config(config)
    for key in ("snapshot", "calendar", "thresholds"):
        if key in rules:
            raise ValueError(f"rules.json must not contain '{key}'; it lives in config.yaml")
    case = cfg["case"]
    rules["snapshot"] = {"at": case["snapshot"], "workday_start": case["workday_start"],
                         "handler": case["handler"], "timezone": case["timezone"]}
    rules["calendar"] = cfg["calendar"]
    overlap = set(cfg["handbook"]) & set(cfg["decisions"])
    if overlap:
        raise ValueError(f"config.yaml names {sorted(overlap)} twice")
    rules["thresholds"] = {**cfg["handbook"], **cfg["decisions"]}
    rules["config"] = {"handbook": sorted(cfg["handbook"]), "decisions": sorted(cfg["decisions"])}
    return rules


# ---------------------------------------------------------------------------
# Regex helpers (all patterns are case-insensitive)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=None)
def rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE | re.MULTILINE)


def first_match(patterns: Iterable[str], text: str | None) -> re.Match | None:
    if not text:
        return None
    for p in patterns:
        m = rx(p).search(text)
        if m:
            return m
    return None


def matches_any(patterns: Iterable[str], text: str | None) -> bool:
    return first_match(patterns, text) is not None


def snippet(text: str, m: re.Match | None, width: int = 70) -> str:
    """Return the sentence-ish context around a regex match."""
    if not m:
        return ""
    start = max(0, m.start() - width)
    end = min(len(text), m.end() + width)
    # expand to sentence boundaries where possible
    left = max(text.rfind(".", start, m.start()), text.rfind("\n", start, m.start()))
    if left != -1:
        start = left + 1
    right_candidates = [i for i in (text.find(".", m.end(), end), text.find("\n", m.end(), end)) if i != -1]
    if right_candidates:
        end = min(right_candidates) + 1
    return " ".join(text[start:end].split())


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------


def clean(value):
    """Strip strings and turn empty strings into None."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def to_int(value) -> int | None:
    value = clean(value)
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    try:
        return int(float(str(value).replace(",", "")))
    except ValueError:
        return None


def parse_ts(value) -> datetime | None:
    value = clean(value)
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(second=0, microsecond=0)
    if isinstance(value, date):
        return datetime.combine(value, time())
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    raise ValueError(f"Unparseable timestamp: {value!r}")


def parse_date(value) -> date | None:
    ts = parse_ts(value)
    return ts.date() if ts else None


def iso(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%dT%H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def fold(text: str | None) -> str:
    """Lower-case and strip accents, e.g. 'Hadžić' -> 'hadzic'."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def norm_plate(value) -> str | None:
    value = clean(value)
    return re.sub(r"[^A-Z0-9ÄÖÜ]", "", str(value).upper()) if value else None


def norm_phone(value) -> str | None:
    value = clean(value)
    digits = re.sub(r"\D", "", str(value)) if value else ""
    return digits or None


def norm_email(value) -> str | None:
    value = clean(value)
    return str(value).lower() if value and "@" in str(value) else None


def norm_name(value) -> str | None:
    value = clean(value)
    return re.sub(r"\s+", " ", fold(value)).strip() if value else None


PLATE_RX = re.compile(r"\b([A-Za-zÄÖÜäöü]{1,3})-([A-Za-z]{1,2}) ?(\d{1,4}E?)\b")


def plates_in(text: str | None) -> list[str]:
    """Find German plates like 'M-AX 1743E' or 'm-J 4279' in free text (normalised)."""
    if not text:
        return []
    return [norm_plate(f"{a}{b}{c}") for a, b, c in PLATE_RX.findall(text)]


def osa_distance(a: str, b: str) -> int:
    """Optimal string alignment distance (Levenshtein + adjacent transpositions)."""
    la, lb = len(a), len(b)
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[la][lb]


def eur(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def fmt_eur(value: float | None) -> str:
    if value is None:
        return "?"
    return f"€{value:,.0f}" if float(value).is_integer() else f"€{value:,.2f}"


# ---------------------------------------------------------------------------
# Dates and working days
# ---------------------------------------------------------------------------

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
                "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30}


def number(token: str) -> int | None:
    token = token.lower()
    if token.isdigit():
        return int(token)
    return NUMBER_WORDS.get(token)


def next_weekday(after: datetime, weekday_name: str, include_same_day: bool = True) -> date:
    target = WEEKDAYS.index(weekday_name.lower())
    delta = (target - after.weekday()) % 7
    if delta == 0 and not include_same_day:
        delta = 7
    return (after + timedelta(days=delta)).date()


def parse_day_month(text: str, year: int) -> date | None:
    """'22 July' -> date(year, 7, 22)."""
    m = re.match(r"(\d{1,2}) (\w+)", text.strip())
    if not m or m.group(2).lower() not in MONTHS:
        return None
    return date(year, MONTHS.index(m.group(2).lower()) + 1, int(m.group(1)))


@dataclass
class WorkCalendar:
    working_weekdays: tuple[int, ...]
    holidays: frozenset[date]

    @classmethod
    def from_rules(cls, rules: dict) -> "WorkCalendar":
        cal = rules.get("calendar", {})
        return cls(tuple(cal.get("working_weekdays", [0, 1, 2, 3, 4])),
                   frozenset(parse_date(h) for h in cal.get("holidays", [])))

    def is_working_day(self, d: date) -> bool:
        return d.weekday() in self.working_weekdays and d not in self.holidays

    def add_working_days(self, ts: datetime, n: int) -> datetime:
        """Add n working days. Received on a non-working day -> start at 00:00 of the next working day."""
        current = ts
        if not self.is_working_day(current.date()):
            day = current.date() + timedelta(days=1)
            while not self.is_working_day(day):
                day += timedelta(days=1)
            current = datetime.combine(day, time())
        for _ in range(n):
            current += timedelta(days=1)
            while not self.is_working_day(current.date()):
                current += timedelta(days=1)
        return current


def humanize_delta(target: datetime, now: datetime) -> str:
    minutes = int((target - now).total_seconds() // 60)
    sign = "in " if minutes >= 0 else "overdue by "
    minutes = abs(minutes)
    days, rem = divmod(minutes, 60 * 24)
    hours, mins = divmod(rem, 60)
    if days:
        return f"{sign}{days}d {hours}h"
    if hours:
        return f"{sign}{hours}h {mins:02d}m"
    return f"{sign}{mins}m"

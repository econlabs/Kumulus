"""Time helpers: the sheet's timestamps, dates named in customer texts, working days and countdowns.

All timestamps are Europe/Berlin wall-clock values without an offset ('2026-07-14 08:00'), exactly as in the
sheet; the pipeline never converts time zones (SPEC 7.3). ``WorkCalendar`` implements "one working day"
for R7 with the weekends and holidays from config.yaml.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from .text import clean

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
# Number words customers and lawyers write instead of digits ("within fourteen days").
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
                "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30}


def parse_ts(value) -> datetime | None:
    """Parse a timestamp cell into a minute-precision datetime; None for an empty cell.

    Accepts the sheet's 'YYYY-MM-DD HH:MM' (with or without seconds), ISO with 'T', a bare date, and
    datetime or date objects as openpyxl returns them.

    Raises:
        ValueError: the cell holds text that is not a timestamp. A silent None would hide a broken export.
    """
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
    """Like ``parse_ts``, but only the date."""
    ts = parse_ts(value)
    return ts.date() if ts else None


def iso(value) -> str | None:
    """Format for the JSON: '2026-07-14T08:00' for a datetime, '2026-07-14' for a date, anything else as str."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%dT%H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def number(token: str) -> int | None:
    """'14' -> 14, 'fourteen' -> 14; None for anything else."""
    token = token.lower()
    if token.isdigit():
        return int(token)
    return NUMBER_WORDS.get(token)


def next_weekday(after: datetime, weekday_name: str, include_same_day: bool = True) -> date:
    """The date of the next named weekday ('Wednesday') on or after ``after``.

    Args:
        include_same_day: if ``after`` already is that weekday, return that day (True) or a week later (False).
    """
    target = WEEKDAYS.index(weekday_name.lower())
    delta = (target - after.weekday()) % 7
    if delta == 0 and not include_same_day:
        delta = 7
    return (after + timedelta(days=delta)).date()


def parse_day_month(text: str, year: int) -> date | None:
    """'22 July' -> date(year, 7, 22); None if the text doesn't start with a day and an English month name."""
    m = re.match(r"(\d{1,2}) (\w+)", text.strip())
    if not m or m.group(2).lower() not in MONTHS:
        return None
    return date(year, MONTHS.index(m.group(2).lower()) + 1, int(m.group(1)))


@dataclass
class WorkCalendar:
    """Working days for "reply within one working day" (R7) and "transfer within five working days".

    Attributes:
        working_weekdays: Monday = 0 ... Sunday = 6; from config.yaml ``calendar.working_weekdays``.
        holidays: dates that are not working days; from config.yaml ``calendar.holidays``.
    """
    working_weekdays: tuple[int, ...]
    holidays: frozenset[date]

    @classmethod
    def from_rules(cls, rules: dict) -> "WorkCalendar":
        """Build the calendar from the merged rules (Monday to Friday if the config says nothing)."""
        cal = rules.get("calendar", {})
        return cls(tuple(cal.get("working_weekdays", [0, 1, 2, 3, 4])),
                   frozenset(parse_date(h) for h in cal.get("holidays", [])))

    def is_working_day(self, d: date) -> bool:
        """True for a weekday the team works that is not a holiday."""
        return d.weekday() in self.working_weekdays and d not in self.holidays

    def add_working_days(self, ts: datetime, n: int) -> datetime:
        """Add n working days of 24 hours each, skipping weekends and holidays (assumption 3 in the README).

        A message received on a non-working day counts from 00:00 of the next working day, so a Saturday
        message is due on Tuesday 00:00, not on Monday.
        """
        current = ts
        # Received on a weekend or holiday: the clock starts at midnight of the next working day.
        if not self.is_working_day(current.date()):
            day = current.date() + timedelta(days=1)
            while not self.is_working_day(day):
                day += timedelta(days=1)
            current = datetime.combine(day, time())
        # Each working day adds 24 hours and then skips forward over non-working days.
        for _ in range(n):
            current += timedelta(days=1)
            while not self.is_working_day(current.date()):
                current += timedelta(days=1)
        return current


def humanize_delta(target: datetime, now: datetime) -> str:
    """Countdown text for a deadline relative to now: 'in 4h 15m', 'overdue by 30m', 'in 2d 3h'."""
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

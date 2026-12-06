"""Shared helpers for the whole pipeline, grouped by topic.

The pipeline modules import from here (``from .util import rx, parse_ts``), so a helper can move between
the submodules without touching its callers. Each submodule holds one kind of helper:

    config.py     load rules.json and config.yaml and merge them into one ``rules`` dict (SPEC I12)
    text.py       regex matching on free text, context snippets, accent folding, empty-cell cleanup
    normalise.py  identifiers as the matcher compares them (plates, phones, e-mails, names), string
                  distance, and euro amounts
    dates.py      timestamps as in the sheet, weekdays and months in customer texts, working days (R7),
                  "in 2h 15m" countdowns

Nothing here knows about claims or the handbook; that lives in the pipeline modules.
"""

from .config import DEFAULT_CONFIG, DEFAULT_RULES, load_config, load_rules
from .dates import (MONTHS, NUMBER_WORDS, WEEKDAYS, WorkCalendar, humanize_delta, iso, next_weekday, number,
                    parse_date, parse_day_month, parse_ts)
from .normalise import (PLATE_RX, district_of, eur, fmt_eur, norm_email, norm_name, norm_phone, norm_plate,
                        osa_distance, plates_in, to_int)
from .text import clean, first_match, fold, matches_any, rx, snippet

__all__ = [
    "DEFAULT_CONFIG", "DEFAULT_RULES", "load_config", "load_rules",
    "MONTHS", "NUMBER_WORDS", "WEEKDAYS", "WorkCalendar", "humanize_delta", "iso", "next_weekday", "number",
    "parse_date", "parse_day_month", "parse_ts",
    "PLATE_RX", "district_of", "eur", "fmt_eur", "norm_email", "norm_name", "norm_phone", "norm_plate", "osa_distance",
    "plates_in", "to_int",
    "clean", "first_match", "fold", "matches_any", "rx", "snippet",
]

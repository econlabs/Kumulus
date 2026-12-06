"""Which moment the run works as of (SPEC P19, I11).

By default the snapshot is ``case.snapshot`` in config.yaml (Tue 14 July, 07:45: when the export was taken).
New data brought onsite is named with its time, ``YYYY-MM-DD HHMM <anything>.xlsx`` (e.g.
"2026-07-14 1100 new claims.xlsx"); the latest time in the names of the appended files then becomes the
snapshot, so the clock moves with the data without a manual step, locally and in CI. ``--snapshot`` always
wins. A file without a time in its name changes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

_NAME_TIME = re.compile(r"^(\d{4}-\d{2}-\d{2})[ _](\d{2})(\d{2})\b")


def time_in_name(path: str | Path) -> str | None:
    """'2026-07-14 1100 x.xlsx' -> '2026-07-14 11:00'; None if the name doesn't start with a date and time."""
    m = _NAME_TIME.match(Path(path).name)
    return f"{m.group(1)} {m.group(2)}:{m.group(3)}" if m else None


def choose_snapshot(given: str | None, append: list[str | Path] | None, default: str) -> tuple[str, str]:
    """Return (snapshot, where it came from): the --snapshot option, the latest time in the appended file
    names, or config.yaml."""
    if given:
        return given, "--snapshot"
    times = [(t, Path(a).name) for a in append or [] if (t := time_in_name(a))]
    if times:
        latest, name = max(times)
        return latest, f"file name '{name}'"
    return default, "config.yaml (case.snapshot)"

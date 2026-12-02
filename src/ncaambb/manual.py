"""Files you download yourself and upload to data/manual/, used when a site
refuses the automatic download (e.g. Torvik blocking GitHub's servers).

A file counts for the same number of days as other saved data
(stale_max_days, 3 by default), measured from the day it was uploaded:
  1. a YYYY-MM-DD date in the file name, if there is one, else
  2. the date of the commit that added or last changed it, else
  3. the file's modification date (local runs).
The daily workflow checks out the full history so (2) works.
"""

from __future__ import annotations

import datetime as dt
import re
import subprocess
from pathlib import Path

from . import DATA_DIR, EASTERN

MANUAL_DIR = DATA_DIR / "manual"

# key -> file-name patterns, as browsers save them ("{season}" is filled in)
PATTERNS = {
    "torvik": ["*{season}_team_results*.csv"],
    "torvik_players": ["getadvstats*", "trank_data*"],  # browsers name it either way
}

_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def file_date(path: Path) -> dt.date:
    m = _DATE.search(path.name)
    if m:
        try:
            return dt.date.fromisoformat(m.group(1))
        except ValueError:
            pass
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cI", "--", path.name],
            cwd=path.parent, capture_output=True, text=True, timeout=10, check=False,
        ).stdout.strip()
        if out:
            return dt.datetime.fromisoformat(out).astimezone(EASTERN).date()
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return dt.datetime.fromtimestamp(path.stat().st_mtime, EASTERN).date()


def find(key: str, season: int, today: dt.date, max_days: int,
         directory: Path | None = None) -> tuple[bytes, dt.date] | None:
    """Newest uploaded file for `key` that is at most max_days old: (bytes, date)."""
    directory = directory or MANUAL_DIR
    if not directory.is_dir():
        return None
    found = {p for pat in PATTERNS[key] for p in directory.glob(pat.format(season=season)) if p.is_file()}
    dated = sorted(((file_date(p), p) for p in found), reverse=True)
    for day, path in dated:
        if 0 <= (today - day).days <= max_days:
            return path.read_bytes(), day
    return None

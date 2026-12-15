"""Daily pipeline: fetch -> parse -> validate -> map names -> composite -> site JSON.

    python -m ncaambb.pipeline                    # live download
    python -m ncaambb.pipeline --fixtures DIR     # offline, from saved files

Per source, the outcome is one of:
  ok           downloaded and parsed today
  stale        failed today; using its last good data (<= stale_max_days old)
  uploaded     failed today; using a file you uploaded to data/manual/ (<= stale_max_days old)
  failed       failed today and no recent good data
  not_current  the source's data predates this season (e.g. NET before December)
  not_configured  the source needs setup that is missing (e.g. an API key)

Writes data/latest/<source>.csv (last good rows per source) and
site/data/{latest.json, meta.json, history/<date>.json} and per-team
stats / game logs in site/data/team/<team_id>.json. Only the history
snapshots are committed; the rest is rebuilt each run (GitHub Actions keeps
data/latest in its cache for the stale-data fallback).
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import logging
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pandas as pd

from . import DATA_DIR, EASTERN, PROJECT_ROOT, build_site_data, composite, manual, players, team_details, today_eastern
from .config import load_sources_config
from .crosswalk import Crosswalk
from .fetching import NotConfigured, make_session
from .schema import LONG_COLUMNS, to_long, validate_wide
from .sources import REGISTRY
from .sources.base import season_start

log = logging.getLogger("ncaambb")

MAX_UNMATCHED = 3  # more unknown team names than this fails the source


@dataclass
class SourceStatus:
    source: str
    status: str = "failed"
    teams: int = 0
    data_date: str | None = None
    unmatched: list[str] = field(default_factory=list)
    error: str | None = None
    note: str | None = None  # e.g. "your uploaded file" when data/manual/ was used

    @property
    def usable(self) -> bool:
        return self.status in ("ok", "stale", "uploaded")


@dataclass
class Paths:
    cache: Path = DATA_DIR / "latest"
    site_data: Path = PROJECT_ROOT / "site" / "data"
    raw: Path | None = DATA_DIR / "raw"
    manual: Path = manual.MANUAL_DIR


def find_fixture(fixtures: Path, source: str) -> Path:
    matches = sorted(fixtures.glob(f"{source}_*")) or sorted(fixtures.glob(f"{source}*"))
    if not matches:
        raise FileNotFoundError(f"no fixture for {source} in {fixtures}")
    return matches[0]


def read_bytes(path: Path) -> bytes:
    raw = path.read_bytes()
    return gzip.decompress(raw) if path.suffix == ".gz" else raw


def load_cached(cache: Path, source: str, today: dt.date, max_days: int) -> pd.DataFrame | None:
    path = cache / f"{source}.csv"
    if not path.exists():
        return None
    rows = pd.read_csv(path, dtype={"team_id": str, "source": str, "metric": str, "value": object})
    if rows.empty:
        return None
    age = (today - dt.date.fromisoformat(str(rows["as_of"].iloc[0]))).days
    return rows if age <= max_days else None


def _rows(name: str, source, raw: bytes, crosswalk: Crosswalk, as_of: str,
          status: SourceStatus) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Raw download -> (long rows, wide table), validated and mapped to team ids."""
    wide = source.parse(raw)
    validate_wide(wide, name, min_teams=source.min_teams)
    wide, unmatched = crosswalk.apply(name, wide)
    status.unmatched = unmatched
    if len(unmatched) > MAX_UNMATCHED:
        raise ValueError(f"{len(unmatched)} unknown team names: {unmatched[:10]}")
    if unmatched:
        log.warning("%s: unmatched team names %s (add to data/aliases.csv)", name, unmatched)
    # ESPN's name fields only seed teams.csv; keep them out of the metrics.
    wide = wide.drop(columns=[c for c in wide.columns if c.startswith("espn_")])
    return to_long(wide, name, as_of), wide


def _use_manual(name, source, cfg, crosswalk, today, max_days, paths, cached, status, frames) -> bool:
    """Use a file uploaded to data/manual/ when it is newer than the saved download."""
    if name not in manual.PATTERNS:
        return False
    hit = manual.find(name, cfg["season"], today, max_days, paths.manual)
    if hit is None:
        return False
    raw, day = hit
    if cached is not None and day <= dt.date.fromisoformat(str(cached["as_of"].iloc[0])):
        return False
    try:
        rows, wide = _rows(name, source, raw, crosswalk, day.isoformat(), status)
    except Exception as exc:  # a bad upload must not hide the saved data
        log.error("%s: uploaded file in data/manual/ is unusable (%s: %s)", name, type(exc).__name__, exc)
        return False
    frames.append(rows)
    status.status, status.teams = "uploaded", len(wide)
    status.data_date, status.note = day.isoformat(), "your uploaded file"
    log.warning("%s failed (%s); using your uploaded file from %s", name, status.error, day)
    return True


def collect(
    cfg: dict,
    crosswalk: Crosswalk,
    today: dt.date,
    paths: Paths,
    fixtures: Path | None = None,
) -> tuple[pd.DataFrame, list[SourceStatus]]:
    as_of = today.isoformat()
    session = None if fixtures else make_session()
    max_days = int(cfg.get("stale_max_days", 3))
    frames, statuses = [], []

    for name, scfg in cfg["sources"].items():
        if not scfg.get("enabled", True):
            continue
        status = SourceStatus(source=name)
        statuses.append(status)
        source = REGISTRY[name](scfg["url"], cfg["season"])
        try:
            if fixtures:
                raw = read_bytes(find_fixture(fixtures, name))
            else:
                raw = source.fetch(session)
                if paths.raw:
                    paths.raw.mkdir(parents=True, exist_ok=True)
                    (paths.raw / f"{name}_{as_of}.{source.raw_extension}").write_bytes(raw)
            through = source.data_through(raw, today)
            if through:
                status.data_date = through.isoformat()
                if through < season_start(cfg["season"]):
                    status.status = "not_current"
                    log.info("%s: data is from %s, before this season; skipped", name, through)
                    continue
            rows, wide = _rows(name, source, raw, crosswalk, as_of, status)
            paths.cache.mkdir(parents=True, exist_ok=True)
            rows.to_csv(paths.cache / f"{name}.csv", index=False)
            frames.append(rows)
            status.status, status.teams = "ok", len(wide)
            status.data_date = status.data_date or as_of
            log.info("%s: %d teams", name, len(wide))
        except NotConfigured as exc:
            status.status, status.error = "not_configured", str(exc)
            log.warning("%s skipped: %s", name, exc)
        except Exception as exc:  # one bad source must not stop the others
            status.error = f"{type(exc).__name__}: {exc}"
            cached = load_cached(paths.cache, name, today, max_days)
            if _use_manual(name, source, cfg, crosswalk, today, max_days, paths, cached, status, frames):
                continue
            if cached is not None:
                frames.append(cached)
                status.teams = cached["team_id"].nunique()
                status.data_date = str(cached["as_of"].iloc[0])
                if status.data_date == today.isoformat():
                    # an earlier run today got through: the data is current
                    status.status, status.note = "ok", "downloaded earlier today"
                    log.info("%s failed (%s); using today's earlier download", name, status.error)
                else:
                    status.status = "stale"
                    log.warning("%s failed (%s); using data from %s", name, status.error, status.data_date)
            else:
                log.error("%s failed: %s", name, status.error)

    long = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=LONG_COLUMNS)
    return long, statuses


def run(
    fixtures: Path | None = None,
    paths: Paths | None = None,
    today: dt.date | None = None,
    now: dt.datetime | None = None,
) -> tuple[pd.DataFrame, list[SourceStatus]]:
    paths = paths or Paths()
    today = today or today_eastern()
    cfg = load_sources_config(today=today)
    weights = composite.load_weights()
    crosswalk = Crosswalk.load()

    long, statuses = collect(cfg, crosswalk, today, paths, fixtures)
    if long.empty:
        raise RuntimeError("no usable sources")
    table = composite.build(long, weights)
    if now is None:
        now = dt.datetime.now(dt.timezone.utc)
        if today != today_eastern():  # a run for another date (--date, fixtures): 6 AM ET that day
            now = dt.datetime.combine(today, dt.time(6), EASTERN).astimezone(dt.timezone.utc)
    details = team_details.run(
        cfg["season"], today, crosswalk.teams,
        out_dir=paths.site_data / "team", cache_dir=paths.cache, fixtures=fixtures,
        table=table, now=now, prediction_settings=weights.get("predictions"),
    )
    player_status = players.run(
        cfg["season"], today, crosswalk, site_data=paths.site_data, cache_dir=paths.cache, fixtures=fixtures,
        manual_dir=paths.manual,
    )
    meta = {
        "as_of": today.isoformat(),
        "season": cfg["season"],
        "sources": [asdict(s) for s in statuses],
        "team_details": details,
        "players": player_status,
        "weights": weights,
    }
    build_site_data.write(paths.site_data, table, long, crosswalk.teams, meta)
    return table, statuses


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fixtures", type=Path, help="read saved files instead of downloading")
    parser.add_argument("--date", type=dt.date.fromisoformat, help="override today's date (YYYY-MM-DD)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        _, statuses = run(fixtures=args.fixtures, today=args.date)
    except RuntimeError as exc:
        log.error("%s", exc)
        return 1
    # A source running on your uploaded file has current data, so it doesn't count.
    broken = [s.source for s in statuses if s.status in ("failed", "stale")]
    limit = load_sources_config().get("max_failed_sources", 3)
    if len(broken) >= limit:
        log.error("too many sources failed today: %s", broken)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

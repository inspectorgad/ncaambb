import datetime as dt
import gzip
import os
import time

import pytest

from ncaambb import manual, pipeline, players

TODAY = dt.date(2026, 11, 19)


def torvik_csv(fixtures_dir) -> bytes:
    return gzip.decompress((fixtures_dir / "torvik_2027_team_results.csv.gz").read_bytes())


def test_find_uses_date_in_name_and_age_limit(tmp_path):
    (tmp_path / "2027_team_results_2026-11-18.csv").write_text("new")
    (tmp_path / "2027_team_results_2026-11-10.csv").write_text("too old")
    (tmp_path / "2026_team_results_2026-11-19.csv").write_text("last season")
    raw, day = manual.find("torvik", 2027, TODAY, 3, tmp_path)
    assert (raw, day) == (b"new", dt.date(2026, 11, 18))
    assert manual.find("torvik", 2027, dt.date(2026, 11, 25), 3, tmp_path) is None


def test_find_falls_back_to_file_date(tmp_path):
    f = tmp_path / "getadvstats.php"
    f.write_text("x")
    stamp = time.mktime((2026, 11, 18, 12, 0, 0, 0, 0, -1))
    os.utime(f, (stamp, stamp))
    assert manual.file_date(f) == dt.date(2026, 11, 18)  # not in a git repo: modification date


def test_missing_folder_is_fine(tmp_path):
    assert manual.find("torvik", 2027, TODAY, 3, tmp_path / "nope") is None


def _run(fixtures_dir, tmp_path, manual_dir):
    fx = tmp_path / "fx"
    fx.mkdir()
    for f in fixtures_dir.iterdir():
        if not f.name.startswith("torvik_2027"):  # Torvik's download "fails"
            (fx / f.name).write_bytes(f.read_bytes())
    paths = pipeline.Paths(cache=tmp_path / "cache", site_data=tmp_path / "site", raw=None, manual=manual_dir)
    table, statuses = pipeline.run(fixtures=fx, paths=paths, today=TODAY)
    return table, {s.source: s for s in statuses}


def test_uploaded_torvik_file_is_used_when_download_fails(fixtures_dir, tmp_path):
    up = tmp_path / "manual"
    up.mkdir()
    (up / "2027_team_results_2026-11-18.csv").write_bytes(torvik_csv(fixtures_dir))
    table, st = _run(fixtures_dir, tmp_path, up)
    tv = st["torvik"]
    assert (tv.status, tv.data_date, tv.note) == ("uploaded", "2026-11-18", "your uploaded file")
    assert tv.teams > 300
    assert table["pred_n"].max() == 5  # Torvik is back in the composite


def test_bad_upload_does_not_break_the_run(fixtures_dir, tmp_path):
    up = tmp_path / "manual"
    up.mkdir()
    (up / "2027_team_results_2026-11-18.csv").write_text("not,a,torvik,file\n1,2,3,4\n")
    _, st = _run(fixtures_dir, tmp_path, up)
    assert st["torvik"].status == "failed"


def test_newer_download_beats_older_upload(fixtures_dir, tmp_path):
    up = tmp_path / "manual"
    up.mkdir()
    (up / "2027_team_results_2026-11-17.csv").write_bytes(torvik_csv(fixtures_dir))
    # a successful download on the 18th leaves a saved copy
    paths = pipeline.Paths(cache=tmp_path / "cache", site_data=tmp_path / "site0", raw=None, manual=up)
    pipeline.run(fixtures=fixtures_dir, paths=paths, today=dt.date(2026, 11, 18))
    _, st = _run(fixtures_dir, tmp_path, up)
    assert (st["torvik"].data_date, st["torvik"].note) == ("2026-11-18", None)


def test_uploaded_player_file_is_used(fixtures_dir, tmp_path):
    up = tmp_path / "manual"
    up.mkdir()
    (up / "getadvstats_2026-11-18.csv").write_bytes(
        gzip.decompress((fixtures_dir / "torvik_players_2027.csv.gz").read_bytes()))

    class Refuses:
        def get(self, *a, **k):
            raise players.requests.ConnectionError("403")

    df, label = players._torvik(2027, TODAY, tmp_path / "cache", Refuses(), up)
    assert df is not None and label == "uploaded (2026-11-18)"


def test_browser_name_for_player_file_is_recognized(tmp_path):
    (tmp_path / "trank_data.csv").write_text("x")
    assert manual.find("torvik_players", 2027, dt.date.today(), 3, tmp_path) is not None


def test_player_download_from_earlier_today_is_ok(fixtures_dir, tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / f"torvik_players_{TODAY.isoformat()}.csv").write_bytes(
        gzip.decompress((fixtures_dir / "torvik_players_2027.csv.gz").read_bytes()))

    class Refuses:
        def get(self, *a, **k):
            raise players.requests.ConnectionError("403")

    df, label = players._torvik(2027, TODAY, cache, Refuses(), tmp_path / "none")
    assert df is not None and label == "ok"

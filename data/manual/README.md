# Files you upload yourself

When a site refuses the daily update's automatic download (Torvik has been
blocking GitHub's servers), download the file in your own browser and upload
it here. The update uses it in place of the blocked download.

| Source | Open this in your browser | Saved file name (keep it) |
|---|---|---|
| Torvik team ratings | https://barttorvik.com/2027_team_results.csv | `2027_team_results.csv` |
| Torvik player stats | https://barttorvik.com/getadvstats.php?year=2027&csv=1 | `trank_data.csv` (or any name starting with `getadvstats` or `trank_data`) |

Upload: on GitHub, open this folder, then **Add file → Upload files**, and
commit to `main`. Uploading a file with the same name replaces the old one.

Rules:
- A file counts for **3 days** from the day it was uploaded (the date of the
  upload commit, or a `YYYY-MM-DD` date in the file name). After that it's
  ignored, so upload a fresh copy every couple of days.
- It's only used when the automatic download fails, and only if it's newer
  than the last successful download.
- The site's badge shows **Uploaded** (blue dot) with the upload date, so it's clear it isn't a live download.
- Next season the team file name changes (e.g. `2028_team_results.csv`).

## One-tap option (iPhone)

[IPHONE_SHORTCUT.md](IPHONE_SHORTCUT.md) sets up a home-screen shortcut that downloads the men's and women's Torvik files on your phone and uploads them here and to the women's repo in one tap. Any upload to this folder starts the Daily update by itself.

# NCAA D1 Women's Basketball Composite Rankings — Build Plan

A twin of the men's dashboard (`inspectorgad/ncaambb`) for NCAA Division I women's basketball. It runs as a new, separate repo (`ncaawbb`) with its own GitHub Pages site. The goal is full feature parity with the men's site, built in phases, with a working site after Phase 1.

This plan is written to be handed to a fresh Claude Code session. The men's repo is the reference implementation: copy its code, then change what's different for women's basketball. Don't redesign what already works.

---

## 0. Before the new chat (you do these)

1. **Create the repo.** On GitHub, create an empty **public** repo named `ncaawbb`, with no README or license, so the first push is clean.
2. **Turn on Pages.** In the repo's Settings → Pages → Source, choose **GitHub Actions**.
3. **Start a Claude Code session with both repos attached:**
   - `inspectorgad/ncaawbb`: the new one, where the work happens.
   - `inspectorgad/ncaambb`: the reference, read only.
4. **Paste this kickoff message:**

   > Build the women's basketball dashboard described in `PLAN-ncaawbb.md` (copy it from the ncaambb repo into ncaawbb first). Use ncaambb as the reference implementation and copy its code rather than rewriting it. Start with Phase 0 (verify sources) and report what works before writing code. Free sources only. Never bypass bot checks or blocks. Ask me before opening or merging any pull request.

5. **Later, only if Phase 0 says so:** add API keys as repo secrets, e.g. `CBBD_API_KEY` if CollegeBasketballData turns out to cover women's games. Add them in Settings → Secrets and variables → Actions.

---

## 1. What's the same, and what changes

**Same as the men's site:**
- **Stack:** Python 3.12 package, a daily GitHub Actions job (two scheduled runs, 11:17 and 16:43 UTC), and a static HTML/JS/SVG site on Pages.
- **Composite method:** z-scores plus a weighted, trimmed mean, with separate Predictive and Resume scores (spelled without accents everywhere).
- **Reliability:** source statuses (ok / stale / failed / not_current / not_configured), the 3-day stale fallback, and the Torvik 403 retry.
- **Site plumbing:** cache-busting asset URLs, Eastern-time dates, the guide page generated from the README, dark mode, logos and phone layout.
- **Views and routes:** Rankings, team pages, Offense vs Defense, Conferences, Bracket, Players, and Games with predictions and an accuracy record.

**Different for women's basketball:**

| Area | Men's site | Women's site |
|---|---|---|
| Team list | 365 teams | About 360 teams. Torvik's women's file lists 363 for 2026-27. Build the list from the sources and don't hard-code a count. |
| Python package | `ncaambb` | `ncaawbb` (rename throughout) |
| ESPN BPI | Predictive input + SOR | **Not available for women.** ESPN's API answers "Power index is not supported for womens-college-basketball". The Resume score loses SOR. |
| Bracket Matrix | Consensus seeds | Men's only. Women's bracketology needs another source, or that view is dropped (Phase 0). |
| CBBD API | Team stats, game log, players, schedule | **Unknown whether it covers women's games.** Verify in Phase 0. If it doesn't, the schedule and scores need another source. |
| Prediction settings | 3-point home court, 11-point spread | Re-estimate both from women's games (Phase 6). Women's margins tend to be wider. |
| Site title and wording | "D1 Composite Rankings" | "D1 Women's Composite Rankings". Use women's wording in the README and guide. |

---

## 2. Data sources

### Checked from a cloud session on 2026-11-29

| Source | URL | Result |
|---|---|---|
| **BartTorvik women's T-Rank** | `https://barttorvik.com/ncaaw/{season}_team_results.csv` | ✅ **Works.** Same columns as the men's file (`adjoe`, `adjde`, `barthag`, `adjt`, `sos`, `ncsos`, `consos`, `WAB`, `WAB Rk`, `record`, `conf`, …), with 363 teams. The men's `torvik` parser should work unchanged. GitHub's servers may get intermittent 403s, as with the men's file, so keep the retry. |
| **Warren Nolan women's NET** | `https://www.warrennolan.com/basketballw/{season}/net` | ✅ Page loads ("NET Ranking - Women's College Basketball"). Check whether it already shows 2026-27 and whether the men's parser fits. |
| **NCAA.com women's NET** | `https://www.ncaa.com/rankings/basketball-women/d1/ncaa-womens-basketball-net-rankings` | ✅ Page loads. Usually first published in early December. Same `not_current` logic as the men's site. |
| **ESPN BPI (women's)** | `…/womens-college-basketball/powerindex` | ❌ Not supported by ESPN |
| **Torvik women's player file** | `https://barttorvik.com/ncaaw/getadvstats.php?year=2027&csv=1` | ⚠️ Returned an empty file. Find the right women's player endpoint, or use another player source. |
| **Haslametrics** | `ratings_w.xml`, `ratingsw.xml`, `ratings_womens.xml` | ❌ All three guesses 404'd. Find out whether Haslametrics publishes women's ratings at all. |
| **TeamRankings women's** | `/ncw/ranking/predictive-by-other`, `/ncaa-womens-basketball/ranking/predictive-by-other` | ❌ The first redirects to the homepage and the second 404s. Find the correct women's predictive page, if it exists. |
| **Torvik's HTML pages** | `barttorvik.com/ncaaw/trank.php` | ❌ Bot check ("Verifying Browser"). Use only the CSV files; never get around the check. |

### Phase 0: still to verify (one polite request each)

- **Predictive ratings (the biggest risk).** So far only Torvik is confirmed, and a composite needs at least 3 inputs. Candidates:
  - Haslametrics (does it publish women's ratings?).
  - TeamRankings women's predictive ratings.
  - Warren Nolan women's predictive or ELO ratings, if any.
  - Her Hoop Stats: only free and public parts, and only if allowed.
  - Massey: blocked on the men's side, so it's probably blocked here too.
  - Other free women's ratings found by searching.
- **Fallback if fewer than 3 predictive sources exist.** Add an **in-house rating** computed from game scores:
  - **Method:** an opponent- and site-adjusted scoring margin, fit by ridge regression over all D1-vs-D1 games.
  - **Use:** it becomes one predictive input next to Torvik and whatever else is verified.
  - **Rule:** document it clearly, and never let it be the only input.
- **Schedule and scores**, needed for the game log, Games tab and predictions:
  - **CBBD:** does `api.collegebasketballdata.com` have women's games? Check its docs, or ask the user to check with their key.
  - **Otherwise:** ESPN's public scoreboard JSON (`site.api.espn.com/apis/site/v2/sports/basketball/womens-college-basketball/scoreboard?dates=YYYYMMDD&groups=50&limit=400`). It was unreachable from the planning sandbox's network, so test it from a GitHub Actions run.
- **Team stats and four factors:** CBBD (if it covers women), the ESPN team stats JSON, or values computed from box scores.
- **Players:** the correct Torvik women's player file, CBBD women's player stats, or ESPN player stats. The composite uses the same method as the men's site, so pick metrics that are actually available.
- **Polls:** women's AP and Coaches polls, e.g. ESPN's rankings JSON for `womens-college-basketball`. Test it from GitHub Actions.
- **Bracketology:** is there a free consensus of women's projected seeds? Charlie Creme's ESPN projections are one bracket and not a feed. If there's no clean source, show the Bracket tab only once NET is out, using a "projected field" built from our own composite and the conference leaders. Or hide the tab until there's a source.
- **Logos and team IDs:** ESPN uses the same team IDs for a school's men's and women's teams, so the men's `espn_id` and colors should carry over. Spot-check a few schools.

**Phase 0 output:** a table like the one above, with ✅/❌ and notes for every candidate, plus a proposed `weights.yaml` built only from verified sources. Show it to the user before writing code.

---

## 3. Phases

Each phase ends with passing tests and a pull request. Open and merge it only when the user says so.

### Phase 1: Copy, rename, Torvik-only site
1. **Copy the men's code:** `pyproject.toml`, `src/` (including `src/ncaambb/tools/`), `config/`, `data/`, `site/`, `tests/`, `.github/workflows/` and `.gitignore`. Leave out the men's `site/data/history/`.
2. **Rename the package** `ncaambb` → `ncaawbb` everywhere: imports, the CLI (`python -m ncaawbb.pipeline`), the User-Agent and the README.
3. **Build `data/teams.csv` for women's D1:**
   - Start from the men's `teams.csv`.
   - Remove schools without a D1 women's team, and add any women's-only D1 programs.
   - Check against Torvik's women's list and Warren Nolan's NET list.
   - Set conference membership for 2026-27 (it's mostly the same as the men's).
   - Keep the same `team_id` slugs, so the two sites line up.
4. **Rebuild `data/aliases.csv`** with the `seed_aliases` tool. Fix the misses by hand.
5. **Set up `config/sources.yaml`:** Torvik women's CSV, Warren Nolan women's NET and NCAA women's NET. Disable ESPN BPI and Bracket Matrix.
6. **Set up `config/weights.yaml`:**
   - **Predictive:** Torvik only for now.
   - **Resume:** NET 0.6 and WAB 0.4. There's no SOR.
   - **Stats:** AdjO, AdjD and Tempo from Torvik.
7. **Make one-source composites work:** the site and composite must handle a predictive input count of 1 cleanly. Trimming only starts at 4 inputs, so this should already work. Add a test.
8. **Update the site:** title, header, favicon colors and the README/guide wording ("women's"). Hide the BPI- and SOR-only columns and tiles when no data exists. Don't hard-code those columns.
9. **Save fixtures** for every source and adapt the tests: crosswalk coverage, parsers, composite and pipeline.
10. **Set up the workflow:** the same `update.yml` with the two schedule slots and season window. Pages deploy. Commit `site/data/history/` only.
11. **Run the update by hand** once merged, and confirm the live site.

### Phase 2: More predictive sources
- **Add every predictive source verified in Phase 0**, each with an adapter, parser test and fixture.
- **If fewer than 3 exist, build the in-house rating** (`sources/inhouse.py`):
  - **Fit:** ridge regression on D1-vs-D1 margins adjusted per 100 possessions, with home court and per-team offense and defense terms. Include a small prior toward the conference average early in the season.
  - **Validation:** compare it with Torvik (rank correlation should be high, e.g. above 0.85).
  - **Weight:** keep it lower than the external sources.
- **Re-balance `weights.yaml`** and update the README's composite section.

### Phase 3: Team pages (stats, four factors, game log)
- **Port `team_details.py`** to whichever schedule and stats source Phase 0 picked:
  - **If CBBD covers women:** reuse it, with only the base URL and parameters changing.
  - **If not:** write a fetcher for that source with the same output shape:
    - **Games:** `{date, start, opp, opp_name, site, conf, status, result, score, note}`
    - **Stats:** `stats[]` and `four_factors[]`
  - **API use:** keep the incremental fetch: the last 3 days plus the next 7, with a back-fill on the first run.
- **Dates:** Eastern-time dates, the same as the men's fix, with a test for a late-evening game.

### Phase 4: Polls, story cards, trends, visual polish
- **Polls:** women's AP and Coaches poll columns, if verified.
- **Carry-overs that need no new data:** story cards, the ± and Trend columns, sparklines and team colors. Check them after a few days of history.

### Phase 5: Offense vs Defense, Conferences, Bracket
- **Offense vs Defense and Conferences:** these work from the composite as-is. Check the conference list.
- **Bracket:** use whatever Phase 0 found. If there's no bracketology source, base it on the projected field from our composite plus automatic bids. Label it clearly as our projection, not consensus.

### Phase 6: Games tab and predictions
- **Port `predictions.py`, the Games tab and the team-page Pred column** unchanged.
- **Re-estimate `home_court` and `margin_sd`** from completed women's games, using the composite's own predictions on past games: the average home margin residual and the standard deviation of the misses.
  - **Starting values:** about 3 points and 12–13 points.
  - **Store them** in `config/weights.yaml`, and update the README's win % table and worked example to match.
- **Tracking:** the accuracy record starts on the day this merges. There's no back-filled record.

### Phase 7: Players tab
- **Use the player source verified in Phase 0.** Use the same composite method and the same ≥40% team-minutes eligibility, and adapt the metrics to what's available.
- **Docs:** update the Players column table in the README and guide to match the metrics actually used.

### Phase 8: Docs and finish
- **README "Reading the dashboard":** full women's version with every column and section, plus the guide page regenerated (the sync test must pass).
- **Cross-links:** a small "Men's" link in the women's header, and a "Women's" link added to the men's site. That second one is a separate small PR in ncaambb.
- **Final checks:** pytest, `node --check`, and a headless-browser pass on desktop and phone with no console errors.

---

## 4. Rules for the build chat

- **Free sources only.** No paid sites (KenPom, EvanMiya, Her Hoop Stats' paid tiers).
- **Never get around a bot check, Cloudflare page, or block,** and never reverse-engineer private APIs. If a source blocks automated requests, drop it or ask the site owner.
- **Be polite:** one request per source per run, the shared User-Agent, and retries only where already designed (Torvik 403).
- **The user's preference is to ask clarifying questions before giving detailed answers** or making big choices.
- **Open and merge pull requests only when the user asks.**
- **Keep the men's repo untouched,** except for the optional cross-link PR in Phase 8, done only when asked.
- **Never put secrets in code or commits.** Use repo secrets.

---

## 5. Risks and decisions to bring to the user

| Risk | Plan |
|---|---|
| Fewer than 3 free women's predictive ratings | Add the in-house rating (Phase 2). If only Torvik and the in-house rating exist, say so plainly on the site. |
| No free women's schedule/scores feed reachable from GitHub runners | The game log, Games tab and four factors wait until a source is found. Rankings still work. |
| No free women's bracketology consensus | Use our own projected field, labeled as such, or hide the tab. |
| Torvik 403s from GitHub runners | The same retry and stale fallback as the men's site. If it gets worse, ask about the cbbdata API (republishes Torvik data) or contact Bart Torvik. |
| Team list differs from the men's (programs that add or drop D1 women's teams) | Build it from Torvik and NET each season. The crosswalk test fails loudly on unmatched names. |

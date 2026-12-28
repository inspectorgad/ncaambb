# One-tap Torvik refresh (iPhone Shortcut)

One tap on your home screen does the following:
1. Downloads all four Torvik files on your phone. Nothing is saved to Files.
2. Checks each one is a real data file. If any isn't, it stops and nothing is uploaded.
3. Uploads them straight to `data/manual/` in both repos:

   | File | URL | Saved in |
   |---|---|---|
   | Men's team ratings | `https://barttorvik.com/2027_team_results.csv` | `ncaambb/data/manual/2027_team_results.csv` |
   | Men's player stats | `https://barttorvik.com/getadvstats.php?year=2027&csv=1` | `ncaambb/data/manual/trank_data.csv` |
   | Women's team ratings | `https://barttorvik.com/ncaaw/2027_team_results.csv` | `ncaawbb/data/manual/2027_team_results.csv` |
   | Women's schedule and box scores | `https://barttorvik.com/ncaaw/2027_super_sked.csv` | `ncaawbb/data/manual/2027_super_sked.csv` |

4. Both repos rebuild their dashboards by themselves: an upload to `data/manual/` starts the Daily update. Allow up to 30 minutes for the men's site (each upload starts an update, and they run one after another) and a few minutes for the women's.

Setup takes about 10 minutes with a Mac (Step 2, the quick way), or about 20 minutes building it by hand. You only do it once. After that, tap it every two or three days.

---

## Step 1: Make a GitHub token that can only touch these two repos

1. On github.com, open your profile picture, then **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Fill in:
   - **Token name:** `Torvik shortcut`
   - **Expiration:** **Custom** → **April 30, 2027**, the end of the season.
   - **Repository access:** **Only select repositories** → `inspectorgad/ncaambb` and `inspectorgad/ncaawbb`.
   - **Permissions → Repository permissions → Contents:** **Read and write**.
   - Leave everything else at **No access**. (**Metadata: Read** turns on by itself; that's normal.)
3. Click **Generate token** and copy it. GitHub shows it only once.

The token can change files in those two repos and nothing else. It lives only inside the shortcut on your phone, so don't share the shortcut. If you lose the phone, delete the token on GitHub.

---

## Step 2, the quick way: sign the ready-made shortcut on your Mac

[`Refresh_Torvik_unsigned.shortcut`](Refresh_Torvik_unsigned.shortcut) in this folder is the shortcut below, already built. It contains no token: your iPhone asks for it when you add the shortcut. iPhones only add shortcuts that have been signed, so sign it once on your Mac first. Any Mac on macOS 12 Monterey or later works, Intel included, signed in to iCloud.

1. **Download it on the Mac:** open https://github.com/inspectorgad/ncaambb/raw/main/data/manual/Refresh_Torvik_unsigned.shortcut. It saves to **Downloads**.
2. **Sign it:** open **Terminal** (Applications → Utilities) and paste:

   ```bash
   cd ~/Downloads && shortcuts sign --mode anyone --input Refresh_Torvik_unsigned.shortcut --output "Refresh Torvik.shortcut"
   ```

   It takes a few seconds and creates **Refresh Torvik.shortcut** next to the original. If it says the command isn't found, the Mac's macOS is too old; use the long way below.
3. **Send it to your iPhone:** in Finder, right-click **Refresh Torvik.shortcut** → **Share → AirDrop** → your iPhone.
4. **Add it:** on the iPhone, it opens in Shortcuts. Tap **Add Shortcut**. When asked, paste the token from Step 1.
5. **Put it on your home screen:** in Shortcuts, long-press **Refresh Torvik** → **Share → Add to Home Screen**.

Then go to Step 3 and test it. If the import looks wrong or the test fails at an odd step, tell Claude what the alert said, or build it the long way below.

## Step 2, the long way: build the shortcut by hand

Open **Shortcuts** → **+** → name it **Refresh Torvik**. Add these actions in order. Search the action list by the name in **bold**.

To use a variable, tap a field, then pick it from the bar above the keyboard. **Repeat Item** and **Repeat Index** appear there inside a **Repeat with Each** block.

### A. The token
1. **Text**: paste your token.
2. **Set Variable**: name it `Token`.

### B. The list of files
3. **Text**: paste this exactly:

   ```json
   {"files":[
    {"name":"Men's team ratings","url":"https://barttorvik.com/2027_team_results.csv","repo":"ncaambb","path":"data/manual/2027_team_results.csv","check":"adjoe"},
    {"name":"Men's player stats","url":"https://barttorvik.com/getadvstats.php?year=2027&csv=1","repo":"ncaambb","path":"data/manual/trank_data.csv","check":"2027"},
    {"name":"Women's team ratings","url":"https://barttorvik.com/ncaaw/2027_team_results.csv","repo":"ncaawbb","path":"data/manual/2027_team_results.csv","check":"adjoe"},
    {"name":"Women's schedule","url":"https://barttorvik.com/ncaaw/2027_super_sked.csv","repo":"ncaawbb","path":"data/manual/2027_super_sked.csv","check":"%)"}
   ]}
   ```
4. **Get Dictionary from Input**: input = the Text above.
5. **Get Dictionary Value**: **Value** for key `files`.
6. **Set Variable**: `Files`.

### C. Download and check all four (nothing is uploaded yet)
7. **Repeat with Each** item in `Files`. Inside it:
   1. **Get Dictionary Value**: `url` in *Repeat Item*.
   2. **Get Contents of URL**: the URL from the previous step. Method **GET**. Leave the headers empty.
   3. **Set Variable**: `Body`.
   4. **Get Text from Input**: input = `Body`.
   5. **If** *Text* **contains** `<html`:
      - **Show Alert**: "Torvik sent a web page instead of a file. Nothing was uploaded. Try again later."
      - **Stop This Shortcut**
      - **End If**
   6. **Get Dictionary Value**: `check` in *Repeat Item*.
   7. **If** *Text* (from step 4) **does not contain** the `check` value:
      - **Show Alert**: "A Torvik file didn't download properly. Nothing was uploaded. Try again later."
      - **Stop This Shortcut**
      - **End If**
   8. **Base64 Encode**: input = `Body`. Tap the arrow and set **Line Breaks: None**.
   9. **Add to Variable**: `Encoded`.
8. **End Repeat**.

### D. Upload all four
GitHub needs each current file's ID (`sha`) to replace it.

9. **Repeat with Each** item in `Files`. Inside it:
   1. **Get Item from List**: **Item At Index** *Repeat Index* from `Encoded`.
   2. **Set Variable**: `Content`.
   3. **Get Dictionary Value**: `repo` in *Repeat Item* → **Set Variable** `Repo`.
   4. **Get Dictionary Value**: `path` in *Repeat Item* → **Set Variable** `Path`.
   5. **Text**: `https://api.github.com/repos/inspectorgad/` then `Repo`, then `/contents/`, then `Path`, with no spaces.
   6. **Set Variable**: `API`.
   7. **Get Contents of URL**: `API`. Method **GET**.
      - **Headers:**
        - `Authorization` = `Bearer ` followed by `Token` (one space after Bearer).
        - `Accept` = `application/vnd.github+json`
   8. **Get Dictionary Value**: `sha` → **Set Variable** `SHA`.
   9. **Get Contents of URL**: `API`. Method **PUT**.
      - **Headers:** the same two.
      - **Request Body:** **JSON**, all fields type *Text*:
        - `message` = `Torvik files from iPhone`
        - `content` = `Content`
        - `sha` = `SHA`
        - `branch` = `main`
   10. **Get Dictionary Value**: `commit` in *Contents of URL*.
   11. **If** *Dictionary Value* **does not have any value**:
       - **Show Alert**: "GitHub refused an upload:" then the *Contents of URL* from step 9.
       - **Stop This Shortcut**
       - **End If**
10. **End Repeat**.
11. **Show Notification**: "Torvik files uploaded. The dashboards refresh within 30 minutes."

### E. Put it on your home screen
Tap the shortcut name at the top → **Add to Home Screen**.

---

## Step 3: First run and test

1. Tap the icon. iOS asks to allow connections to **barttorvik.com** and **api.github.com**. Choose **Always Allow**.
2. You should get the "Torvik files uploaded" notification.
3. Check it worked:
   - Each repo's **Commits** shows two new "Torvik files from iPhone" commits.
   - **Actions** shows a running **Daily update** in each repo.
   - Within 30 minutes, the men's Torvik badge reads **Uploaded** (blue) with today's date, and the women's says "manual upload from" today.

**If something goes wrong:**
- **Alert from section C:** Torvik didn't send a real file this time. Nothing was uploaded, and the dashboards keep their current data. Try later, or use the download buttons on your Torvik files page instead.
- **401 or 404 from GitHub:** the token is wrong, expired, or missing a repo or the Contents permission. Check Step 1.
- **409 or 422:** the `sha` didn't come through, or a file changed between steps. Run the shortcut again.

Each update also checks every file itself. An unusable one is ignored and the previous data stays.

## Will Torvik accept the shortcut's downloads?

Probably, but it isn't certain, so test it. Torvik refuses GitHub's servers, not people. The shortcut downloads from your phone over your own home or mobile connection, like Safari does. The difference is that Shortcuts is not a browser: it can't pass a "checking your browser" page if Torvik shows one. If that happens, section C stops with an alert and nothing is uploaded. Don't try to disguise the shortcut as a browser. Use the download buttons in Safari that day instead.

Next season, change `2027` to `2028` in the four URLs and file names in step 3.

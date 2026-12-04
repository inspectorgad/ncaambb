# One-tap Torvik refresh (iPhone Shortcut)

One tap on your home screen does the following:
1. Downloads both Torvik files on your phone, the same as opening the links in Safari.
2. Checks that they're real data files.
3. Uploads them to `data/manual/` in this repo.
4. Starts the Daily update.

About 15 minutes later, the dashboard shows Torvik as **Uploaded** with that day's date. Files count for 3 days, so tap it every two or three days.

Setup takes about 15 minutes, once.

---

## Step 1: Make a GitHub token that can only touch this repo

1. On github.com, open your profile picture, then **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Fill in:
   - **Token name:** `Torvik shortcut`
   - **Expiration:** **Custom** → **April 30, 2027**, the end of the season.
   - **Repository access:** **Only select repositories** → `inspectorgad/ncaambb`.
   - **Permissions → Repository permissions:**
     - **Contents:** Read and write. This uploads the files.
     - **Actions:** Read and write. This starts the update.
     - Leave everything else at **No access**.
3. Click **Generate token** and copy it. GitHub shows it only once.

The token lives only inside the shortcut on your phone. It can change files in ncaambb and start its workflows, nothing else. Don't share the shortcut, because it contains the token. If you lose the phone, delete the token on GitHub.

---

## Step 2: Build the shortcut

Open **Shortcuts** → **+** → name it **Refresh Torvik**. Add these actions in order. Search the action list by the name in **bold**.

To add a variable, tap the field, then choose it from the bar above the keyboard. **Set Variable** names it so you can pick it later.

### A. The token
1. **Text**: paste your token.
2. **Set Variable**: name it `Token`.

### B. Team ratings file
3. **Get Contents of URL**: `https://barttorvik.com/2027_team_results.csv`. Method **GET**.
4. **Set Variable**: `TeamFile`.
5. **Get Text from Input**: input = `TeamFile`.
6. **If**: *Text* **contains** `adjoe`.
   - *(Otherwise)* → **Show Alert**: "Torvik team file didn't download. Try again later." → **Stop This Shortcut**.
   - Leave the If branch empty. Put **End If** right after.
7. **Base64 Encode**: input = `TeamFile`. Tap the arrow and set **Line Breaks: None**.
8. **Set Variable**: `TeamB64`.

### C. Player file
9. **Get Contents of URL**: `https://barttorvik.com/getadvstats.php?year=2027&csv=1`. Method **GET**.
10. **Set Variable**: `PlayerFile`.
11. **Get Text from Input**: input = `PlayerFile`.
12. **If**: *Text* **contains** `Verifying`, **or** **does not contain** `2027`. Any player row includes the season.
    - **Show Alert**: "Torvik player file didn't download. Try again later." → **Stop This Shortcut**.
    - **End If**.
13. **Base64 Encode**: input = `PlayerFile`, **Line Breaks: None**.
14. **Set Variable**: `PlayerB64`.

### D. Upload the team file
GitHub needs the current file's ID (`sha`) to replace it.

15. **Get Contents of URL**: `https://api.github.com/repos/inspectorgad/ncaambb/contents/data/manual/2027_team_results.csv`
    - Method **GET**.
    - **Headers:**
      - `Authorization` = `Bearer ` followed by the `Token` variable (one space after Bearer).
      - `Accept` = `application/vnd.github+json`
16. **Get Dictionary Value**: **Value** for key `sha` in *Contents of URL*.
17. **Set Variable**: `TeamSHA`.
18. **Get Contents of URL**: the same URL as step 15.
    - Method **PUT**.
    - **Headers:** the same two as step 15.
    - **Request Body:** **JSON**, with these fields (all type *Text*):
      - `message` = `Torvik team file from iPhone`
      - `content` = `TeamB64`
      - `sha` = `TeamSHA`
      - `branch` = `main`

### E. Upload the player file
19.–22. Repeat steps 15–18 with these changes:
- **URL:** `https://api.github.com/repos/inspectorgad/ncaambb/contents/data/manual/trank_data.csv`
- **Variable:** save the `sha` as `PlayerSHA`.
- **PUT body:**
  - `message` = `Torvik player file from iPhone`
  - `content` = `PlayerB64`
  - `sha` = `PlayerSHA`
  - `branch` = `main`

### F. Start the update
23. **Get Contents of URL**: `https://api.github.com/repos/inspectorgad/ncaambb/actions/workflows/update.yml/dispatches`
    - Method **POST**.
    - **Headers:** the same two as step 15.
    - **Request Body:** **JSON**:
      - `ref` (Text) = `main`
      - `inputs` (Dictionary) → `force` (Text) = `true`
24. **Show Notification**: "Torvik files uploaded. Update started; the dashboard refreshes in about 15 minutes."

### G. Put it on your home screen
Tap the shortcut name at the top → **Add to Home Screen**.

---

## Step 3: First run

1. Tap the icon. iOS asks to allow connections to **barttorvik.com** and **api.github.com**. Choose **Always Allow**.
2. You should get the "Torvik files uploaded" notification.
3. Check the upload:
   - In the repo's **Commits**, two new commits show up: "Torvik team file from iPhone" and "Torvik player file from iPhone".
   - **Actions** shows a running **Daily update**.

**If something goes wrong:**
- **Alert from step 6 or 12:** Torvik didn't send the file this time. Nothing was uploaded and the dashboard keeps its current data. Try later.
- **401 or 404 from GitHub:** the token is wrong, expired, or missing the Contents/Actions permission. Check Step 1.
- **422 on an upload:** the `sha` didn't come through. Check step 16 or 20.

The update also checks each file. If one is unusable, it's ignored and the previous data stays.

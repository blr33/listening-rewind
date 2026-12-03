# Listening Rewind

A Spotify Wrapped–style recap built from your own Spotify data, covering every year since you joined rather than just the last one. It shows:

- **Top artists and top songs** for the last 4 weeks, 6 months and year
- **Your year:** for the past 12 months or any year since you joined, the artists you liked most, how many of their songs you liked, who was new to you, and the albums you went deepest on
- **Lost favourites:** artists you loved who have gone quiet, with when you liked them most and when you last did
- **Every artist you have liked:** search artists or songs, sort, filter by year or genre, and open any artist to see every song of theirs you liked and when
- **How your taste moved:** a zoomable map of your artists grouped into named genres (indie & alternative, R&B & soul, folk, classic rock and more), played back month by month from when you liked their songs. Genres come from MusicBrainz tags, and you can change any artist's genre yourself
- **Inside your likes:** artist rankings by year, old songs versus new releases, and genres over time

Everything is calculated in your browser. Your listening data is never uploaded anywhere by the page. The page remembers your data in your own browser so you only load it once; the **Forget my data** button removes it.

---

## What you need

- A **Spotify Premium** account. Since February 2026, Spotify requires Premium for personal developer apps, which is how the script reads your data.
- **Python 3.8 or newer.** The script uses only Python's standard library, so there is nothing to install. Check with `python3 --version` (on Windows: `py --version`). Get Python from [python.org](https://www.python.org/downloads/) if needed.
- A web browser.
- About 20 minutes the first time: 5 to set up, then about 12 while the script looks up genres.

---

## Step 1: Create a Spotify developer app (one time only)

This gives the script permission to read your listening data. It is free.

1. Go to **[developer.spotify.com/dashboard](https://developer.spotify.com/dashboard)** and log in with your normal Spotify account.
2. The first time, Spotify asks you to accept the Developer Terms of Service and may ask you to verify your email address. Do both, then return to the dashboard.
3. Click **Create app** and fill in the form:
   - **App name** and **App description:** anything, for example "Listening Rewind".
   - **Redirect URI:** paste exactly `http://127.0.0.1:8888/callback`, then click **Add**.
     It must be `127.0.0.1`, not `localhost`; Spotify rejects `localhost`.
   - **Which API/SDKs are you planning to use?** Tick **Web API**.
   - Accept the terms and click **Save**.
4. Open your new app, go to **Settings**, and copy the **Client ID**. You will paste it into the command in Step 3. You do not need the Client Secret.

**Letting friends use your app (optional).** A personal ("development mode") app works only for its owner and for up to 5 people you add. To add someone, open the app's **Settings → User Management** and enter their name and the email address of their Spotify account. They can then run the script with your Client ID. Alternatively, each friend can create their own app with Steps 1 to 4.

> Spotify changes these rules from time to time. If something here no longer matches, check [Spotify's developer documentation](https://developer.spotify.com/documentation/web-api).

---

## Step 2: Get the files

Either:

- `git clone https://github.com/YOUR-USERNAME/listening-rewind.git`, or
- on the repository's GitHub page, click **Code → Download ZIP** and unzip it.

---

## Step 3: Download your data

Open a terminal in the project folder:

- **Mac:** Terminal (press Command + Space, type "Terminal").
- **Windows:** PowerShell.

Run:

```bash
# Mac or Linux
python3 spotify_fetch.py YOUR_CLIENT_ID

# Windows
py spotify_fetch.py YOUR_CLIENT_ID
```

What happens next:

1. A browser tab opens and asks you to approve **read-only** access to your top items, recent plays and liked songs. Click **Agree**. The tab then says "Done".
2. The script downloads your top artists and songs, your last 50 plays, and all your liked songs (up to 10,000).
3. It then looks up genre tags. Spotify no longer returns genres for most artists, so the script asks [MusicBrainz](https://musicbrainz.org), a free community music database, for up to 600 of your artists. MusicBrainz allows one request per second, so this takes about 11 minutes. The progress is shown as it goes.
4. When it prints `Saved .../spotify_data.json`, you are done.

**Options**

| Option | What it does |
|---|---|
| `--no-musicbrainz` | Skips the genre lookups. Much faster, but the taste map and genre views will be mostly empty. |
| `--mb-max all` | Looks up genres for every artist, not just your 600 most-liked. Takes about a second per artist. |
| `--history "path/to/folder"` | Also looks up genres for the artists in your full streaming-history export (see Step 5). |

You can also set the `SPOTIFY_CLIENT_ID` environment variable instead of typing the ID each time.

---

## Step 4: Open the page and load your data

Either:

- **Use the hosted page** at `https://YOUR-USERNAME.github.io/listening-rewind/` (if this repository is published with GitHub Pages; see below), or
- **Run it locally.** Double-click `index.html` to open it in your browser, or serve the folder:

  ```bash
  python3 -m http.server 8000
  ```

  then go to [http://localhost:8000](http://localhost:8000).

Then drag `spotify_data.json` onto the drop area, or click it to choose the file. You can also drop a genre-fixes file (format `listening-rewind-genres/1`) alongside it to assign genres to artists MusicBrainz couldn't tag; any genre can also be changed by hand on the page.

To look around before setting anything up, click **Preview with made-up data**, or drop in `example_spotify_data.json` from this repository. That file is small, made-up data in exactly the format the script produces, so it also shows what your own `spotify_data.json` will contain.

The page needs an internet connection the first time it loads, for its fonts and the map library.

---

## Step 5 (optional): Add your full listening history

Spotify's live data covers your top items for roughly the last year and your liked songs. For every play since you opened your account, request your export:

1. Go to **[spotify.com/account/privacy](https://www.spotify.com/account/privacy/)**.
2. Under **Download your data**, tick **Extended streaming history** and confirm by email.
3. Spotify emails a link when it is ready. That can take **up to 30 days**.
4. Unzip it. Then:
   - run `python3 spotify_fetch.py YOUR_CLIENT_ID --history "path/to/the/unzipped/folder"`, so those artists get genre tags too;
   - drop the new `spotify_data.json` **and** all the `Streaming_History_Audio_*.json` files onto the page at once.

With the history loaded, the page also shows listening minutes, year-by-year top lists, when you listen, your longest streak and more.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| **"INVALID_CLIENT: Invalid redirect URI"** | The redirect URI in your app's settings must be exactly `http://127.0.0.1:8888/callback`. |
| **"403" or "Spotify refused the request"** | The account you approved with must have Premium and must be the app owner, or be added under User Management. |
| **"Port 8888 is busy"** | Close whatever is using that port, or restart your computer, and run the script again. |
| **"Spotify asked us to slow down"** | Normal. The script waits and continues by itself. |
| **The browser tab does not open** | Copy the link the script prints and paste it into your browser. |
| **Few artists on the taste map** | Only artists with genre tags can be placed. Make sure you did not use `--no-musicbrainz`. Artists MusicBrainz does not know stay untagged. |

---

## Hosting your own copy on GitHub Pages

1. Create a new **public** repository and upload `index.html`, `spotify_fetch.py`, `README.md` and `.gitignore`.
2. Go to **Settings → Pages**, set **Source** to **Deploy from a branch**, choose `main` and `/ (root)`, and click **Save**.
3. After a minute or two the page is live at `https://YOUR-USERNAME.github.io/REPOSITORY-NAME/`.

---

## Privacy

- `spotify_data.json` and the streaming-history files contain your **personal listening history**. Do not commit them. The included `.gitignore` keeps them out of Git.
- The script sends requests only to Spotify (for your data) and to MusicBrainz (artist names, to look up tags). It does not save your Spotify access token.
- The page reads your files inside your browser and does not upload them.

## Limits worth knowing

- **No audio analysis:** Spotify stopped offering tempo, key and similar measures to new developer apps in late 2024, so the page cannot measure how complex or dissonant your music is.
- **Partial genre coverage:** genre tags come from MusicBrainz community tags and cover only part of your library; small or very new artists are often missing.
- **Claude-only features:** a few features (a written portrait of your taste, a question box, style suggestions for untagged artists) only appear when the page is opened inside Claude. Everything else works anywhere.
- **Liked songs are not plays:** liked-song dates show when you saved a song, not how often you played it. Play counts come only from the full history export.

#!/usr/bin/env python3
"""
Fetch your own Spotify listening data for the Listening Rewind page.

One-time setup (about 5 minutes; Spotify requires Premium for developer apps):
  1. Go to https://developer.spotify.com/dashboard and log in.
  2. Click "Create app". Any name and description.
     Redirect URI:  http://127.0.0.1:8888/callback   (exactly this)
     Under "Which API/SDKs are you planning to use?" tick "Web API". Save.
  3. Open the app's settings and copy its Client ID.

Run:
  python3 spotify_fetch.py YOUR_CLIENT_ID

A browser tab asks you to approve read-only access. The script then writes
spotify_data.json in the current folder. Drop that file onto the page.

By default the script looks up genres for your 600 most-liked artists (about 11
minutes). To look up every artist, add --mb-max all (about a second per artist):
  python3 spotify_fetch.py YOUR_CLIENT_ID --mb-max all

Later, when your full streaming-history export arrives, run it again with the
unzipped export folder so the taste map can place those artists too:
  python3 spotify_fetch.py YOUR_CLIENT_ID --history "path/to/Spotify Extended Streaming History"
Then drop both spotify_data.json and the Streaming_History_Audio_*.json files.

Uses only the Python standard library (Python 3.8 or newer). Nothing is sent
anywhere except to Spotify; the access token is not saved.
"""
import base64
import hashlib
import html
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

REDIRECT_URI = "http://127.0.0.1:8888/callback"
SCOPES = "user-top-read user-read-recently-played user-library-read"
API = "https://api.spotify.com/v1"
MAX_SAVED = 10000
MAX_GENRE_LOOKUPS = 400  # artists looked up one by one for genres; keeps the run to a few minutes


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def authorize(client_id):
    verifier = b64url(secrets.token_bytes(64))
    challenge = b64url(hashlib.sha256(verifier.encode()).digest())
    state = secrets.token_urlsafe(16)
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urllib.parse.urlparse(self.path)
            if url.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            query = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
            result.update(query)
            ok = "code" in query and query.get("state") == state
            msg = ("Done. You can close this tab and go back to the terminal." if ok
                   else "Spotify did not grant access: " + html.escape(query.get("error", "unknown error")))
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(("<p style='font:18px sans-serif;margin:40px'>%s</p>" % msg).encode())

        def log_message(self, *args):
            pass

    try:
        server = HTTPServer(("127.0.0.1", 8888), Handler)
    except OSError:
        sys.exit("Port 8888 is busy. Close whatever is using it and run the script again.")
    server.timeout = 1
    url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "scope": SCOPES,
        "state": state,
    })
    print("Opening your browser to approve access. If it does not open, paste this link into it:\n\n" + url + "\n")
    webbrowser.open(url)
    deadline = time.time() + 300
    while "code" not in result and "error" not in result and time.time() < deadline:
        server.handle_request()
    server.server_close()
    if "error" in result:
        sys.exit("Spotify returned an error: " + result["error"])
    if "code" not in result or result.get("state") != state:
        sys.exit("No approval received within 5 minutes. Run the script again.")

    body = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "code": result["code"],
        "redirect_uri": REDIRECT_URI,
        "client_id": client_id,
        "code_verifier": verifier,
    }).encode()
    req = urllib.request.Request("https://accounts.spotify.com/api/token", data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)["access_token"]
    except urllib.error.HTTPError as e:
        sys.exit("Token exchange failed (%s): %s" % (e.code, e.read().decode(errors="replace")))


def get(url, token):
    if not url.startswith("http"):
        url = API + url
    for attempt in range(6):
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = int(e.headers.get("Retry-After", "5")) + 1
                print("  Spotify asked us to slow down; waiting %d s" % wait)
                time.sleep(wait)
                continue
            if e.code >= 500 and attempt < 5:
                time.sleep(2 ** attempt)
                continue
            detail = e.read().decode(errors="replace")
            if e.code == 403:
                sys.exit("Spotify refused the request (403). Check that the app owner account has Premium "
                         "and that you logged in with that same account.\n" + detail)
            sys.exit("Request to %s failed (%s): %s" % (url, e.code, detail))
    sys.exit("Spotify kept rate-limiting; try again in a few minutes.")


def slim_artist(a):
    return {"id": a.get("id"), "name": a.get("name"), "genres": a.get("genres") or [],
            "url": (a.get("external_urls") or {}).get("spotify")}


def slim_track(t):
    album = t.get("album") or {}
    return {"id": t.get("id"), "name": t.get("name"),
            "artists": [x.get("name") for x in t.get("artists") or []],
            "artist_ids": [x.get("id") for x in t.get("artists") or []],
            "album": album.get("name"), "release_date": album.get("release_date"),
            "duration_ms": t.get("duration_ms"), "explicit": t.get("explicit"),
            "url": (t.get("external_urls") or {}).get("spotify")}


MB_MAX = 600  # about 11 minutes at MusicBrainz's 1 request per second
MB_AGENT = "ListeningRewind/1.1 ( personal listening-recap script )"
MB_STOP = {
    "seen live", "favorites", "favourite", "british", "american", "english", "uk", "usa", "us", "canadian",
    "australian", "french", "german", "swedish", "danish", "norwegian", "finnish", "icelandic", "dutch",
    "belgian", "irish", "scottish", "welsh", "japanese", "korean", "chinese", "italian", "spanish",
    "brazilian", "mexican", "new zealand", "fixme", "male vocalists", "female vocalists", "vocalist",
    "singer", "composer", "producer", "songwriter", "multi-instrumentalist", "dj", "band", "group",
    "duo", "orchestra", "choir", "rapper", "guitarist", "pianist", "drummer", "london", "los angeles",
    "new york", "brooklyn", "chicago", "toronto", "melbourne", "berlin", "paris", "tokyo",
}


def mb_tags(name):
    """Community genre tags for one artist from MusicBrainz, most-voted first."""
    url = ("https://musicbrainz.org/ws/2/artist/?fmt=json&limit=5&query=" +
           urllib.parse.quote('artist:"%s"' % name.replace('"', "")))
    data = None
    for attempt in range(4):
        req = urllib.request.Request(url, headers={"User-Agent": MB_AGENT, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(2 + 2 * attempt)
                continue
            return []
        except (urllib.error.URLError, OSError, ValueError):
            time.sleep(2)
    if not data:
        return []
    hits = [a for a in data.get("artists") or [] if (a.get("name") or "").casefold() == name.casefold()]
    if not hits:
        return []
    # Several artists can share a name; prefer the best text match, then the most-tagged.
    best = max(hits, key=lambda a: (int(a.get("score") or 0), sum(t.get("count") or 0 for t in a.get("tags") or [])))
    out = []
    for t in sorted(best.get("tags") or [], key=lambda t: -(t.get("count") or 0)):
        n = (t.get("name") or "").strip().lower()
        if len(n) < 3 or n in MB_STOP or any(ch.isdigit() for ch in n):
            continue
        out.append(n)
        if len(out) == 6:
            break
    return out


def history_artists(folder):
    """Artist names from an extended streaming-history export, most-listened first."""
    totals = {}
    names = [n for n in os.listdir(folder) if n.startswith("Streaming_History_Audio") and n.endswith(".json")]
    if not names:
        sys.exit("No Streaming_History_Audio_*.json files found in " + folder)
    for name in names:
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            for r in json.load(f):
                a = r.get("master_metadata_album_artist_name")
                if a and (r.get("ms_played") or 0) >= 30000:
                    totals[a] = totals.get(a, 0) + r["ms_played"]
    return sorted(totals, key=totals.get, reverse=True)


def main():
    args = sys.argv[1:]
    history = None
    if "--history" in args:
        i = args.index("--history")
        if i + 1 >= len(args):
            sys.exit("--history needs the path to your unzipped export folder.")
        history = args[i + 1]
        del args[i:i + 2]
    global MB_MAX
    if "--mb-max" in args:
        i = args.index("--mb-max")
        if i + 1 >= len(args):
            sys.exit("--mb-max needs a number, or 'all'.")
        MB_MAX = 10 ** 9 if args[i + 1].lower() == "all" else int(args[i + 1])
        del args[i:i + 2]
    args = [a for a in args if a != "--no-musicbrainz"]
    client_id = (args[0] if args else os.environ.get("SPOTIFY_CLIENT_ID") or
                 input("Paste your Spotify app's Client ID: ")).strip()
    if not client_id:
        sys.exit("A Client ID is needed. See the instructions at the top of this file.")
    token = authorize(client_id)

    me = get("/me", token)
    print("Logged in as", me.get("display_name") or me.get("id"))

    top = {"artists": {}, "tracks": {}}
    for kind in ("artists", "tracks"):
        for rng in ("short_term", "medium_term", "long_term"):
            data = get("/me/top/%s?limit=50&time_range=%s" % (kind, rng), token)
            items = data.get("items") or []
            top[kind][rng] = [slim_artist(x) if kind == "artists" else slim_track(x) for x in items]
            print("  top %s, %s: %d" % (kind, rng, len(items)))

    recent = [{"played_at": x.get("played_at"), "track": slim_track(x["track"])}
              for x in get("/me/player/recently-played?limit=50", token).get("items") or [] if x.get("track")]
    print("  recently played:", len(recent))

    saved, url = [], "/me/tracks?limit=50"
    while url and len(saved) < MAX_SAVED:
        page = get(url, token)
        saved += [{"added_at": x.get("added_at"), "track": slim_track(x["track"])}
                  for x in page.get("items") or [] if x.get("track")]
        url = page.get("next")
        print("\r  liked songs: %d" % len(saved), end="", flush=True)
    print()

    # Genres for the taste map, in priority order: top artists, most-liked
    # artists, then (with --history) most-played artists from the export.
    genres, source = {}, {}
    order = []
    for rng in top["artists"].values():
        for a in rng:
            if a["name"] not in genres:
                order.append(a["name"])
            genres[a["name"]] = a["genres"]
    liked_counts, ids = {}, {}
    for s in saved:
        for n, i in zip(s["track"]["artists"], s["track"]["artist_ids"]):
            liked_counts[n] = liked_counts.get(n, 0) + 1
            ids[n] = i
    order += [n for n in sorted(liked_counts, key=liked_counts.get, reverse=True) if n not in genres]
    if history:
        hist = history_artists(history)
        print("  history export: %d artists" % len(hist))
        seen = set(order)
        order = [n for n in order if n in genres] + [n for n in hist[:300] if n not in seen] + \
                [n for n in order if n not in genres and n not in hist[:300]]

    # 1) Spotify's own genres. Spotify now often returns none; if even the top
    #    artists have none, skip the one-by-one lookups.
    spotify_has = any(genres.get(n) for n in order)
    if spotify_has:
        wanted = [n for n in order if n not in genres][:MAX_GENRE_LOOKUPS]
        for k, name in enumerate(wanted, 1):
            if ids.get(name):
                a = get("/artists/" + ids[name], token)
            else:
                q = urllib.parse.quote('artist:"%s"' % name)
                hits = (get("/search?type=artist&limit=5&q=" + q, token).get("artists") or {}).get("items") or []
                a = next((h for h in hits if (h.get("name") or "").lower() == name.lower()), None)
            if a:
                genres[name] = a.get("genres") or []
            print("\r  Spotify genre lookups: %d / %d" % (k, len(wanted)), end="", flush=True)
            time.sleep(0.05)
        print()
    else:
        print("  Spotify returned no genres for your top artists; skipping Spotify genre lookups.")
    for n, g in genres.items():
        if g:
            source[n] = "spotify"

    # 2) MusicBrainz community tags for artists still without genres.
    if "--no-musicbrainz" not in sys.argv:
        wanted = [n for n in order if not genres.get(n)][:MB_MAX]
        print("  MusicBrainz tag lookups for %d artists (about %d min; MusicBrainz allows 1 request a second)"
              % (len(wanted), len(wanted) * 1.1 // 60 + 1))
        for k, name in enumerate(wanted, 1):
            tags = mb_tags(name)
            if tags:
                genres[name] = tags
                source[name] = "musicbrainz"
            else:
                genres.setdefault(name, [])
            print("\r  MusicBrainz: %d / %d, tagged %d" % (k, len(wanted), sum(1 for n in wanted[:k] if source.get(n) == "musicbrainz")),
                  end="", flush=True)
            time.sleep(1.1)
        print()
    tagged = sum(1 for g in genres.values() if g)
    print("  artists with genre tags: %d of %d" % (tagged, len(genres)))

    out = {"format": "listening-rewind/1",
           "fetched_at": datetime.now(timezone.utc).isoformat(),
           "profile": {"display_name": me.get("display_name")},
           "top": top, "recent": recent, "saved": saved, "genres": genres, "genre_source": source}
    path = os.path.abspath("spotify_data.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print("\nSaved", path, "- drop this file onto the Listening Rewind page.")


if __name__ == "__main__":
    main()

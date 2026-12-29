# Musicallibration

Finds songs that may get big in Indonesia, and small artists who are really growing, in Indonesia and worldwide. Legal sources only.
No music is hosted, downloaded or leaked here.

**Status: first version, collecting data.** Until 28 days are saved, the app calls its order a warm-up, not a prediction.

## Install

1. On the phone, open [Releases](https://github.com/anggada-pujakarya/musicallibration/releases/latest) and tap `Musicallibration-vX.apk`.
2. Android asks once to allow installs from the browser. Allow it, then tap **Install**.
3. Later versions: the app finds them itself, under **Setelan → Cek pembaruan** (Settings → Check for updates).

## In the app

- **Pilihan (Picks):** lanes A, B and C with the reason, the climb line, Spotify and YouTube Music buttons, genre filter and story card.
- **Top 50:** what listeners of Indonesian music played over the last 7 days.
- **Temuan sendiri (My finds), lane D:** songs and artists you add yourself in a Google Sheet, judged by the same rules as the other lanes. They never
  change lanes A, B and C.
- **Skor (Score):** the time machine. Every locked list with its hits and misses, next to a simple baseline.
- **Setelan (Settings):** text size, 09:00 WIB notification, Spotify playlist, updates, sources. Widget: press and hold the home screen.

**Save to a Spotify playlist (optional, needs Spotify Premium).** At
[developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) create an app, tick **Web API**, set the Redirect URI to
`musicpredictioner-login://callback`, then paste its Client ID in Settings. There is no secret, and the sign-in stays on the phone.

## Own finds and a reliable morning (one-time setup)

GitHub's own clock is often hours late, so a small script in a private Google Sheet starts the job at about 07:45 WIB. The same script sends your
finds and writes their results back.

1. On GitHub: **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**. Repository access: **Only select
   repositories**, this one. Permissions: **Actions: Read and write**, nothing else. Choose the longest expiry you are comfortable with.
2. In the Google Sheet: **Extensions → Apps Script**. Replace everything with [`scheduler/Code.gs`](scheduler/Code.gs) and save.
3. In Apps Script: **Project Settings → Script Properties → Add**: name `GITHUB_TOKEN`, value = the token. It belongs nowhere else.
4. Back in the editor, choose the function `setup`, press **Run** and allow access.
5. In the app: **Setelan → Temuan sendiri**, paste the link of the sheet.

When the token expires, Google emails you that the timer failed. Make a new one and replace the property. Artist, song and link become public with
this repository. The private note never leaves the sheet.

## How it works

1. **Every morning before 09:00 WIB** (GitHub sometimes starts it hours late, so the time is not guaranteed) a GitHub Action reads ListenBrainz's public daily file (CC0), counts how many *different people*
   heard each artist and song, and saves only those counts to the `data` branch. Listener numbers are never saved.
2. **Indonesian or global?** MusicBrainz's public artist file decides, read once a week. Listens that ListenBrainz could
   not match are recognised by exact artist name, but only when the name is distinctive.
3. **Indonesia chart.** Songs are ranked by how many listeners of Indonesian music played them. Foreign songs can appear too, because
   they can be hits here. It replaces Last.fm, whose read API has needed a paid plan since 1 December 2026.
4. **Underground score.** `engine/score.py` fits a trend through every day, corrects for the site's own growth, distrusts tiny
   numbers and marks down one-week spikes. No AI.
5. **Curators.** KEXP's playlist API and the RSS feeds of Pop Hari Ini, ParaPOP, Whiteboard Journal, Musikeras, Sound Corners and
   Bandcamp Daily add a small bonus. Headlines and links only.
6. **Hit score.** The chance that a song just outside the Top 50 enters it within 28 days, from its level and its trend. Falling songs, old
   songs and Christmas songs are left out. The simple rule it has to beat is "the songs closest below the Top 50".
7. **Daily picks at 09:00 WIB.** `today.json` holds 10 hit picks (A1 to A10), 10 underground Indonesia (B1 to B10), 10 underground
   global (C1 to C10) and the Indonesia top 50. Each has a reason, a Spotify button and a YouTube Music button. From 28 saved days on,
   every list is locked in `picks/` and never changed.

## Run the data job

It runs by itself every morning and after every change to `engine/`. The newest day is saved first, then older ones. To run it by hand: **Actions → Daily snapshot → Run workflow**. The report appears
on the run page and as `report.md` in the `data` branch.

## Release

`git tag v1.2.3 && git push origin v1.2.3`, or **Actions → Release APK → Run workflow**. Write `RELEASE_NOTES.md` first. The signing key
is made on the first release and kept encrypted in `signing/`, locked with the Actions secret `SIGNING_PASSPHRASE`. If that is lost, everyone has to
uninstall before the next version.

`Look at the app` runs the app in an Android emulator, folded and unfolded, with made-up sample data, and puts the pictures on the `look` branch.

## Development

`node scheduler/test.js` checks the sheet script.

```bash
pip install -r engine/requirements.txt pyarrow
python -m pytest -q
python -m engine.simulate   # made-up world, compares the maths with simple rankings
```

## Credits

Listening data: ListenBrainz (CC0). Artist data: MusicBrainz (CC0). Vibe-coded by Snorbro, Instagram @angga_80s.

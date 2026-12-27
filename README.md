# Music Predictioner

Finds songs that may get big in Indonesia, and small artists who are really growing, in Indonesia and worldwide. Legal sources only.
No music is hosted, downloaded or leaked here.

**Status: data engine only.** The Android app has not been started. Screens wait until the data test shows real rows.

## How it works

1. **Every day at 08:23 WIB** a GitHub Action reads ListenBrainz's public daily file (CC0), counts how many *different people*
   heard each artist and song, and saves only those counts to the `data` branch. Listener numbers are never saved.
2. **Indonesian or global?** MusicBrainz's list of artists from Indonesia decides, refreshed weekly. Listens that ListenBrainz could
   not match are recognised by exact artist name, but only when the name is distinctive.
3. **Indonesia chart.** Songs are ranked by how many listeners of Indonesian music played them. Foreign songs can appear too, because
   they can be hits here. It replaces Last.fm, whose read API has needed a paid plan since 1 December 2026.
4. **Underground score.** `engine/score.py` fits a trend through every day, corrects for the site's own growth, distrusts tiny
   numbers and marks down one-week spikes. No AI.
5. **Curators.** KEXP's playlist API and the RSS feeds of Pop Hari Ini, ParaPOP, Whiteboard Journal, Musikeras, Sound Corners and
   Bandcamp Daily add a small bonus. Headlines and links only.
6. **Daily picks at 09:00 WIB.** `today.json` holds 10 hit picks (A1 to A10), 10 underground Indonesia (B1 to B10), 10 underground
   global (C1 to C10) and the Indonesia top 50. Each has a reason, a Spotify button and a YouTube Music button. From 28 saved days on,
   every list is locked in `picks/` and never changed.

## Run the data test

It runs by itself after every change to `engine/`. To run it by hand: **Actions → Daily snapshot → Run workflow**. The report appears
on the run page and as `report.md` in the `data` branch.

## Development

```bash
pip install -r engine/requirements.txt pyarrow
python -m pytest -q
python -m engine.simulate   # made-up world, compares the maths with simple rankings
```

## Credits

Listening data: ListenBrainz (CC0). Artist data: MusicBrainz (CC0). Vibe-coded by Snorbro, Instagram @angga_80s.

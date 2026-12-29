"""The owner's own finds: lane D.

They come from a private Google Sheet, through the workflow's `finds` input. They never change lanes A, B and C, so the owner and the
engine can be compared fairly. A find is dated by the first run that saw it, not by the sheet, and is judged like the other lanes: a song is
right when it enters our Indonesia top 50 within 28 days, an artist when they average 1.5 times the listeners over those days."""
import datetime as dt
import json
import re

import numpy as np

from . import clean, picks, run, sources

MOST, LONGEST, WINDOW, GROWTH, MIN_SEEN = 100, 120, 28, 1.5, 21
SPLIT = re.compile(r"\s*(?:,|&|\+|\bx\b|\bfeat\.?|\bft\.?|\bdan\b|\band\b)\s*", re.I)
LINKS = ((re.compile(r"^https://open\.spotify\.com/(?:intl-[a-z]+/)?track/([A-Za-z0-9]{22})/?(?:[?#].*)?$"), "spotify", "https://open.spotify.com/track/{}"),
         (re.compile(r"^https://(?:(?:music|www|m)\.youtube\.com/watch\?(?:[^#]*&)?v=|youtu\.be/)([\w-]{11})/?(?:[&?#].*)?$"), "ytmusic", "https://music.youtube.com/watch?v={}"))


def read(raw):
    """The sheet's rows as [{'artist', 'song', 'link'}], or None when this run was started without a sheet."""
    if not (raw or "").strip():
        return None
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("finds must be a list")
    text = lambda r, k: re.sub(r"\s+", " ", str(r.get(k) or "")).strip()[:LONGEST]
    return [{"artist": text(r, "artist"), "song": text(r, "song") or None, "link": str(r.get("link") or "").strip()[:300]}
            for r in rows[:MOST] if isinstance(r, dict) and text(r, "artist")]


def key(f):
    return clean.title_key(f["artist"]) + "|" + (clean.title_key(f["song"]) if f["song"] else "")


def merge(old, rows, today):
    """Adds new rows with a lasting number and today's date. A row removed on its first day was a typing mistake. Later on it only leaves
    the list, and still counts in the score, or deleting the misses would make anyone look good."""
    if rows is None:
        return old
    by, seen = {key(f): f for f in old}, set()
    number = max((f["n"] for f in old), default=0)
    for r in rows:
        k = key(r)
        if k in seen:
            continue
        seen.add(k)
        if k in by:
            by[k].update(link=r["link"], typed=[r["artist"], r["song"] or ""], gone=False)
        else:
            number += 1
            by[k] = {**r, "typed": [r["artist"], r["song"] or ""], "n": number, "since": today, "state": "open", "gone": False}
    out = []
    for k, f in by.items():
        if k not in seen:
            if f["since"] == today:
                continue
            f["gone"] = True
        out.append(f)
    return sorted(out, key=lambda f: f["n"])


def names(artist):
    return {clean.title_key(p) for p in [artist, *SPLIT.split(artist)] if p.strip()}


def locate(f, days):
    """Finds the song or artist in our own counts and remembers its id, so a later change of spelling does not lose it."""
    if f.get("rec") or (f.get("artist_id") and not f["song"]):
        return
    who, best = names(f["artist"]), {}
    if f["song"]:
        title = clean.title_key(f["song"])
        for d in days:
            for part in ("chart", "songs"):
                for x in d[part]:
                    if clean.title_key(x["title"]) == title and who & names(x["artist"]):
                        y = best.setdefault(x["rec"], [0, x])
                        y[0] += x["listeners"]
        if best:
            x = max(best.values(), key=lambda v: (v[0], v[1]["rec"]))[1]
            f.update(rec=x["rec"], artist_id=(x.get("artist_ids") or [None])[0], artist=x["artist"], song=x["title"], release=x.get("release"))
    else:
        for d in days:
            for a in d["artists"]:
                if a["name"] and clean.title_key(a["name"]) == clean.title_key(f["artist"]):
                    y = best.setdefault(a["id"], [0, a])
                    y[0] += a["listeners"]
        if best:
            a = max(best.values(), key=lambda v: (v[0], v[1]["id"]))[1]
            f.update(artist_id=a["id"], artist=a["name"])


def series(f, days):
    """Listeners a day: of a song among listeners of Indonesian music, as in the top 50, or of an artist among everyone."""
    if f["song"]:
        return [sum(x["listeners"] for x in d["chart"] if x["rec"] == f.get("rec")) for d in days] if f.get("rec") else []
    return [sum(a["listeners"] for a in d["artists"] if a["id"] == f.get("artist_id")) for d in days] if f.get("artist_id") else []


def tops(days):
    """For every day, the songs in the top 50 of the week that ends on it."""
    return [{x["rec"] for x in run.indonesia_chart(days[max(0, i - 6):i + 1], 50)} for i in range(len(days))]


def worldwide(f, days):
    """Average listeners a day of the artist among everyone, for a find our Indonesian listeners have not played."""
    name = clean.title_key(f["artist"])
    row = [max((a["listeners"] for a in d["artists"] if a["id"] == f.get("artist_id") or a["name"] and clean.title_key(a["name"]) == name), default=0) for d in days]
    return round(sum(row) / len(row)) if row else 0


def judge(f, days, today, top=None):
    """Changes only open finds. "already" means it was in the top 50 when it was added, so it proves nothing."""
    if f["state"] != "open" or not days:
        return
    since = dt.date.fromisoformat(f["since"])
    closed = today > since + dt.timedelta(days=WINDOW)
    day = lambda d: dt.date.fromisoformat(d["totals"]["day"])
    after = [i for i, d in enumerate(days) if since <= day(d) < since + dt.timedelta(days=WINDOW)]
    if f["song"]:
        top = top or tops(days)
        inside = lambda i: f.get("rec") in top[i]
        before = [i for i, d in enumerate(days) if day(d) < since]
        if before and inside(before[-1]):
            f["state"] = "already"
            return
        on = next((i for i in after if inside(i)), None)
        if on is not None:
            f.update(state="right", on=days[on]["totals"]["day"])
        elif closed:
            f["state"] = "wrong" if len(after) >= MIN_SEEN else "unknown"
        return
    if f.get("base") is None:
        row = series(f, [d for d in days if day(d) < since][-14:])
        f["base"] = round(float(np.mean(row)), 3) if row else None
    if closed:
        row = series(f, [days[i] for i in after])
        f["state"] = "unknown" if len(row) < MIN_SEEN or not f["base"] else "right" if np.mean(row) >= GROWTH * f["base"] else "wrong"


def own_link(url):
    for shape, name, form in LINKS:
        if m := shape.match(url or ""):
            return {name: {"url": form.format(m[1]), "exact": True}}
    return {}


def strips(finds, days, details, facts):
    """Lane D for the app, newest first. The code keeps its number for good."""
    shown = [f for f in finds if not f["gone"]][::-1]
    known = facts([f["rec"] for f in shown if f.get("rec")])
    chart = {x["rec"]: i + 1 for i, x in enumerate(run.indonesia_chart(days, 50))}
    out = []
    for f in shown:
        row, seen = series(f, days[-28:]), len(days[-28:])
        d = details(f["rec"], f.get("release")) if f.get("rec") else {"links": {}, "first": None}
        first = d["first"] or (str(known[f["rec"]]["year"]) if known.get(f.get("rec"), {}).get("year") else None)
        if any(row):
            place = chart.get(f.get("rec"))
            reason = picks.why(*picks.per_day(row), seen, [f"Now number {place} in the Top 50"] if place else [], [f"Sekarang nomor {place} di Top 50"] if place else [])
        else:
            en, idn = ["No listeners in our Indonesia data yet"], ["Belum ada pendengar di data Indonesia kita"]
            if f["song"] and (n := worldwide(f, days[-7:])):
                en.append(f"Worldwide, {f['artist']} has about {n} a day")
                idn.append(f"Di seluruh dunia, {f['artist']} punya sekitar {n} per hari")
            reason = {"en": ". ".join([*en, "It is checked again every morning."]), "id": ". ".join([*idn, "Dicek lagi tiap pagi."])}
        x = picks.strip(f"D{f['n']}", f["artist"], f["song"], picks.cover(f["rec"], f.get("release"), known) if f.get("rec") else None, f.get("rec"),
                        {"links": {**d["links"], **own_link(f["link"])}, "first": first}, reason, [], row if any(row) else [], f.get("artist_id"))
        out.append({**x, "added": f["since"], "verdict": {"state": f["state"], "on": f.get("on")}})
    return out


def score(finds):
    s = [f["state"] for f in finds]
    return {"right": s.count("right"), "of": s.count("right") + s.count("wrong")}


def for_sheet(finds, mine):
    """What the sheet's script writes back, found again by the words the owner typed."""
    by = {x["code"]: x for x in mine}
    rows = []
    for f in finds:
        x = by.get(f"D{f['n']}")
        if x:
            rows.append({"typed": f["typed"], "code": x["code"], "since": f["since"], "state": f["state"], "heard": bool(x["line"]),
                         "a_day": round(picks.per_day(x["line"])[1], 1) if x["line"] else None, "note": x["why"]})
    return rows

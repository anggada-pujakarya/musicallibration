"""Turns saved days into the app's daily list: hit picks (A), underground Indonesia (B) and underground global (C).

The list is prepared before 09:00 WIB and carries `visible_from`, so the app reveals it on time even if GitHub starts late.
Until 28 days are saved the order is a warm-up and nothing is locked. After that, each day's picks are written once and never changed.
"""
import datetime as dt

import numpy as np

from . import run, score, sources

WIB = dt.timezone(dt.timedelta(hours=7))
REVEAL_HOUR = 9
CHART_TOP = 50
HIT_MIN_WEEK = 6      # listener-days in the last week before a song can be a hit pick
SHORTLIST = 25        # songs that get a MusicBrainz lookup (about one a second)


def per_day(row):
    """(average listeners a day in the oldest week, in the newest week)."""
    k = min(7, max(1, len(row) // 2))
    return float(np.mean(row[:k])), float(np.mean(row[-k:]))


def why(before, now, days, extra_en=(), extra_id=()):
    f = lambda x: f"{x:.1f}".rstrip("0").rstrip(".")
    en = f"{f(before)} to {f(now)} listeners a day over {days} days"
    idn = f"{f(before).replace('.', ',')} ke {f(now).replace('.', ',')} pendengar per hari dalam {days} hari"
    return {"en": ". ".join([en, *extra_en]) + ".", "id": ". ".join([idn, *extra_id]) + "."}


def song_matrix(days):
    ids, info = {}, []
    for d in days:
        for x in d.get("chart", []):
            if x["rec"] not in ids:
                ids[x["rec"]] = len(info)
                info.append(x)
    m = np.zeros((len(info), len(days)))
    for j, d in enumerate(days):
        for x in d.get("chart", []):
            m[ids[x["rec"]], j] = x["listeners"]
    return info, m, np.array([max(d["totals"].get("fans", 0), 1) for d in days], float)


def hits(days, artist_rows, curators, n=SHORTLIST):
    """Songs still outside our Indonesia top 50 whose audience is climbing steadily."""
    days = days[-score.GOOD_DAYS:]
    if len(days) < score.MIN_DAYS:
        return [], []
    info, m, site = song_matrix(days)
    top = {x["rec"] for x in run.indonesia_chart(days, CHART_TOP)}
    ok = [i for i, x in enumerate(info) if x["rec"] not in top and m[i, -7:].sum() >= HIT_MIN_WEEK]
    if not ok:
        return [], []
    m, info = m[ok], [info[i] for i in ok]
    slope, sd, spike = score.trend(m, site)
    size, chance = score.forecast(slope, sd, len(days))
    rising = {r["id"] for r in artist_rows if r["forecast"] >= 1.15 and r["spike"] <= 1}
    agree = np.array([sum(a in rising for a in (x["artist_ids"] or [])[:1]) + len({c for a in x["artist_ids"] or [] for c in curators.get(a, [])})
                      for x in info], float)
    s = score.underground_score(chance, spike, agree)
    rows = [{**x, "score": float(s[i]), "forecast": float(size[i]), "spike": float(spike[i]), "row": m[i]} for i, x in enumerate(info)]
    h = len(days) // 2
    plain = sorted(range(len(rows)), key=lambda i: -(m[i, h:].sum() - m[i, :h].sum()))     # the simple rule we must beat
    return sorted(rows, key=lambda r: -r["score"])[:n], [rows[i]["rec"] for i in plain[:10]]


def best_song(days, artist_id):
    by = {}
    for d in days[-7:]:
        for x in d["songs"]:
            if artist_id in (x["artist_ids"] or [])[:1]:
                y = by.setdefault(x["rec"], {**x, "listeners": 0})
                y["listeners"] += x["listeners"]
    return max(by.values(), key=lambda x: (x["listeners"], x["rec"]), default=None)


def strip(code, artist, song, release, rec, details, reason, curators, row=(), artist_id=None):
    cover = f"https://coverartarchive.org/release/{release}/front-250" if release else None
    return {"code": code, "artist": artist, "song": song, "rec": rec, "cover": cover, "first_release": details["first"], "why": reason,
            "links": {**sources.search_links(artist, song or ""), **details["links"]}, "curators": sorted(set(curators)),
            "line": [round(float(v), 1) for v in row], "artist_id": artist_id}


def build(days, artist_rows, curators, now, details=sources.song_details):
    seen = len(days[-score.GOOD_DAYS:])
    out = {"schema": 1, "made": now.isoformat(timespec="seconds"), "days_saved": seen, "days_needed": score.GOOD_DAYS, "ready": seen >= score.GOOD_DAYS}
    here = now.astimezone(WIB)
    out["date"] = here.date().isoformat()
    out["line_from"] = days[-seen]["totals"]["day"] if days else None
    out["visible_from"] = here.replace(hour=REVEAL_HOUR, minute=0, second=0, microsecond=0).isoformat()

    short, plain = hits(days, artist_rows, curators)
    for r in short:
        r["d"] = details(r["rec"], r.get("release"))
        first = r["d"]["first"] or ""
        if len(first) == 10:
            r["score"] += score.W["fresh"] * float(np.exp(-max((here.date() - dt.date.fromisoformat(first)).days, 0) / 45))
    out["hits"] = []
    used = set()
    for r in sorted(short, key=lambda r: -r["score"]):
        if r["artist"] in used:        # one strip per artist, so a single album cannot fill the list
            continue
        used.add(r["artist"])
        c = [x for a in r["artist_ids"] or [] for x in curators.get(a, [])]
        reason = why(*per_day(r["row"]), seen, *([f"Picked by {', '.join(sorted(set(c)))}"], [f"Dipilih {', '.join(sorted(set(c)))}"]) if c else ((), ()))
        out["hits"].append(strip(f"A{len(out['hits']) + 1}", r["artist"], r["title"], r.get("release"), r["rec"], r["d"], reason, c, r["row"],
                                 (r["artist_ids"] or [None])[0]))
        if len(out["hits"]) == 10:
            break
    out["baseline"] = plain

    for key, letter, which in (("underground_id", "B", "ID"), ("underground_global", "C", "GLOBAL")):
        out[key] = []
        for i, r in enumerate(run.lane(artist_rows, which)):
            s = best_song(days, r["id"])
            d = details(s["rec"], s.get("release")) if s else {"links": {}, "first": None}
            c = curators.get(r["id"], [])
            reason = why(*per_day(r["row"]), seen, *([f"Picked by {', '.join(sorted(set(c)))}"], [f"Dipilih {', '.join(sorted(set(c)))}"]) if c else ((), ()))
            x = strip(f"{letter}{i + 1}", r["name"], s["title"] if s else None, s.get("release") if s else None, s["rec"] if s else None, d, reason, c, r["row"], r["id"])
            out[key].append({**x, "lifetime_listeners": r["reach"], "base": round(float(np.mean(r["row"])), 3)})
    chart = run.indonesia_chart(days, CHART_TOP)
    out["chart"] = [{"rank": i + 1, "artist": x["artist"], "song": x["title"], "rec": x["rec"], "indonesian": x["indo"], "listeners": x["listeners"],
                     "artist_id": (x["artist_ids"] or [None])[0],
                     "cover": f"https://coverartarchive.org/release/{x['release']}/front-250" if x.get("release") else None,
                     "links": sources.search_links(x["artist"], x["title"])} for i, x in enumerate(chart)]
    return out


LISTS = ("hits", "underground_id", "underground_global", "chart")


def add_genres(day, cache):
    for key in LISTS:
        for x in day[key]:
            x["genre"] = (cache.get(x.get("artist_id")) or [None])[0]
    return day

"""Turns saved days into the app's daily list: hit picks (A), underground Indonesia (B) and underground global (C).

The list is prepared before 09:00 WIB and carries `visible_from`, so the app reveals it on time even if GitHub starts late.
Until 28 days are saved the order is a warm-up and nothing is locked. After that, each day's picks are written once and never changed.
"""
import datetime as dt

import numpy as np

from . import clean, run, score, sources

WIB = dt.timezone(dt.timedelta(hours=7))
REVEAL_HOUR = 9
CHART_TOP = 50
HIT_MIN_WEEK = 6      # listener-days in the last week before a song can be a hit pick
HIT_MAX_AGE, LANE_MAX_AGE = 1, 10      # years: hits are from this year or last, an underground artist is not known for a song over ten years old
SHORTLIST = 40        # songs that get a closer look at MusicBrainz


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


def by_artist(rows, n=10):
    """The first `n`, one per artist, so a single album cannot fill the list."""
    out, used = [], set()
    for r in rows:
        who = (r["artist_ids"] or [r["artist"]])[0]
        if who not in used:
            used.add(who)
            out.append(r)
    return out[:n]


def too_old(first, year, age):
    """`first` is a year or a date that starts with one. Unknown is not old."""
    return bool(first) and int(str(first)[:4]) < year - age


def hits(days, artist_rows, curators, facts, year):
    """Songs just outside our Indonesia top 50 with the best chance of entering it. Returns (shortlist, simple rule's ten, bar).

    The simple rule we must beat is "take the songs closest below the top 50". On our first real days it was hard to beat."""
    days = days[-score.GOOD_DAYS:]
    if len(days) < score.MIN_DAYS:
        return [], [], None
    info, m, group = song_matrix(days)
    chart = run.indonesia_chart(days, CHART_TOP)
    top = {x["rec"] for x in chart}
    xmas = clean.festive_songs(info)
    ok = [i for i, x in enumerate(info) if x["rec"] not in top and m[i, -7:].sum() >= HIT_MIN_WEEK and not clean.festive(x["title"])
          and clean.text_key(x) not in xmas]
    if not ok or len(chart) < CHART_TOP:
        return [], [], None
    known = facts([info[i]["rec"] for i in ok])
    m, info = m[ok], [{**info[i], **known.get(info[i]["rec"], {})} for i in ok]
    slope, sd, spike = score.trend(m, group)
    size = score.forecast(slope, sd, len(days))[0]
    bar = chart[-1]["listeners"] / group[-7:].sum() * group.mean()
    chance = score.enter_chance(slope, sd, m, group, bar)
    # An old song near the top 50 is a classic, not a coming hit. With a group this small, a sudden rise of one is mostly chance.
    old = [too_old(x.get("year"), year, HIT_MAX_AGE) for x in info]
    rising = {r["id"] for r in artist_rows if r["forecast"] >= 1.15 and r["spike"] <= 1}
    agree = np.array([sum(a in rising for a in (x["artist_ids"] or [])[:1]) + len({c for a in x["artist_ids"] or [] for c in curators.get(a, [])})
                      for x in info], float)
    s = score.underground_score(chance, spike, agree)
    rows = [{**x, "score": float(s[i]), "forecast": float(size[i]), "spike": float(spike[i]), "row": m[i]} for i, x in enumerate(info) if not old[i]]
    plain = by_artist(sorted(rows, key=lambda r: (-r["row"][-7:].sum(), r["rec"])))
    up = [r for r in rows if per_day(r["row"])[1] >= per_day(r["row"])[0]]         # a falling song is never called a coming hit
    return sorted(up, key=lambda r: -r["score"])[:SHORTLIST], [r["rec"] for r in plain], float(bar)


def best_song(days, artist_id):
    by = {}
    for d in days[-7:]:
        for x in d["songs"]:
            if artist_id in (x["artist_ids"] or [])[:1]:
                y = by.setdefault(x["rec"], {**x, "listeners": 0})
                y["listeners"] += x["listeners"]
    return max(by.values(), key=lambda x: (x["listeners"], x["rec"]), default=None)


def cover(rec, release, facts):
    """A cover we know exists, else the listed release as a guess: the app shows its own label when that has none."""
    r = facts[rec]["cover"] if rec in facts else release
    return f"https://coverartarchive.org/release/{r}/front-250" if r else None


def strip(code, artist, song, cover, rec, details, reason, curators, row=(), artist_id=None):
    return {"code": code, "artist": artist, "song": song, "rec": rec, "cover": cover, "first_release": details["first"], "why": reason,
            "links": {**sources.search_links(artist, song or ""), **details["links"]}, "curators": sorted(set(curators)),
            "line": [round(float(v), 1) for v in row], "artist_id": artist_id}


def build(days, artist_rows, curators, now, details, facts=lambda recs: {}):
    seen = len(days[-score.GOOD_DAYS:])
    out = {"schema": 1, "made": now.isoformat(timespec="seconds"), "days_saved": seen, "days_needed": score.GOOD_DAYS, "ready": seen >= score.GOOD_DAYS}
    here = now.astimezone(WIB)
    out["date"] = here.date().isoformat()
    out["line_from"] = days[-seen]["totals"]["day"] if days else None
    out["visible_from"] = here.replace(hour=REVEAL_HOUR, minute=0, second=0, microsecond=0).isoformat()

    known = {}

    def ask(recs):
        known.update(facts([r for r in recs if r and r not in known]))
        return known
    short, plain, bar = hits(days, artist_rows, curators, ask, here.year)
    for r in short:
        r["d"] = details(r["rec"], r.get("release"))
        first = r["d"]["first"] or ""
        if len(first) == 10:
            r["score"] += score.W["fresh"] * float(np.exp(-max((here.date() - dt.date.fromisoformat(first)).days, 0) / 45))
    short = [r for r in short if not too_old(r["d"]["first"], here.year, HIT_MAX_AGE)]      # MusicBrainz's date is the exact one

    def dated(d, rec):
        """MusicBrainz's exact date, else the year ListenBrainz gives."""
        return d if d["first"] or not known.get(rec, {}).get("year") else {**d, "first": str(known[rec]["year"])}
    picked = lambda c: ([f"Picked by {', '.join(sorted(set(c)))}"], [f"Dipilih {', '.join(sorted(set(c)))}"]) if c else ([], [])
    out["hits"], best = [], by_artist(sorted(short, key=lambda r: -r["score"]))
    lanes = {}
    for k, _, w in LANES:       # a strip without a song gives nobody anything to play
        both = [(r, s) for r in run.lane(artist_rows, w, 80) if clean.title_key(r["name"]) not in clean.KNOWN and (s := best_song(days, r["id"]))]
        ask([s["rec"] for _, s in both])
        lanes[k] = [(r, s) for r, s in both if not too_old(known.get(s["rec"], {}).get("year"), here.year, LANE_MAX_AGE)][:10]
    chart = run.indonesia_chart(days, CHART_TOP)
    ask([r["rec"] for r in best] + [s["rec"] for k in lanes for _, s in lanes[k] if s] + [x["rec"] for x in chart])
    for i, r in enumerate(best):
        c = [x for a in r["artist_ids"] or [] for x in curators.get(a, [])]
        en, idn = picked(c)
        level = f"{bar:.1f}".removesuffix(".0")
        reason = why(*per_day(r["row"]), seen, [f"Entering the Top 50 now takes about {level}", *en],
                     [f"Batas masuk Top 50 sekarang sekitar {level.replace('.', ',')}", *idn])
        out["hits"].append(strip(f"A{i + 1}", r["artist"], r["title"], cover(r["rec"], r.get("release"), known), r["rec"], dated(r["d"], r["rec"]), reason, c, r["row"],
                                 (r["artist_ids"] or [None])[0]))
    out["baseline"] = plain

    for key, letter, _ in LANES:
        out[key] = []
        for i, (r, s) in enumerate(lanes[key]):
            d = details(s["rec"], s.get("release")) if s else {"links": {}, "first": None}
            c = curators.get(r["id"], [])
            x = strip(f"{letter}{i + 1}", r["name"], s["title"] if s else None, cover(s["rec"], s.get("release"), known) if s else None,
                      s["rec"] if s else None, dated(d, s["rec"]) if s else d, why(*per_day(r["row"]), seen, *picked(c)), c, r["row"], r["id"])
            out[key].append({**x, "lifetime_listeners": r["reach"], "base": round(float(np.mean(r["row"])), 3)})
    out["chart"] = [{"rank": i + 1, "artist": x["artist"], "song": x["title"], "rec": x["rec"], "indonesian": x["indo"] or (None if not x["artist_ids"] else False),
                     "listeners": x["listeners"], "artist_id": (x["artist_ids"] or [None])[0], "cover": cover(x["rec"], x.get("release"), known),
                     "links": sources.search_links(x["artist"], x["title"])} for i, x in enumerate(chart)]
    return out


LANES = (("underground_id", "B", "ID"), ("underground_global", "C", "GLOBAL"))
LISTS = ("hits", "underground_id", "underground_global", "chart")


def add_genres(day, cache):
    for key in LISTS:
        for x in day[key]:
            x["genre"] = (cache.get(x.get("artist_id")) or [None])[0]
    return day

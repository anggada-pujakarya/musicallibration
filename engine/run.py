"""Daily job: save the missing days, then write a report with real rows.

    python -m engine.run --out data --days 14
"""
import argparse
import datetime as dt
import gzip
import json
import os
import shutil
import tempfile
import time

import numpy as np

from . import clean, lb_dump, score, sources, when
from .when import WIB

KEEP_DAYS = 42
ARTISTS_MAX_AGE = 7
POLL = 300      # seconds between looks for yesterday's file
# How many lifetime ListenBrainz listeners still counts as "underground". Below the low end there is too little to measure.
REACH = {"ID": (5, 300), "GLOBAL": (50, 1500)}
MIN_WEEK = {"ID": 6, "GLOBAL": 12}  # listener-days needed in the recent window


def load(p, default=None):
    try:
        with (gzip.open if p.endswith(".gz") else open)(p, "rt", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with (gzip.open if p.endswith(".gz") else open)(p + ".tmp" + (".gz" if p.endswith(".gz") else ""), "wt", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".tmp" + (".gz" if p.endswith(".gz") else ""), p)


def matrix(days, added=None):
    """Listeners per artist per day. A day an artist is missing from is 0 only for Indonesian artists, who are always kept once we
    know them. Anyone else may simply have been under the save limit that day. `added` is {artist_id: day we first knew them}."""
    ids, info = {}, []
    for d in days:
        for a in d["artists"]:
            if a["id"] not in ids:
                ids[a["id"]] = len(info)
                info.append({"id": a["id"], "name": a["name"], "indo": a["indo"], "top": 0.0, "seen": 0})
    m, floor = np.zeros((len(info), len(days))), lb_dump.ARTIST_MIN_LISTENERS - 1
    for j, d in enumerate(days):
        here = set()
        for a in d["artists"]:
            i = ids[a["id"]]
            m[i, j] = a["listeners"]
            info[i]["seen"] += 1
            info[i]["top"] = max(info[i]["top"], a["top_share"]) if a["listeners"] >= 5 else info[i]["top"]
            info[i]["name"] = info[i]["name"] or a["name"]
            here.add(i)
        for i, x in enumerate(info):
            if i not in here and not (x["indo"] and (added or {}).get(x["id"], "") <= d["totals"].get("listed", "9999")):
                m[i, j] = floor / 2  # somewhere between 0 and the limit; the middle avoids inventing a jump from zero
    return info, m, np.array([d["totals"]["listeners"] for d in days], float)


def rank(days, reach=None, curators=None, added=None):
    if len(days) < score.MIN_DAYS:
        return []
    days = days[-score.GOOD_DAYS:]
    info, m, site = matrix(days, added)
    festive = clean.festive_artists(days)
    keep = np.array([i for i, x in enumerate(info) if m[i, -7:].sum() >= min(MIN_WEEK.values()) and x["name"] and x["id"] not in festive], int)
    if not len(keep):
        return []
    info, m = [info[i] for i in keep], m[keep]
    slope, sd, spike = score.trend(m, site)
    size, chance = score.forecast(slope, sd, len(days))
    s = score.underground_score(chance, spike, [len(set((curators or {}).get(x["id"], []))) for x in info], None, [x["top"] for x in info])
    rows = [{**x, "recent": float(m[i, -7:].sum()), "per_day": float(m[i, -7:].mean()), "forecast": float(size[i]),
             "chance": float(chance[i]), "spike": float(spike[i]), "score": float(s[i]), "row": m[i], "reach": (reach or {}).get(x["id"])}
            for i, x in enumerate(info)]
    return sorted(rows, key=lambda r: -r["score"])


def lane(rows, which, n=10):
    lo, hi = REACH[which]
    return [r for r in rows if r["indo"] == (which == "ID") and r["recent"] >= MIN_WEEK[which]
            and r["reach"] is not None and lo <= r["reach"] <= hi][:n]


def indonesia_chart(days, n=50):
    """Songs by listener-days among listeners of Indonesian music over the last 7 days. Free stand-in for a national chart."""
    by = {}
    for d in days[-7:]:
        for x in d.get("chart", []):
            y = by.setdefault(x["rec"], {**x, "listeners": 0, "listens": 0})
            y["listeners"] += x["listeners"]
            y["listens"] += x["listens"]
    return sorted(by.values(), key=lambda x: (-x["listeners"], -x["listens"], x["rec"]))[:n]


def table(head, rows):
    esc = lambda v: str(v).replace("|", "/").replace("\n", " ")
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(esc, r)) + " |" for r in rows]) + "\n"


def report(days, rows, picks, notes):
    last = days[-1]
    t, indo = last["totals"], [a for a in last["artists"] if a["indo"]]
    songs = [s for s in last["songs"] if s["indo"]]
    out = [f"# Data test, {t['day']} (UTC)\n",
           f"- {t['listens']:,} fresh listens by {t['listeners']:,} people; {t['matched']:.0%} matched to a known song",
           f"- {t['by_name']:,} more Indonesian listens recognised by artist name only",
           f"- Listeners of Indonesian music that day: **{t['fans']:,}**",
           f"- Indonesian artists heard that day: **{len(indo)}**; Indonesian songs: **{len(songs)}**",
           f"- Days saved: {len(days)} ({days[0]['totals']['day']} to {t['day']})"] + [f"- {n}" for n in notes]
    seven = min(7, len(days))
    out += [f"\n## Indonesia chart, last {seven} days, among listeners of Indonesian music\n",
            table(["#", "Artist", "Song", "Listener-days", "From"], [[i + 1, x["artist"], x["title"], x["listeners"], "ID" if x["indo"] else "abroad" if x.get("artist_ids") else "?"]
                                                             for i, x in enumerate(indonesia_chart(days))])]
    out += [f"\n## Indonesian songs on {t['day']}, by different listeners worldwide\n",
            table(["#", "Artist", "Song", "Listeners", "Plays"], [[i + 1, s["artist"], s["title"], s["listeners"], s["listens"]] for i, s in enumerate(songs[:25])])]
    if rows:
        wait = "" if len(days) >= score.GOOD_DAYS else f"Collecting data: {len(days)} of {score.GOOD_DAYS} days. This order is a test, not a prediction.\n"
        for which, title in (("ID", "Underground Indonesia"), ("GLOBAL", "Underground Global")):
            out += [f"\n## {title}\n", wait,
                    table(["#", "Artist", "Lifetime listeners", "Listeners a day", "28-day forecast", "One-off spike?", "Curators"],
                          [[i + 1, r["name"], r["reach"], f"{r['per_day']:.1f}", f"{r['forecast']:.2f}x", "maybe" if r["spike"] > 1 else "no",
                            ", ".join(sorted(set(picks.get(r["id"], [])))) or "-"] for i, r in enumerate(lane(rows, which))])]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--minutes", type=float, default=100, help="start no new day after this long, so the list is always written")
    ap.add_argument("--scheduled", action="store_true", help="a morning run: do nothing when today's list is already up to date")
    o = ap.parse_args()
    began = time.monotonic()
    spent = lambda: (time.monotonic() - began) / 60
    notes, now = [], dt.datetime.now(dt.timezone.utc)
    path = lambda *p: os.path.join(o.out, *p)

    # The owner's finds come along with a run that their Google Sheet started. Any other run keeps the ones we have.
    from . import finds as own
    mine, changed = load(path("finds.json"), []), False
    try:
        rows = own.read(os.environ.get("FINDS"))
        before = json.dumps(mine)
        mine = own.merge(mine, rows, now.astimezone(WIB).date().isoformat())
        changed = json.dumps(mine) != before
    except ValueError as e:
        notes.append(f"The finds could not be read, the saved ones stay: {e}")

    def refresh(old):
        """Reads the weekly artist file. When that fails, the list we have stays in use."""
        tmp = tempfile.mkdtemp()
        try:
            day = now.date().isoformat()
            new = {"updated": day, "complete": True, "artists": sources.indonesian_artists(old["artists"], day, tmp)}
            save(path("artists_id.json"), new)
            return new
        except Exception as e:
            notes.append(f"Indonesian artist list failed: {type(e).__name__}: {e}")
            return old
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    art = {"updated": None, "complete": False, "artists": {}, **load(path("artists_id.json"), {})}
    for i in clean.NOT_INDONESIAN:
        if art["artists"].get(i, {}).get("by") == "listeners":
            del art["artists"][i]
    if not art["complete"]:
        art = refresh(art)
    notes.append(f"Indonesian artists known: {len(art['artists']):,}" + ("" if art["complete"] else " (list incomplete)") + f", {spent():.0f} min")
    if not art["artists"]:
        raise SystemExit("No Indonesian artist list, so nothing can be split by country. Try again later.\n" + "\n".join(notes))

    match = {i: x["name"] if x.get("unique") and sources.safe_name(x["name"]) else None for i, x in art["artists"].items()}
    def done(day):
        """A day counted under older rules or with a half-finished artist list is counted again while its file is still online."""
        d = load(path("days", day + ".json.gz"))
        return d is not None and (d["totals"].get("rules") == lb_dump.RULES and d["totals"].get("full_list", False) or not art["complete"])
    online = lb_dump.available_days()
    want = when.wanted(now)
    # A morning run that is early waits for yesterday's file, because GitHub may not start another one in time.
    while o.scheduled and want not in online and not when.late(now) and not lb_dump.will_not_come(want):
        print(f"{want} is not online yet, looking again in {POLL // 60} minutes.")
        time.sleep(POLL)
        now, online = dt.datetime.now(dt.timezone.utc), lb_dump.available_days()
    late = when.late(now)
    todo = [d for d in list(online.items())[-o.days:] if not done(d[0])]
    if o.scheduled:
        t = load(path("today.json"), {})
        if not changed and not todo and t.get("date") == now.astimezone(WIB).date().isoformat() and t.get("newest_day") == max(online, default=None):
            print("Today's list is already up to date.\nDAYS LEFT 0")
            return
    for day, (g, size) in reversed(todo):       # newest first, so today's list never waits for old days
        if spent() > o.minutes:
            break
        tmp, start = tempfile.mkdtemp(), spent()
        try:
            print(f"{day}: {size / 1e6:.0f} MB")
            a, s, c, t = lb_dump.aggregate(lb_dump.download(g, tmp), day, match)
            save(path("days", day + ".json.gz"), {"totals": {**t, "full_list": art["complete"], "listed": art["updated"]}, "artists": a, "songs": s, "chart": c})
            notes.append(f"{day}: {size / 1e6:.0f} MB counted in {spent() - start:.1f} min")
        except Exception as e:  # one bad day must not lose the others
            notes.append(f"{day} failed: {type(e).__name__}: {e}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    left = [d for d, _ in todo if not done(d)]
    if left:
        notes.append(f"{len(left)} days still to count, the next run carries on")
    names = sorted(os.listdir(path("days"))) if os.path.isdir(path("days")) else []
    for old in names[:-KEEP_DAYS]:
        os.remove(path("days", old))
    days = [load(path("days", n)) for n in names[-score.GOOD_DAYS:]]
    if not days:
        raise SystemExit("No daily file could be read:\n" + "\n".join(notes))

    if want not in online:
        notes.append(f"{want} " + ("has no public file, both are empty" if lb_dump.will_not_come(want) else "is not online yet") + ". Latest files on the server:")
        notes += [f"file {'-'.join(g)}: {s}" for g, s in sorted(lb_dump.SEEN.items(), key=lambda x: int(x[0][0]))[-16:]]
    gaps = [d for d in (dt.date.fromisoformat(days[0]["totals"]["day"]) + dt.timedelta(days=i) for i in range(score.GOOD_DAYS))
            if d.isoformat() < days[-1]["totals"]["day"] and d.isoformat() not in {x["totals"]["day"] for x in days}]
    if gaps:
        notes.append(f"Days without a public file: {', '.join(d.isoformat() for d in gaps)}")

    kept = load(path("same_song.json"), {})
    same = clean.one_row_per_song(days, dict(kept))
    ours = {x["rec"] for d in days for x in d["chart"]} | {x["rec"] for d in days for x in d["songs"] if x["indo"]}
    save(path("same_song.json"), {k: r for k, r in same.items() if k in kept or r in ours})
    if os.path.exists(path("song_ids.json")):       # the first version of this file, with every song in the world in it
        os.remove(path("song_ids.json"))
    likely = clean.maybe_indonesian(days, art["artists"])
    try:
        found = sources.song_facts([rec for _, rec in likely.values()])
        new = {}
        for a, (name, rec) in likely.items():
            place = (found.get(rec) or {"areas": {}})["areas"].get(a, "unknown")
            if place is None or sources.HOME.search(place):     # MusicBrainz knows the artist but gives no country, or a place in Indonesia
                new[a] = {"name": name, "begin": None, "unique": False, "added": now.date().isoformat(), "by": "listeners"}
        if new:
            art["artists"].update(new)
            save(path("artists_id.json"), art)
            notes.append(f"Added as Indonesian because of who listens: {', '.join(x['name'] for x in new.values())}")
    except Exception as e:
        notes.append(f"Song facts failed: {type(e).__name__}: {e}")
    clean.mark_indonesian(days, {i for i, x in art["artists"].items() if x.get("by") == "listeners"})

    known = {a["id"]: a["name"] for d in days for a in d["artists"] if a["name"]}
    known.update({i: x["name"] for i, x in art["artists"].items()})
    picks = {}
    try:
        k = sources.kexp_picks(now - dt.timedelta(days=7))
        for i in k:
            picks.setdefault(i, []).append("KEXP")
        notes.append(f"KEXP: {len(k)} artists aired")
    except Exception as e:
        notes.append(f"KEXP failed: {type(e).__name__}: {e}")
    for f in sources.FEEDS:
        try:
            items = sources.parse_feed(sources.net.get(f["url"], tries=2).content)
            pool = {i: n for i, n in known.items() if (i in art["artists"]) == (f["scope"] == "ID")}
            hit = sources.mentions(items, pool)
            for i in hit:
                picks.setdefault(i, []).append(f["name"])
            notes.append(f"{f['name']}: {len(items)} headlines, {len(hit)} artists recognised")
        except Exception as e:
            notes.append(f"{f['name']} failed: {type(e).__name__}: {e}")

    rows = rank(days, None, picks, {i: x.get("added") or "" for i, x in art["artists"].items()})
    if rows:
        ask = [r["id"] for r in rows if r["indo"]] + [r["id"] for r in rows if not r["indo"]][:3000]
        try:
            reach = sources.reach(ask)
            for r in rows:
                r["reach"] = reach.get(r["id"])
        except Exception as e:
            notes.append(f"Lifetime listeners failed: {type(e).__name__}: {e}")
    from . import finds as own, genres, outcomes, picks as picker
    songs = load(path("songs_info.json"), {})

    def facts(recs):
        try:
            return sources.song_facts(recs)
        except Exception as e:
            notes.append(f"Song facts failed: {type(e).__name__}: {e}")
            return {}
    today = picker.build(days, rows, picks, now, sources.Details(songs, now.date()), facts)
    today["newest_day"] = days[-1]["totals"]["day"]
    save(path("songs_info.json"), songs)
    known_genres = load(path("genres.json"), {})
    for i, x in art["artists"].items():
        if "genre" in x:
            known_genres[i] = [x["genre"], art["updated"]]
    genres.fill(known_genres, [x["artist_id"] for k in picker.LISTS for x in today[k] if x.get("artist_id")], dt.date.fromisoformat(today["date"]))
    save(path("genres.json"), known_genres)
    picker.add_genres(today, known_genres)
    if today["ready"]:
        locked = path("picks", today["date"] + ".json")
        if os.path.exists(locked):
            today = load(locked)         # a locked day never changes, even if the job runs again
        elif today["newest_day"] >= want or late:      # a run in the middle of the night must not lock a list on older numbers
            save(locked, today)

    all_days = [load(path("days", n)) for n in names[-KEEP_DAYS:]]
    clean.one_row_per_song(all_days, same)
    here = now.astimezone(WIB).date()
    top = own.tops(all_days) if mine else None
    for f in mine:
        own.locate(f, all_days)
        own.judge(f, all_days, here, top)
    today["mine"] = own.strips(mine, days, sources.Details(songs, now.date(), minutes=1), facts)       # beside the locked lists, never in them
    save(path("songs_info.json"), songs)
    genres.fill(known_genres, [x["artist_id"] for x in today["mine"] if x["artist_id"]], here)
    save(path("genres.json"), known_genres)
    for x in today["mine"]:
        x["genre"] = (known_genres.get(x["artist_id"]) or [None])[0]
    save(path("finds.json"), mine)
    save(path("sheet.json"), {"made": now.isoformat(timespec="seconds"), "rows": own.for_sheet(mine, today["mine"])})
    save(path("today.json"), today)

    results = load(path("results.json"), {"days": []})
    final = {j["date"]: j for j in results["days"] if j["closed"]}      # a closed day keeps its verdict for good
    folder = path("picks")
    for n in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if n[:10] not in final:
            final[n[:10]] = outcomes.judge(load(path("picks", n)), all_days, dt.date.fromisoformat(today["date"]))
    judged = [final[d] for d in sorted(final)]
    save(path("results.json"), {"updated": now.isoformat(timespec="seconds"), "score": {**outcomes.scoreboard(judged), "mine": own.score(mine)}, "days": judged})
    md = report(days, rows, picks, notes)
    with open(path("report.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md)

    # Last, so a slow download never delays today's list.
    if art["complete"] and (now.date() - dt.date.fromisoformat(art["updated"])).days >= ARTISTS_MAX_AGE and spent() < o.minutes:
        refresh(art)
    print(f"Finished in {spent():.1f} min")
    print("DAYS LEFT", len(left))
    # Lets the workflow skip its second pass, which would only repeat all of this.
    print("OLDER LEFT", sum(not done(d) for d in list(online)[-int(os.environ.get("DAYS") or 14):]))


if __name__ == "__main__":
    main()

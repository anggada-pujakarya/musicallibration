"""The smaller sources. Every one is a public API or an RSS feed; no page scraping."""
import datetime as dt
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote

from . import net

MB = "https://musicbrainz.org/ws/2/artist"
LB = "https://api.listenbrainz.org/1/"
KEXP = "https://api.kexp.org/v2/plays/?format=json&limit=200&ordering=-airdate"
# Headline and link only. "scope" says which underground lane a feed can support.
FEEDS = [
    {"name": "Pop Hari Ini", "url": "https://pophariini.com/feed", "scope": "ID"},
    {"name": "ParaPOP", "url": "https://parapop.net/feed", "scope": "ID"},
    {"name": "Whiteboard Journal", "url": "https://whiteboardjournal.com/feed", "scope": "ID"},
    {"name": "Musikeras", "url": "https://musikeras.com/feed", "scope": "ID"},
    {"name": "Sound Corners", "url": "https://soundcorners.com/feed", "scope": "ID"},
    {"name": "Bandcamp Daily", "url": "https://daily.bandcamp.com/feed", "scope": "GLOBAL"},
]


def indonesian_artists(old=None, offset=0, minutes=60, clock=time.monotonic):
    """Every artist MusicBrainz lists under Indonesia. Returns (artists, next_offset); next_offset is 0 when the list is complete.

    MusicBrainz often answers "busy", so this stops after `minutes` and the next run carries on from the same place.
    Artists already known are never removed."""
    found, total, end, failed = dict(old or {}), offset + 1, clock() + minutes * 60, 0
    while offset < total:
        if clock() > end:
            print(f"MusicBrainz: out of time at {offset} of {total}")
            return found, offset
        try:
            b = net.get(MB, tries=8, wait=2, params={"query": "country:ID", "limit": 100, "offset": offset, "fmt": "json"}).json()
        except RuntimeError as e:
            failed += 1
            print("MusicBrainz is busy:", e)
            if failed >= 5:             # five long waits in a row on the same page: come back tomorrow
                return found, offset or 1
            continue
        failed = 0
        total = b["count"]
        for a in b["artists"]:
            found[a["id"]] = {"name": a["name"], "begin": (a.get("life-span") or {}).get("begin")}
        offset += 100
        time.sleep(1.2)  # their limit is one request a second
    return found, 0


def reach(ids):
    """{artist_id: lifetime listeners on ListenBrainz}. Artists with no data are left out, never counted as 0."""
    out, ids = {}, list(ids)
    for i in range(0, len(ids), 500):
        r = net.S.post(LB + "popularity/artist", json={"artist_mbids": ids[i:i + 500]}, timeout=60)
        if r.status_code == 429:
            time.sleep(int(r.headers.get("X-RateLimit-Reset-In", 10)) + 1)
            r = net.S.post(LB + "popularity/artist", json={"artist_mbids": ids[i:i + 500]}, timeout=60)
        r.raise_for_status()
        out.update({x["artist_mbid"]: x["total_user_count"] for x in r.json() if x.get("total_user_count") is not None})
        time.sleep(0.5)
    return out


def fresh_releases(days=90):
    p = {"days": days, "past": "true", "future": "false", "sort": "release_date"}
    return net.get(LB + "explore/fresh-releases/", params=p, timeout=120).json()["payload"]["releases"]


def kexp_picks(since, pages=15):
    """{artist_id: plays} for tracks KEXP's DJs aired since the given UTC time."""
    url, seen = KEXP, {}
    for _ in range(pages):
        b = net.get(url).json()
        for p in b["results"]:
            if dt.datetime.fromisoformat(p["airdate"]) < since:
                return seen
            for a in p.get("artist_ids") or []:
                seen[a] = seen.get(a, 0) + 1
        url = b.get("next")
        if not url:
            break
        time.sleep(1)
    return seen


def parse_feed(xml):
    out = []
    for it in ET.fromstring(xml).iter("item"):
        t, u, d = (it.findtext(k) for k in ("title", "link", "pubDate"))
        if t and u:
            try:
                day = parsedate_to_datetime(d).date().isoformat() if d else None
            except (TypeError, ValueError):
                day = None
            out.append({"title": t.strip(), "url": u.strip(), "date": day})
    return out


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).casefold()
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", s)).strip()


def safe_name(name):
    """True when a name is distinctive enough to match as text. "Ali", "Noah" and "Dere" are not."""
    k = norm(name)
    return bool(k) and (" " in k or len(k) > 5)


def mentions(items, names):
    """{artist_id: [item]} when a headline contains the artist's whole name.

    One-word names of 5 letters or fewer are skipped, because they are often ordinary words. So is any name two artists share.
    """
    by = {}
    for i, n in names.items():
        k = norm(n)
        if safe_name(n):
            by.setdefault(k, set()).add(i)
    by = {k: next(iter(v)) for k, v in by.items() if len(v) == 1}
    longest = max((k.count(" ") + 1 for k in by), default=0)
    out = {}
    for it in items:
        w, hit = norm(it["title"]).split(), set()
        for a in range(len(w)):
            for b in range(a + 1, min(len(w), a + longest) + 1):
                hit.add(by.get(" ".join(w[a:b])))
        for i in hit - {None}:
            out.setdefault(i, []).append(it)
    return out


def search_links(artist, title):
    """Always works, needs no account or API: opens the Spotify or YouTube Music app on a search for this song."""
    q = quote(f"{artist} {title}".strip(), safe="")
    return {"spotify": {"url": f"https://open.spotify.com/search/{q}", "exact": False},
            "ytmusic": {"url": f"https://music.youtube.com/search?q={q}", "exact": False}}


EXACT = {"spotify": re.compile(r"^https://open\.spotify\.com/(track|album)/[A-Za-z0-9]{22}$"),
         "ytmusic": re.compile(r"^https://music\.youtube\.com/(watch\?v=[\w-]{11}|playlist\?list=[\w-]+)$")}


def exact_links(entity):
    """Links people added to MusicBrainz for this song or release, checked against the only shapes we accept."""
    out = {}
    for rel in entity.get("relations") or []:
        u = (rel.get("url") or {}).get("resource", "")
        for k, shape in EXACT.items():
            if not rel.get("ended") and shape.match(u) and k not in out:
                out[k] = {"url": u, "exact": True}
    return out


def song_details(rec, release=None):
    """{'links': exact links, 'first': first release date} from MusicBrainz. Empty when it has nothing or does not answer.

    A release link is only used when the release is a single, because an album link would not open the song."""
    out = {"links": {}, "first": None}
    if not rec or rec.startswith("name:"):
        return out
    try:
        r = net.get(f"https://musicbrainz.org/ws/2/recording/{rec}", tries=5, wait=3, params={"inc": "url-rels", "fmt": "json"}).json()
        out["first"], out["links"] = r.get("first-release-date") or None, exact_links(r)
        time.sleep(1.2)
        if release and len(out["links"]) < 2:
            r = net.get(f"https://musicbrainz.org/ws/2/release/{release}", tries=5, wait=3,
                        params={"inc": "url-rels+release-groups", "fmt": "json"}).json()
            if (r.get("release-group") or {}).get("primary-type") == "Single":
                out["links"] = {**exact_links(r), **out["links"]}
            time.sleep(1.2)
    except RuntimeError as e:
        print("MusicBrainz:", e)
    return out

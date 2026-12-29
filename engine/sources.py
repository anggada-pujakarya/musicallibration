"""The smaller sources. Every one is a public API or an RSS feed; no page scraping."""
import datetime as dt
import os
import re
import tarfile
import time
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import orjson

from . import genres, net

DUMPS = "https://data.metabrainz.org/pub/musicbrainz/data/json-dumps/"
MIN_ARTISTS = 1000      # MusicBrainz lists thousands; far fewer means the file changed shape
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


def from_indonesia(a):
    area = a.get("area") or {}
    return a.get("country") == "ID" or "ID" in (area.get("iso-3166-1-codes") or []) or any(
        c.startswith("ID-") for c in area.get("iso-3166-2-codes") or [])


def indonesian_artists(old, today, folder):
    """Every artist MusicBrainz places in Indonesia, read from its own public artist file (CC0; genres CC BY-NC-SA).

    Asking the API page by page fails from GitHub, where MusicBrainz mostly answers "busy". The file is about 1.8 GB and takes
    some 35 minutes, so it is read once a week. Artists already known are never removed. `added` is the day we first knew them.
    `unique` says that no other artist in the world has the same name. Only then may a listen be matched by name alone, or
    Korea's SEVENTEEN would count for Indonesia's Seventeen."""
    last = net.get(DUMPS + "LATEST").text.strip()
    path = os.path.join(folder, "artist.tar.xz")
    net.fetch(f"{DUMPS}{last}/artist.tar.xz", path)
    found, n, names = dict(old or {}), 0, Counter()
    with tarfile.open(path, "r|xz") as tar:
        for m in tar:
            if m.name != "mbdump/artist":
                continue
            for line in tar.extractfile(m):
                a = orjson.loads(line)
                names[a["name"].strip().lower()] += 1
                if from_indonesia(a):
                    n += 1
                    tags = [g["name"] for g in sorted(a.get("genres") or [], key=lambda g: -g.get("count", 0))]
                    found[a["id"]] = {"name": a["name"], "begin": (a.get("life-span") or {}).get("begin"), "genre": genres.family(tags),
                                      "added": (found.get(a["id"]) or {}).get("added") or today}
    os.remove(path)
    if n < MIN_ARTISTS:
        raise RuntimeError(f"only {n} Indonesian artists in the MusicBrainz file, so it is not trusted")
    for x in found.values():
        x["unique"] = names[x["name"].strip().lower()] == 1
    return found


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


HOME = re.compile(r"indonesia|jakarta|java|jawa|bandung|yogyakarta|surabaya|malang|medan|bali|denpasar|semarang|surakarta|bogor|depok|bekasi|tangerang|"
                  r"makassar|palembang|padang|manado|ambon|kupang|banjarmasin|pontianak|lombok|sumatra|sulawesi|kalimantan|papua|aceh", re.I)


def song_facts(recs):
    """{recording id: {'year', 'cover' (a release with a cover, or None), 'areas': {artist id: place or None}}} from ListenBrainz."""
    out, recs = {}, [r for r in dict.fromkeys(recs) if r and not r.startswith("name:")]
    for i in range(0, len(recs), 25):
        for attempt in range(3):
            r = net.S.post(LB + "metadata/recording/", json={"recording_mbids": recs[i:i + 25], "inc": "artist release"}, timeout=60)
            if r.status_code != 429:
                break
            time.sleep(int(r.headers.get("X-RateLimit-Reset-In", 10)) + 1)
        r.raise_for_status()
        for rec, x in r.json().items():
            rel, art = x.get("release") or {}, x.get("artist") or {}
            out[rec] = {"year": rel.get("year"), "cover": rel.get("caa_release_mbid") if rel.get("caa_id") else None,
                        "areas": {a.get("artist_mbid"): a.get("area") for a in art.get("artists") or []}}
        time.sleep(0.5)
    return out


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
    """{'links': exact links, 'first': first release date} from MusicBrainz. Raises RuntimeError when it does not answer.

    A release link is only used when the release is a single, because an album link would not open the song."""
    r = net.get(f"https://musicbrainz.org/ws/2/recording/{rec}", tries=4, wait=2, params={"inc": "url-rels", "fmt": "json"}).json()
    out = {"links": exact_links(r), "first": r.get("first-release-date") or None}
    time.sleep(1.2)
    if release and len(out["links"]) < 2:
        r = net.get(f"https://musicbrainz.org/ws/2/release/{release}", tries=4, wait=2, params={"inc": "url-rels+release-groups", "fmt": "json"}).json()
        if (r.get("release-group") or {}).get("primary-type") == "Single":
            out["links"] = {**exact_links(r), **out["links"]}
        time.sleep(1.2)
    return out


class Details:
    """Song details with a memory. MusicBrainz is often busy, so what it did answer is kept and the rest is asked again tomorrow."""

    def __init__(self, cache, today, ask=song_details, minutes=2, clock=time.monotonic):
        self.cache, self.today, self.ask, self.clock, self.end, self.misses = cache, today, ask, clock, clock() + minutes * 60, 0

    def __call__(self, rec, release=None):
        blank = {"links": {}, "first": None}
        if not rec or rec.startswith("name:"):
            return blank
        old = self.cache.get(rec)
        if old and (self.today - dt.date.fromisoformat(old["asked"])).days < 21:
            return old
        if self.misses < 3 and self.clock() < self.end:
            try:
                self.cache[rec] = {**self.ask(rec, release), "asked": self.today.isoformat()}
                self.misses = 0
            except RuntimeError as e:
                self.misses += 1
                print("MusicBrainz:", e)
        return self.cache.get(rec) or blank

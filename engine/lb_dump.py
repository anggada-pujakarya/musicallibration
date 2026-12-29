"""ListenBrainz daily files (CC0) -> small daily counts per artist and per song.

A daily file holds one row per listen, with an anonymous listener number. That number is used only to count
different people inside this process. It is never saved, printed or published.
"""
import datetime as dt
import os
import re
import shutil
import tarfile

import duckdb

from . import net

BASE = "https://data.metabrainz.org/pub/musicbrainz/listenbrainz/incremental/"
NAME = re.compile(r"listenbrainz-dump-(\d+)-(\d{8})-(\d{6})-incremental")
MIN_BYTES = 5_000_000      # every date also has a near-empty twin file
FRESH_HOURS = 48           # ignore old listening history that someone imported that day
SONG_MIN_LISTENERS = 5     # songs by non-Indonesian artists need this many people to be kept
ARTIST_MIN_LISTENERS = 3   # same, for artists
# A "listener of Indonesian music" played at least this many Indonesian tracks that day, and this share of their day.
# It describes one day of listening. It is not a guess about who or where anyone is, and the group is never saved.
FAN_MIN_PLAYS, FAN_MIN_SHARE = 3, 0.1
CHART_SIZE = 2500
RULES = 2      # raise this when the counting changes, so days that are still online are counted again


def parse_index(html):
    """[(dump_id, 'YYYYMMDD', 'HHMMSS')], oldest first, no repeats."""
    return sorted({m.groups() for m in NAME.finditer(html)}, key=lambda g: int(g[0]))


def spark_url(g):
    n = "-".join(g)
    return f"{BASE}listenbrainz-dump-{n}-incremental/listenbrainz-spark-dump-{n}-incremental.tar"


def pick_daily(dumps, size_of):
    """One file per date: the largest, if it is a real one. A file made on date D covers listening on D-1."""
    best = {}
    for g in dumps:
        size = size_of(g)
        if size >= MIN_BYTES and size > best.get(g[1], (0, None))[0]:
            best[g[1]] = (size, g)
    out = {}
    for d, (size, g) in sorted(best.items()):
        day = dt.datetime.strptime(d, "%Y%m%d").date() - dt.timedelta(days=1)
        out[day.isoformat()] = (g, size)
    return out


SEEN = {}      # what the server answered for each file, for the report: {(id, date, time): "size, when it was put online"}


def available_days():
    dumps = parse_index(net.get(BASE).text)

    def size_of(g):
        r = net.S.head(spark_url(g), timeout=60, allow_redirects=True)
        size = int(r.headers.get("content-length", 0)) if r.ok else 0
        SEEN[g] = f"{size / 1e6:.0f} MB, online {r.headers.get('last-modified', '?')}" if r.ok else f"HTTP {r.status_code}"
        return size

    return pick_daily(dumps, size_of)


def will_not_come(day):
    """On a normal date one of the two files is real and arrives between 07:50 and 10:20 WIB. When both are there and empty, as on 23 and
    29 December 2026, that day has no public file."""
    made = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).strftime("%Y%m%d")
    return sum(g[1] == made and s.startswith("0 MB") for g, s in SEEN.items()) >= 2


def download(g, folder):
    """Downloads one day, checks the published checksum and unpacks only the parquet files."""
    url, tar_path = spark_url(g), os.path.join(folder, "day.tar")
    got = net.fetch(url, tar_path)
    try:
        want = net.get(url + ".sha256", tries=2).text.split()[0].lower()
    except RuntimeError:
        want = None
    if want and want != got:
        raise RuntimeError(f"checksum mismatch for {url}")
    paths = []
    with tarfile.open(tar_path) as tar:
        for m in tar:
            if m.isfile() and m.name.endswith(".parquet"):
                p = os.path.join(folder, f"{len(paths)}.parquet")
                with tar.extractfile(m) as f, open(p, "wb") as o:
                    shutil.copyfileobj(f, o, 1 << 20)
                paths.append(p)
    os.remove(tar_path)
    return paths


def aggregate(paths, day, indo, db=None):
    """Counts one UTC day. `indo` is {artist_id: name to match, or None when the name is too common to match safely}.

    Returns (artists, songs, chart, totals). `chart` ranks songs by how many listeners of Indonesian music played them,
    and may include foreign songs, because those can be hits in Indonesia too."""
    con = db or duckdb.connect()
    con.execute("SET TimeZone='UTC'")
    con.execute("CREATE OR REPLACE TEMP TABLE indo(id VARCHAR, nm VARCHAR)")
    if indo:
        con.executemany("INSERT INTO indo VALUES (?, ?)", [[i, n.strip().lower() if n else None] for i, n in indo.items()])
    src = "read_parquet([" + ",".join("'" + p.replace("'", "''") + "'" for p in paths) + "])"
    kind = {c[0]: c[1] for c in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()}["listened_at"]
    ts = "to_timestamp(listened_at)" if "INT" in kind else "listened_at"
    end = dt.datetime.fromisoformat(day) + dt.timedelta(days=1)
    start = end - dt.timedelta(hours=FRESH_HOURS)
    # ListenBrainz could not match every listen to its database. For those, an exact and unambiguous artist name is enough.
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE l AS
        SELECT x.u, x.artist_name, x.recording_name, x.rel, x.rec IS NOT NULL AS matched, x.ids IS NULL AND n.id IS NOT NULL AS by_name,
               coalesce(x.ids, CASE WHEN n.id IS NOT NULL THEN [n.id] END) AS ids,
               coalesce(x.rec, 'name:' || md5(lower(trim(x.artist_name)) || '|' || lower(trim(x.recording_name)))) AS rec
        FROM (SELECT user_id AS u, artist_name, recording_name, CAST(recording_mbid AS VARCHAR) AS rec,
                     CAST(release_mbid AS VARCHAR) AS rel, CAST(artist_credit_mbids AS VARCHAR[]) AS ids
              FROM {src}
              WHERE CAST({ts} AS TIMESTAMP) >= TIMESTAMP '{start}' AND CAST({ts} AS TIMESTAMP) < TIMESTAMP '{end}') x
        LEFT JOIN (SELECT nm, any_value(id) AS id FROM indo WHERE nm IS NOT NULL GROUP BY nm HAVING count(*) = 1) n
               ON x.ids IS NULL AND n.nm = lower(trim(x.artist_name))""")
    n, people, matched, named = con.execute("SELECT count(*), count(DISTINCT u), count(*) FILTER (WHERE matched), count(*) FILTER (WHERE by_name) FROM l").fetchone()
    con.execute("""
        CREATE OR REPLACE TEMP TABLE au AS
        SELECT id, u, count(*) AS c, any_value(artist_name) FILTER (WHERE len(ids) = 1) AS nm
        FROM (SELECT unnest(list_distinct(ids)) AS id, u, ids, artist_name FROM l WHERE ids IS NOT NULL) GROUP BY id, u""")
    artists = con.execute(f"""
        SELECT au.id, mode(au.nm) AS name, CAST(sum(c) AS BIGINT) AS listens, count(*) AS listeners,
               max(c) / sum(c) AS top_share, any_value(indo.id) IS NOT NULL AS indo
        FROM au LEFT JOIN indo ON indo.id = au.id GROUP BY au.id
        HAVING indo OR count(*) >= {ARTIST_MIN_LISTENERS} ORDER BY listeners DESC, au.id""")
    cols = [c[0] for c in artists.description]
    artists = [dict(zip(cols, r)) for r in artists.fetchall()]
    con.execute("""
        CREATE OR REPLACE TEMP TABLE ir AS
        SELECT DISTINCT rec, TRUE AS indo FROM (SELECT rec, unnest(ids) AS id FROM l) JOIN indo USING (id)""")
    songs = con.execute(f"""
        SELECT l.rec, mode(recording_name) AS title, mode(artist_name) AS artist, mode(rel) AS release,
               any_value(ids) AS artist_ids, count(*) AS listens, count(DISTINCT u) AS listeners, any_value(ir.indo) IS NOT NULL AS indo
        FROM l LEFT JOIN ir ON ir.rec = l.rec WHERE l.rec IS NOT NULL AND (matched OR ir.indo) GROUP BY l.rec
        HAVING indo OR count(DISTINCT u) >= {SONG_MIN_LISTENERS} ORDER BY listeners DESC, l.rec""")
    cols = [c[0] for c in songs.description]
    songs = [dict(zip(cols, r)) for r in songs.fetchall()]
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE fans AS
        SELECT u FROM l LEFT JOIN ir ON ir.rec = l.rec GROUP BY u
        HAVING count(ir.indo) >= {FAN_MIN_PLAYS} AND count(ir.indo) >= {FAN_MIN_SHARE} * count(*)""")
    fans = con.execute("SELECT count(*) FROM fans").fetchone()[0]
    # How big the group would be under looser rules. Only the sizes, to help choose the limits.
    sizes = con.execute("""SELECT count(*) FILTER (WHERE k >= 1), count(*) FILTER (WHERE k >= 2 AND k >= 0.1 * c), count(*) FILTER (WHERE k >= 3 AND k >= 0.1 * c)
        FROM (SELECT count(ir.indo) AS k, count(*) AS c FROM l LEFT JOIN ir ON ir.rec = l.rec GROUP BY u)""").fetchone()
    chart = con.execute(f"""
        SELECT l.rec, mode(recording_name) AS title, mode(artist_name) AS artist, mode(rel) AS release, any_value(ids) AS artist_ids,
               count(DISTINCT u) AS listeners, count(*) AS listens, any_value(ir.indo) IS NOT NULL AS indo
        FROM l JOIN fans USING (u) LEFT JOIN ir ON ir.rec = l.rec WHERE l.rec IS NOT NULL GROUP BY l.rec
        HAVING count(DISTINCT u) >= 2 OR any_value(ir.indo) IS NOT NULL ORDER BY listeners DESC, listens DESC, l.rec LIMIT {CHART_SIZE}""")
    cols = [c[0] for c in chart.description]
    chart = [dict(zip(cols, r)) for r in chart.fetchall()]
    return artists, songs, chart, {"day": day, "listens": n, "listeners": people, "matched": round(matched / n, 4) if n else None,
                                   "by_name": named, "fans": fans, "rules": RULES,
                                   "group_sizes": dict(zip(("any", "2_and_10pct", "3_and_10pct"), sizes))}

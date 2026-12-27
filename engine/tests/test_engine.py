import datetime as dt
import io
import os
import tarfile

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from engine import genres, lb_dump, outcomes, picks, run, score, sources

ID1, ID2, G1 = "670819eb-9d1a-4f54-baf1-738bf3b33015", "bca05979-5463-4409-8c4d-e15c6b24bdb5", "0b426ef7-ea85-495e-8790-f5d6976731ee"
DAY = "2026-12-26"


def rows():
    t = dt.datetime(2026, 12, 26, 12, tzinfo=dt.timezone.utc)
    r = lambda u, name, ids, song, rec, when=t: dict(
        listened_at=when, created=when, user_id=u, recording_msid="m", artist_name=name, artist_credit_id=1, release_name="R",
        release_mbid="rel", recording_name=song, recording_mbid=rec, artist_credit_mbids=ids)
    out = [r(1, "Bernadya", [ID1], "A", "s1") for _ in range(9)] + [r(2, "Bernadya", [ID1], "A", "s1")]
    out += [r(3, "Bernadya & Hindia", [ID1, ID2], "B", "s2")]
    out += [r(u, "Mandrake Handshake", [G1], "C", "s3") for u in range(10, 16)]
    out += [r(20, "Tiny Global", ["g2"], "D", "s4"), r(21, "Unmatched", None, "E", None)]
    out += [r(1, "Bernadya", [ID1], "Old", "s9", t - dt.timedelta(days=400))]        # imported history
    return out


def write(p, unit="us", as_int=False):
    t = pa.Table.from_pylist(rows())
    col = t["listened_at"].cast(pa.timestamp(unit, "UTC"))
    if as_int:
        col = pa.array([int(x["listened_at"].timestamp()) for x in rows()], pa.int64())
    pq.write_table(t.set_column(0, "listened_at", col), p)


@pytest.mark.parametrize("as_int", [False, True])
def test_aggregate_counts_people_not_plays(tmp_path, as_int):
    p = str(tmp_path / "0.parquet")
    write(p, as_int=as_int)
    a, s, chart, t = lb_dump.aggregate([p], DAY, {ID1: "Bernadya", ID2: "Hindia"})
    a, s = {x["id"]: x for x in a}, {x["rec"]: x for x in s}
    assert (a[ID1]["listens"], a[ID1]["listeners"], a[ID1]["indo"]) == (11, 3, True)
    assert a[ID1]["name"] == "Bernadya" and a[ID1]["top_share"] == pytest.approx(9 / 11)
    assert a[ID2]["listeners"] == 1                # Indonesian artists are kept however small
    assert "g2" not in a and "s4" not in s         # small global ones are not
    assert a[G1]["listeners"] == 6 and not a[G1]["indo"]
    assert "s9" not in s                           # imported history is ignored
    assert s["s1"]["listeners"] == 2 and s["s2"]["indo"]
    assert t["listens"] == 19 and t["matched"] == pytest.approx(18 / 19, abs=1e-4)
    assert t["fans"] == 1 and [(c["rec"], c["listeners"]) for c in chart] == []   # one fan alone never makes a chart
    assert not any("user" in k or k == "u" for x in list(a.values()) + list(s.values()) for k in x)


def test_unmatched_listens_and_the_indonesia_chart(tmp_path):
    t = dt.datetime(2026, 12, 26, 12, tzinfo=dt.timezone.utc)
    r = lambda u, name, ids, song, rec: dict(listened_at=t, user_id=u, artist_name=name, release_mbid=None, recording_name=song,
                                             recording_mbid=rec, artist_credit_mbids=ids)
    rows = []
    for u in range(5):                                             # five people who play Indonesian music
        rows += [r(u, "Denny Caknan ", None, "Sanes", None)] * 3 + [r(u, "Bernadya", [ID1], "A", "s1")] + [r(u, "SZA", ["g1"], "Hit", "g")]
    rows += [r(9, "Denny Caknan", None, "Sanes", None)] + [r(9, "BTS", ["g2"], "SWIM", "b")] * 40       # one track among many
    rows += [r(u, "BTS", ["g2"], "SWIM", "b") for u in range(20, 60)]
    rows += [r(70, "Ali", None, "X", None)]
    pq.write_table(pa.Table.from_pylist(rows, schema=pa.schema([
        ("listened_at", pa.timestamp("us", "UTC")), ("user_id", pa.int64()), ("artist_name", pa.string()), ("release_mbid", pa.string()),
        ("recording_name", pa.string()), ("recording_mbid", pa.string()), ("artist_credit_mbids", pa.list_(pa.string()))])), str(tmp_path / "p"))
    a, s, chart, tot = lb_dump.aggregate([str(tmp_path / "p")], DAY, {ID1: "Bernadya", "dc": "Denny Caknan", "ali": None})
    a = {x["id"]: x for x in a}
    assert a["dc"]["listeners"] == 6 and "ali" not in a            # exact name works, a too-common name is left alone
    assert tot["fans"] == 5 and tot["by_name"] == 16
    assert [(c["title"], c["listeners"], c["indo"]) for c in chart] == [("Sanes", 5, True), ("Hit", 5, False), ("A", 5, True)]
    assert "BTS" not in {c["artist"] for c in chart}               # a foreign fan campaign cannot buy its way in


def test_download_reads_a_real_shaped_tar(tmp_path, monkeypatch):
    p = tmp_path / "x.parquet"
    write(str(p))
    root, buf = "listenbrainz-spark-dump-2875-20261227-000003-incremental/", io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for n, b in (("SCHEMA_SEQUENCE", b"9"), ("COPYING", b"x" * 6390), ("0.parquet", p.read_bytes())):
            i = tarfile.TarInfo(root + n)
            i.size = len(b)
            tar.addfile(i, io.BytesIO(b))
    import hashlib
    digest = [hashlib.sha256(buf.getvalue()).hexdigest()]

    class R:
        def __init__(s, b, text=""): s.raw, s.text = io.BytesIO(b), text
        def __enter__(s): return s
        def __exit__(s, *a): pass
    def fetch(u, path):
        with open(path, "wb") as f:
            f.write(buf.getvalue())
        return hashlib.sha256(buf.getvalue()).hexdigest()
    monkeypatch.setattr(lb_dump.net, "fetch", fetch)
    monkeypatch.setattr(lb_dump.net, "get", lambda u, **k: R(b"", digest[0] + "  f"))
    got = lb_dump.download(("2875", "20261227", "000003"), str(tmp_path))
    assert len(got) == 1 and lb_dump.aggregate(got, DAY, {ID1: None})[3]["listens"] == 19
    digest[0] = "0" * 64
    with pytest.raises(RuntimeError, match="checksum"):
        lb_dump.download(("2875", "20261227", "000003"), str(tmp_path))


def test_picks_the_big_twin_and_labels_the_day_before():
    html = "".join(f'<a href="listenbrainz-dump-{n}-incremental/">x</a>' for n in
                   ("2875-20261227-000003", "2876-20261227-000003", "2874-20261226-000003", "2873-20261226-000003"))
    size = {"2875": 439e6, "2876": 20e3, "2874": 20e3, "2873": 863e6}
    got = lb_dump.pick_daily(lb_dump.parse_index(html), lambda g: size[g[0]])
    assert {d: v[0][0] for d, v in got.items()} == {"2026-12-25": "2873", "2026-12-26": "2875"}


def flat_world(n=400, days=28, seed=1):
    rng = np.random.default_rng(seed)
    return rng.poisson(rng.gamma(2, 10, n)[:, None] * np.ones(days)).astype(float)


def test_steady_climb_beats_flat_noise_and_tiny_numbers():
    y, t = flat_world(), np.arange(28)
    y[0], y[1], y[2] = np.round(10 * np.exp(.05 * t)), 10, 0
    y[2, -3:] = 2                                    # 0 to 6 plays: huge in percent, almost no evidence
    slope, sd, spike = score.trend(y, np.full(28, 1000.0))
    s = score.underground_score(score.forecast(slope, sd, 28)[1], spike)
    assert np.argmax(s) == 0 and s[0] > s[2] + 1
    assert abs(slope[1]) < 0.01


def test_a_one_week_spike_ranks_below_a_climb():
    y, t = flat_world(), np.arange(28)
    y[0], y[1] = np.round(20 * np.exp(.04 * t)), 20
    y[1, -6:] = 60
    slope, sd, spike = score.trend(y, np.full(28, 1000.0))
    s = score.underground_score(score.forecast(slope, sd, 28)[1], spike)
    assert spike[1] > 1 > spike[0] and s[0] > s[1]


def test_site_wide_growth_is_not_credited_to_artists():
    site = 1000 * np.exp(.03 * np.arange(28))
    y = np.random.default_rng(2).poisson(30 * (site / site.mean()) * np.ones((400, 28))).astype(float)
    slope, _, _ = score.trend(y, site)
    assert abs(np.median(slope)) < 0.003


def test_one_superfan_lowers_the_score():
    s = score.underground_score([0.3, 0.3], 0, [0, 0], None, [0.1, 0.9])
    assert s[0] > s[1]


def test_headline_matching_is_whole_name_and_skips_ordinary_words():
    items = [{"title": "Milledenials Rilis Single Baru"}, {"title": "Ali dan Noah pergi"}, {"title": "Grrrl Gang’s new EP"}, {"title": "Sunwichita"}]
    names = {"a": "Milledenials", "b": "Ali", "c": "Noah", "d": "Grrrl Gang", "e": "Sunwich", "f": "Milledenials Band"}
    assert set(sources.mentions(items, names)) == {"a", "d"}


def test_feed_parsing():
    x = b"<rss><channel><item><title>A &amp; B</title><link>https://e/x</link><pubDate>Fri, 25 Dec 2026 10:00:00 +0700</pubDate></item><item><title>no link</title></item></channel></rss>"
    assert sources.parse_feed(x) == [{"title": "A & B", "url": "https://e/x", "date": "2026-12-25"}]


def test_report_and_lanes():
    def day(j):
        art = [dict(id=ID1, name="Up", listens=9, listeners=2 + 2 * j, top_share=.2, indo=True),
               dict(id=G1, name="Glob", listens=99, listeners=20 + 4 * j, top_share=.1, indo=False)]
        art += [dict(id=f"g{i}", name=f"G{i}", listens=50, listeners=20 + (i + j) % 5, top_share=.1, indo=False) for i in range(60)]
        return {"totals": dict(day=f"2026-12-{10 + j}", listens=1000, listeners=500, matched=.9, by_name=7, fans=12), "chart": [dict(rec="s", title="T", artist="Up", listeners=3, listens=5, indo=True)], "artists": art,
                "songs": [dict(rec="s", title="T|x", artist="Up", listeners=3, listens=5, indo=True)]}
    days = [day(j) for j in range(12)]
    reach = {ID1: 100, G1: 800, **{f"g{i}": 900 for i in range(60)}}
    rows = run.rank(days, reach, {})
    assert [r["name"] for r in run.lane(rows, "ID")] == ["Up"]
    assert run.lane(rows, "GLOBAL")[0]["name"] == "Glob"
    md = run.report(days, rows, {G1: ["KEXP"]}, ["note"])
    assert "| 1 | Up | T | 21 | ID |" in md and "Collecting data: 12 of 28" in md and "T/x" in md and "KEXP" in md and "Underground Indonesia" in md
    assert "Underground" not in run.report(days[:5], run.rank(days[:5], reach), {}, [])   # too little history: no ranking
    assert run.lane(run.rank(days, {}, {}), "ID") == []      # unknown reach is unknown, not small


def test_whole_job_runs_twice_without_repeating_work(tmp_path, monkeypatch, capsys):
    calls, busy = [], [True]                      # the artist file cannot be read on the first run
    os.makedirs(tmp_path / "data")
    (tmp_path / "data/artists_id.json").write_text(run.json.dumps({"updated": "2026-12-27", "complete": False, "artists": {ID1: {"name": "Bernadya"}}}))

    def listing(old, today, folder):
        if busy and busy.pop():
            raise RuntimeError("busy")
        return {**old, ID1: {"name": "Bernadya", "genre": "pop", "added": today}, ID2: {"name": "Hindia", "genre": None, "added": today}}

    def download(g, folder):
        calls.append(g)
        if g == "bad":
            raise RuntimeError("checksum mismatch")
        p = f"{folder}/0.parquet"
        write(p)
        return [p]
    monkeypatch.setattr(lb_dump, "available_days", lambda: {DAY: ("ok", 9e8), "2026-12-25": ("bad", 9e8)})
    monkeypatch.setattr(lb_dump, "download", download)
    monkeypatch.setattr(sources, "indonesian_artists", listing)
    monkeypatch.setattr(sources, "kexp_picks", lambda since: {G1: 2})
    monkeypatch.setattr(sources.net, "get", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline")))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "sum.md"))
    monkeypatch.setattr("sys.argv", ["run", "--out", str(tmp_path / "data")])
    run.main()
    out = capsys.readouterr().out
    assert "| 1 | Bernadya | A | 2 | 10 |" in out and "2026-12-25 failed" in out and "Pop Hari Ini failed" in out
    assert "Indonesian artist list failed: RuntimeError: busy" in out and "DAYS LEFT 1" in out
    run.main()
    assert calls.count("ok") == 2                                 # counted again, now with the full artist list
    run.main()
    assert calls.count("ok") == 2 and calls.count("bad") == 3     # finished days are kept, failed ones are tried again
    assert "user_id" not in (run.json.dumps(run.load(str(tmp_path / "data/days" / (DAY + ".json.gz")))))


def test_links_fall_back_to_search_and_accept_only_real_song_links():
    s = sources.search_links("Tenxi & Naykilla", "Garam & Madu / Sakit?")
    assert s["spotify"]["url"] == "https://open.spotify.com/search/Tenxi%20%26%20Naykilla%20Garam%20%26%20Madu%20%2F%20Sakit%3F"
    assert not s["ytmusic"]["exact"]
    rel = lambda u, **k: {"url": {"resource": u}, **k}
    good = "https://open.spotify.com/track/" + "a" * 22
    got = sources.exact_links({"relations": [rel("https://evil.example/open.spotify.com/track/" + "a" * 22), rel("https://open.spotify.com/artist/" + "b" * 22),
                                             rel("https://open.spotify.com/track/" + "c" * 22, ended=True), rel(good),
                                             rel("https://music.youtube.com/watch?v=abcdefghijk")]})
    assert got["spotify"] == {"url": good, "exact": True} and got["ytmusic"]["exact"]


def test_album_links_are_not_used_for_a_song(monkeypatch):
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    kind = ["Album"]
    album = {"relations": [{"url": {"resource": "https://open.spotify.com/album/" + "z" * 22}}]}

    class R:
        def __init__(s, b): s.b = b
        def json(s): return s.b
    monkeypatch.setattr(sources.net, "get", lambda u, **k: R({"first-release-date": "2026-11-27"} if "/recording/" in u else {**album, "release-group": {"primary-type": kind[0]}}))
    assert sources.song_details("r", "x") == {"links": {}, "first": "2026-11-27"}
    kind[0] = "Single"
    assert sources.song_details("r", "x")["links"]["spotify"]["exact"]


def many_days(n):
    """Up-and-coming song by an Indonesian artist, a chart full of steady hits, and one foreign steady song."""
    out = []
    for j in range(n):
        chart = [dict(rec=f"h{i}", title=f"H{i}", artist=f"Star {i}", release=None, artist_ids=[f"s{i}"], listeners=30 + (i + j) % 3, listens=90, indo=True) for i in range(50)]
        chart += [dict(rec="up", title="Naik", artist="Up", release="relup", artist_ids=[ID1], listeners=2 + j // 3, listens=9, indo=True),
                  dict(rec="flat", title="Datar", artist="Flat", release=None, artist_ids=["f"], listeners=5, listens=9, indo=False)]
        art = [dict(id=ID1, name="Up", listens=9, listeners=2 + j, top_share=.2, indo=True)]
        art += [dict(id=f"g{i}", name=f"G{i}", listens=50, listeners=20 + (i + j) % 5, top_share=.1, indo=False) for i in range(60)]
        out.append({"totals": dict(day=f"d{j:02}", listens=1000, listeners=500, matched=.9, by_name=7, fans=100), "artists": art, "chart": chart,
                    "songs": [dict(rec="up", title="Naik", artist="Up", release="relup", artist_ids=[ID1], listeners=3, listens=5, indo=True)]})
    return out


def test_daily_list_has_codes_reasons_links_and_reveals_at_nine():
    days = many_days(28)
    rows = run.rank(days, {ID1: 100, **{f"g{i}": 900 for i in range(60)}}, {})
    now = dt.datetime(2027, 1, 14, 1, 23, tzinfo=dt.timezone.utc)
    t = picks.build(days, rows, {ID1: ["Pop Hari Ini"]}, now, details=lambda rec, rel: {"links": {}, "first": "2027-01-01"})
    assert t["date"] == "2027-01-14" and t["visible_from"] == "2027-01-14T09:00:00+07:00" and t["ready"]
    a1 = t["hits"][0]
    assert (a1["code"], a1["artist"], a1["song"]) == ("A1", "Up", "Naik")
    assert len(a1["line"]) == 28 and a1["artist_id"] == ID1 and t["line_from"] == "d00"
    assert a1["why"]["en"] == "2.7 to 9.7 listeners a day over 28 days. Picked by Pop Hari Ini."
    assert a1["why"]["id"] == "2,7 ke 9,7 pendengar per hari dalam 28 hari. Dipilih Pop Hari Ini."
    assert not {h["rec"] for h in t["hits"]} & {f"h{i}" for i in range(50)}       # never a song already in the top 50
    assert t["underground_id"][0]["code"] == "B1" and t["underground_id"][0]["song"] == "Naik"
    assert all(x["links"]["spotify"]["url"] and x["links"]["ytmusic"]["url"] for k in ("hits", "underground_id", "underground_global", "chart") for x in t[k])
    assert not picks.build(days[:12], rows, {}, now, details=lambda *a: {"links": {}, "first": None})["ready"]
    assert picks.build(days[:5], [], {}, now, details=lambda *a: {"links": {}, "first": None})["hits"] == []
    run.json.dumps(t)


def test_artist_list_from_the_public_file(tmp_path, monkeypatch):
    rows = [{"id": "a", "name": "Hindia", "country": "ID", "area": {"iso-3166-1-codes": ["ID"]}, "genres": [{"name": "indie pop", "count": 2}], "life-span": {"begin": "2018"}},
            {"id": "b", "name": "Kota", "country": None, "area": {"iso-3166-2-codes": ["ID-JK"]}},
            {"id": "c", "name": "ID", "country": "US", "area": {"iso-3166-1-codes": ["US"]}, "disambiguation": "ID"},
            {"id": "d", "name": "KOTA", "country": "KR", "area": None}]
    body = "\n".join(run.json.dumps(r) for r in rows).encode()

    def fetch(u, path):
        assert u.endswith("json-dumps/20261226-001001/artist.tar.xz")
        with tarfile.open(path, "w:xz") as tar:
            for n, b in (("TIMESTAMP", b"x"), ("mbdump/artist", body)):
                i = tarfile.TarInfo(n)
                i.size = len(b)
                tar.addfile(i, io.BytesIO(b))
    monkeypatch.setattr(sources.net, "fetch", fetch)
    monkeypatch.setattr(sources.net, "get", lambda u, **k: type("R", (), {"text": "20261226-001001\n"}))
    monkeypatch.setattr(sources, "MIN_ARTISTS", 2)
    got = sources.indonesian_artists({"a": {"name": "old", "added": "2026-12-01"}, "z": {"name": "Kept"}}, "2026-12-27", str(tmp_path))
    assert set(got) == {"a", "b", "z"} and got["b"]["added"] == "2026-12-27"
    assert got["a"] == {"name": "Hindia", "begin": "2018", "genre": "indie", "added": "2026-12-01", "unique": True}
    assert not got["b"]["unique"]            # a Korean act has the same name, so text alone proves nothing
    monkeypatch.setattr(sources, "MIN_ARTISTS", 3)
    with pytest.raises(RuntimeError, match="not trusted"):
        sources.indonesian_artists({}, "2026-12-27", str(tmp_path))


def test_download_carries_on_after_a_cut(tmp_path, monkeypatch):
    whole, asked = bytes(range(256)) * 40, []

    class R:
        def __init__(s, start, stop, code): s.b, s.status_code, s.headers = whole[start:stop], code, {"content-length": str(len(whole) - start)}
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def iter_content(s, n): yield s.b

    def get(url, headers, **k):
        asked.append(headers.get("Range"))
        return R(4000, None, 206) if headers else R(0, 4000, 200)
    monkeypatch.setattr(sources.net.S, "get", get)
    monkeypatch.setattr(sources.net.time, "sleep", lambda s: None)
    import hashlib
    p = str(tmp_path / "f")
    assert sources.net.fetch("https://e/f", p) == hashlib.sha256(whole).hexdigest() and asked == [None, "bytes=4000-"]


def test_song_details_are_remembered_and_busy_answers_are_not():
    asked, busy = [], [True]

    def ask(rec, release):
        asked.append(rec)
        if busy.pop() if busy else False:
            raise RuntimeError("busy")
        return {"links": {}, "first": "2026-12-01"}
    cache, d0 = {}, dt.date(2026, 12, 27)
    d = sources.Details(cache, d0, ask)
    assert d("x")["first"] is None and "x" not in cache          # busy: nothing is stored, so tomorrow asks again
    assert d("x")["first"] == "2026-12-01" and d("x")["first"] == "2026-12-01" and asked == ["x", "x"]
    assert d("name:abc")["first"] is None and len(asked) == 2
    assert sources.Details(cache, d0 + dt.timedelta(days=30), ask)("x")["asked"] == "2027-01-26"


def test_a_newly_listed_artist_does_not_look_like_a_jump_from_zero():
    day = lambda d, here: {"totals": {"day": d, "listeners": 10, "listed": d}, "artists": [dict(id=ID1, name="N", listeners=2, top_share=.5, indo=True)] if here else []}
    days = [day("2026-12-20", False), day("2026-12-27", True), day("2026-12-28", False)]
    assert list(run.matrix(days, {ID1: "2026-12-27"})[1][0]) == [1.0, 2.0, 0.0]


def test_genre_families_and_cache(monkeypatch):
    f = genres.family
    assert [f([x]) for x in ("dangdut koplo", "pop punk", "death metal", "indie pop", "pop rock", "k-pop", "hip hop", "field recording")] == \
        ["dangdut", "punk", "metal", "indie", "rock", "pop", "hiphop", None]
    assert f([]) is None and f(["unheard-of", "city pop"]) == "jazzsoul"
    monkeypatch.setattr(genres.time, "sleep", lambda s: None)
    asked, day = [], dt.date(2027, 1, 14)
    cache = {"old": ["pop", "2026-11-01"], "new": ["rock", "2027-01-10"]}
    genres.fill(cache, ["old", "new", "x", "x"], day, ask=lambda a: asked.append(a) or None)
    assert asked == ["old", "x"] and cache["x"] == [None, "2027-01-14"] and cache["new"][0] == "rock"


def test_outcomes_are_right_wrong_or_open():
    d0 = dt.date(2027, 1, 14)
    song = lambda rec, n: dict(rec=rec, title=rec, artist=rec, release=None, artist_ids=[], listeners=n, listens=n, indo=True)

    def saved(j):
        steady = [song(f"h{i}", 30) for i in range(49)]
        late = [song("win", 99)] if j >= 10 else []
        return {"totals": {"day": (d0 + dt.timedelta(days=j)).isoformat()}, "chart": steady + late + [song("edge", 20), song("lose", 2)],
                "artists": [dict(id="up", listeners=4), dict(id="flat", listeners=2)]}
    days = [saved(j) for j in range(-10, 30)]
    pick = lambda c, **k: {"code": c, "rec": None, "artist_id": None, **k}
    locked = {"date": d0.isoformat(), "hits": [pick("A1", rec="win"), pick("A2", rec="lose")], "baseline": ["lose", "win"],
              "underground_id": [pick("B1", artist_id="up", base=2), pick("B2", artist_id="flat", base=2)],
              "underground_global": [pick("C1", artist_id="gone", base=0)]}
    early = outcomes.judge(locked, days[:15], d0 + dt.timedelta(days=5))
    assert {r["state"] for r in early["results"].values()} == {"open"} and outcomes.scoreboard([early])["closed_days"] == 0
    end = outcomes.judge(locked, days, d0 + dt.timedelta(days=29))
    assert {c: r["state"] for c, r in end["results"].items()} == {"A1": "right", "A2": "wrong", "B1": "right", "B2": "wrong", "C1": "unknown"}
    assert end["results"]["A1"]["on"] == "2027-01-25" and end["results"]["B1"]["times"] == 2.0
    s = outcomes.scoreboard([early, end])
    assert s["hits"] == {"right": 1, "of": 2} and s["underground_global"] == {"right": 0, "of": 0} and s["baseline"] == {"right": 1, "of": 2}

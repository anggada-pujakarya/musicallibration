"""Tidies the saved days before anything is ranked: one song is one row, Christmas is not a trend, and Indonesian artists that
MusicBrainz has no country for are found by who listens to them."""
import re
import unicodedata

EXTRA = r"(?:feat|ft|featuring|with|prod|from|original soundtrack|ost|\d{4} remaster|remaster|remastered|explicit|official|single version|album version)\b"
IN_BRACKETS = re.compile(rf"[\(\[]\s*{EXTRA}[^\)\]]*[\)\]]")
AFTER_DASH = re.compile(rf"\s[-‐–—]\s*{EXTRA}.*$")
BARE_FEAT = re.compile(r"\s(?:feat|ft|featuring)\.? .*$")
FESTIVE = re.compile(r"christmas|xmas|x-mas|santa|\bno[eë]l\b|navidad|\bnatale?\b|weihnacht|jingle|sleigh|snowman|reindeer|rudolph|mistletoe|"
                     r"silent night|holy night|malam kudus|winter wonderland|let it snow|frosty|feliz|deck the hall|holiday|ein ros|bethlehem|merry")
FAN_SHARE, FAN_DAYS = 0.3, 8
KNOWN = {"doel sumbang", "ifan seventeen", "rio febrian"}      # household names that only look small on ListenBrainz: never "underground"
# Foreign acts with mostly Indonesian fans and no country on MusicBrainz. The report names every artist added by listeners, so check it.
NOT_INDONESIAN = {"81aaa45a-6a1d-4056-86a7-bd10e907015f"}      # FUR, from Brighton


def title_key(title):
    """The bare title. Guests, remasters and spelling marks go; "live", "acoustic" and "remix" stay, because those are other recordings."""
    t = f" {title.lower()} "
    t = BARE_FEAT.sub(" ", AFTER_DASH.sub(" ", IN_BRACKETS.sub(" ", t)))
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", t).strip() or title.strip().lower()


def song_key(x):
    ids = x.get("artist_ids") or []
    return (ids[0] if ids else title_key(x["artist"])) + "|" + title_key(x["title"])


def text_key(x):
    return title_key(x["artist"]) + "|" + title_key(x["title"])


def one_row_per_song(days, known):
    """Joins the versions of a song, in place. `known` is {song key: recording id}: the first id we used stays for good, so a locked
    pick can still be recognised weeks later. Someone who played two versions on one day counts twice, which is rare."""
    # A listen that ListenBrainz could not match joins the matched song when artist and title are both the same.
    linked = {text_key(x): song_key(x) for d in days for part in ("songs", "chart") for x in d[part] if x.get("artist_ids")}
    song_key_of = lambda x: song_key(x) if x.get("artist_ids") else linked.get(text_key(x), song_key(x))
    total = {}
    for d in days:
        for part in ("chart", "songs"):
            for x in d[part]:
                by = total.setdefault(song_key_of(x), {})
                by[x["rec"]] = by.get(x["rec"], 0) + x["listeners"]
    for k, by in total.items():
        # A real MusicBrainz id is better than one we made up from the name, because it has links and a cover.
        known.setdefault(k, max(by, key=lambda r: (not r.startswith("name:"), by[r], r)))
    for d in days:
        for part in ("chart", "songs"):
            rows = {}
            for x in d[part]:
                rec = known[song_key_of(x)]
                y = rows.get(rec)
                if y is None:
                    rows[rec] = {**x, "rec": rec}
                else:
                    y.update(listeners=y["listeners"] + x["listeners"], listens=y["listens"] + x["listens"], indo=y["indo"] or x["indo"],
                             artist_ids=y.get("artist_ids") or x.get("artist_ids"),
                             release=y.get("release") or x.get("release"))
            d[part] = sorted(rows.values(), key=lambda x: (-x["listeners"], -x["listens"], x["rec"]))
    return known


def festive(title):
    return bool(title and FESTIVE.search(title.lower()))


def festive_songs(rows):
    """Text keys of songs that also exist with a Christmas title, such as "What If I Call (Merry Christmas, i miss you)"."""
    return {title_key(x["artist"]) + "|" + title_key(re.split(r"[\(\[]", x["title"])[0]) for x in rows if festive(x["title"])}


def festive_artists(days):
    """Artists whose recent listening is mostly Christmas songs, or who jump on 24 and 25 December and are quiet around it."""
    out, part, whole, eve, rest = set(), {}, {}, {}, {}
    if not any(d["totals"]["day"][5:] in ("12-24", "12-25") for d in days):
        return out
    for d in days:
        for x in d["songs"]:
            for a in (x.get("artist_ids") or [])[:1]:
                whole[a] = whole.get(a, 0) + x["listeners"]
                part[a] = part.get(a, 0) + x["listeners"] * festive(x["title"])
        for a in d["artists"]:
            (eve if d["totals"]["day"][5:] in ("12-24", "12-25") else rest).setdefault(a["id"], []).append(a["listeners"])
    out |= {a for a, n in whole.items() if part[a] >= 0.5 * n}
    out |= {a for a, v in eve.items() if sum(v) / len(v) >= 6 and sum(v) / len(v) >= 2.5 * (sum(rest.get(a, [0])) / max(len(rest.get(a, [])), 1))}
    return out


def maybe_indonesian(days, listed):
    """{artist id: (name, a recording)} for artists not on the list whose songs are played mostly by listeners of Indonesian music.

    That group is about 0.3% of everyone, so a share of 30% does not happen by accident."""
    seen = {}
    for d in days:
        everyone = {x["rec"]: x["listeners"] for x in d["songs"]}
        for x in d["chart"]:
            ids = x.get("artist_ids") or []
            if len(ids) == 1 and ids[0] not in listed and ids[0] not in NOT_INDONESIAN:
                y = seen.setdefault(ids[0], [0, 0, x["artist"], x["rec"]])
                y[0] += x["listeners"]
                y[1] += max(everyone.get(x["rec"], 4), x["listeners"])      # songs under 5 listeners are not saved
    return {a: (n, rec) for a, (fans, everyone, n, rec) in seen.items() if fans >= FAN_DAYS and fans >= FAN_SHARE * everyone}


def mark_indonesian(days, ids):
    for d in days:
        for a in d["artists"]:
            a["indo"] = a["indo"] or a["id"] in ids
        for part in ("chart", "songs"):
            for x in d[part]:
                x["indo"] = x["indo"] or any(a in ids for a in x.get("artist_ids") or [])

"""A few broad genre families for the app's filter, from the genres people voted for on MusicBrainz (CC BY-NC-SA, credited).

No genre on file means no genre: the app shows it as "no genre yet" and never guesses."""
import time

from . import net

# Order matters: the first family that matches wins, so "dangdut koplo" is dangdut and "pop punk" is punk.
FAMILIES = [
    ("dangdut", ("dangdut", "koplo", "hipdut", "campursari", "funkot")),
    ("metal", ("metal", "grindcore", "deathcore")),
    ("punk", ("punk", "hardcore", "emo", "screamo", "oi")),
    ("hiphop", ("hip hop", "hip-hop", "rap", "trap", "drill")),
    ("electronic", ("electronic", "house", "techno", "edm", "ambient", "drum and bass", "dubstep", "trance", "synthwave")),
    ("jazzsoul", ("jazz", "soul", "r&b", "funk", "blues", "city pop", "reggae", "ska")),
    ("folk", ("folk", "keroncong", "gamelan", "country", "acoustic", "singer-songwriter", "traditional")),
    ("indie", ("indie", "shoegaze", "dream pop", "math rock", "post-rock", "alternative", "noise", "psychedelic", "experimental")),
    ("rock", ("rock", "grunge")),
    ("pop", ("pop", "ballad", "idol")),
]
REFRESH_DAYS = 45


def family(names):
    """`names` are genre names, strongest first."""
    for n in names:
        words = f" {n.lower()} "
        for key, hints in FAMILIES:
            if any(f" {h} " in words or words.strip().endswith(h) and len(h) > 2 for h in hints):
                return key
    return None


def lookup(artist_id):
    b = net.get(f"https://musicbrainz.org/ws/2/artist/{artist_id}", tries=4, wait=2, params={"inc": "genres", "fmt": "json"}).json()
    return family([g["name"] for g in sorted(b.get("genres") or [], key=lambda g: -g.get("count", 0))])


def fill(cache, artist_ids, today, ask=lookup, minutes=2, clock=time.monotonic):
    """Looks up artists we do not know yet, or not lately. `cache` is {id: [family or None, 'YYYY-MM-DD']} and is changed in place.

    These are extras: a busy MusicBrainz must not hold up the list, so what is missing is asked again on the next run."""
    end, misses = clock() + minutes * 60, 0
    for a in dict.fromkeys(artist_ids):
        old = cache.get(a)
        if old and (today - type(today).fromisoformat(old[1])).days < REFRESH_DAYS:
            continue
        if clock() > end or misses >= 2:
            break
        try:
            cache[a] = [ask(a), today.isoformat()]
            misses = 0
        except RuntimeError as e:
            misses += 1
            print("Genre:", e)
        time.sleep(1.2)
    return cache

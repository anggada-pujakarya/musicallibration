"""Was a locked day right? Read-only on the picks themselves: results live in their own file, so a pick can never be edited.

A hit pick is right when the song enters our Indonesia top 50 within 28 days. An underground pick is right when the artist
averages at least 1.5 times the listeners over the next 28 days. Until the 28 days are over, anything not yet right is "open"."""
import datetime as dt

from . import run

WINDOW, GROWTH, MIN_SEEN = 28, 1.5, 21


def judge(locked, days, today):
    """`days` are saved days, oldest first. Returns {'date', 'closed', 'results': {code: {...}}, 'baseline_right'}."""
    start = dt.date.fromisoformat(locked["date"])
    after = [d for d in days if start <= dt.date.fromisoformat(d["totals"]["day"]) < start + dt.timedelta(days=WINDOW)]
    closed = today > start + dt.timedelta(days=WINDOW)
    entered = {}
    for i, d in enumerate(days):
        if d in after:
            for x in run.indonesia_chart(days[max(0, i - 6):i + 1], 50):
                entered.setdefault(x["rec"], d["totals"]["day"])
    results = {}
    for p in locked["hits"]:
        on = entered.get(p["rec"])
        results[p["code"]] = {"state": "right" if on else "wrong" if closed else "open", "on": on}
    for key in ("underground_id", "underground_global"):
        for p in locked[key]:
            seen = [next((a["listeners"] for a in d["artists"] if a["id"] == p["artist_id"]), 0) for d in after]
            now = sum(seen) / len(seen) if seen else None
            base = p.get("base") or 0
            state = "open"
            if closed:      # too many missing days means nobody can say, so it is not counted either way
                state = "unknown" if len(seen) < MIN_SEEN or not base else "right" if now >= GROWTH * base else "wrong"
            results[p["code"]] = {"state": state, "times": round(now / base, 2) if now is not None and base else None}
    return {"date": locked["date"], "closed": closed, "results": results,
            "baseline_right": sum(r in entered for r in locked.get("baseline", [])), "baseline_of": len(locked.get("baseline", []))}


def scoreboard(judged):
    """Totals over closed days only, per list, next to the simple rule the engine has to beat."""
    done = [j for j in judged if j["closed"]]
    out = {"closed_days": len(done)}
    for letter, key in (("A", "hits"), ("B", "underground_id"), ("C", "underground_global")):
        s = [r["state"] for j in done for c, r in j["results"].items() if c[0] == letter]
        out[key] = {"right": s.count("right"), "of": s.count("right") + s.count("wrong")}
    out["baseline"] = {"right": sum(j["baseline_right"] for j in done), "of": sum(j["baseline_of"] for j in done)}
    return out

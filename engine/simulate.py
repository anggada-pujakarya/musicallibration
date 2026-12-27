"""Does the maths beat simple rankings? A made-up world where the right answer is known. NOT real-life accuracy.

3,000 small artists. 3% truly climb, 5% get one good week that fades, 5% have a superfan playing all day, the rest just drift.
After 14 or 28 days we pick 10, then check who really averages at least 1.5x the listeners over the next 28 days.
"""
import numpy as np

from . import score


def world(rng, level, seen, n=3000):
    day = np.arange(seen + 28)
    base = rng.gamma(0.6, level / 0.6, n) + 0.05
    kind = rng.choice(4, n, p=[.87, .03, .05, .05])              # steady, climbing, one good week, superfan
    lam = base[:, None] * np.exp(rng.normal(0, .004, n)[:, None] * day)
    lam[kind == 1] *= np.exp(rng.uniform(.025, .06, (kind == 1).sum())[:, None] * np.minimum(day, seen + 14))
    start = rng.integers(max(seen - 10, 0), seen - 3, n)[:, None]
    week = (kind == 2)[:, None] & (day >= start) & (day < start + 7)
    lam = np.where(week, lam * rng.uniform(1.5, 3, n)[:, None], lam)
    people = rng.poisson(lam * rng.gamma(8, 1 / 8, lam.shape))   # jumpier than pure chance
    plays = rng.poisson(people * 3.0)
    fan = kind == 3
    plays[fan, seen // 2:seen] += rng.poisson(40, (fan.sum(), seen - seen // 2))
    top = np.where(fan, .8, rng.uniform(.05, .35, n))
    return people[:, :seen], plays[:, :seen], top, lam[:, seen:].mean(1) >= 1.5 * lam[:, :seen].mean(1)


def trial(rng, level, seen):
    people, plays, top, truth = world(rng, level, seen)
    h = seen // 2
    a, b = people[:, h:].sum(1), people[:, :h].sum(1)
    ok = np.flatnonzero(a >= 3)
    slope, sd, spike = score.trend(people[ok], people.sum(0))
    mine = score.underground_score(score.forecast(slope, sd, seen)[1], spike, 0, None, top[ok])
    more_plays = (plays[:, h:].sum(1) - plays[:, :h].sum(1))[ok]
    return [truth[ok].mean()] + [score.precision_at(10, ok[np.argsort(-v, kind="stable")], truth)
                                 for v in (a[ok] / np.maximum(b[ok], .5), more_plays, (a - b)[ok], mine)]


if __name__ == "__main__":
    names = ["random", "biggest % jump", "most extra plays", "most extra listeners", "this engine"]
    for label, level in (("Global-sized, 8 listeners a day", 8), ("Indonesia-sized, 0.7 a day", .7)):
        for seen in (14, 28):
            rng = np.random.default_rng(2026)
            r = np.mean([trial(rng, level, seen) for _ in range(150)], axis=0)
            print(f"{label}, {seen} days:", {n: f"{x:.0%}" for n, x in zip(names, r)})

"""The underground maths. Pure functions, no network and no AI.

Question: which small artists are really gaining listeners, rather than having a lucky or noisy week?

1. Growth is measured in DIFFERENT PEOPLE per day, not plays, so one superfan cannot fake it.
2. It is corrected for the whole site growing or shrinking.
3. A trend line is fitted through every day at once, so a steady climb counts for more than one good week.
4. Small numbers get pulled toward "no change" in proportion to how noisy they are (empirical Bayes).
5. If "flat, then one sudden jump" fits better than a climb, the artist loses points. That is usually a playlist add or a meme.
"""
import math

import numpy as np

# Starting weights. They are guesses until 28 days of locked picks exist, then they get re-fitted on real outcomes.
W = {"spike": 1.0, "curators": 0.25, "fresh": 0.15, "one_fan": 1.5}
MIN_DAYS = 10    # below this there is no ranking at all
GOOD_DAYS = 28   # below this the app says "collecting data"


def spread_shape(daily, share):
    """How jumpy daily counts are beyond pure chance, as the r in variance = mean + mean^2 / r. Bigger = calmer."""
    y = np.asarray(daily, float)
    mu = y.mean(1, keepdims=True) * share
    ok = mu.mean(1) >= 2
    if ok.sum() < 20:
        return 8.0
    extra = ((y[ok] - mu[ok]) ** 2 - mu[ok]).sum() * y.shape[1] / (y.shape[1] - 1)
    return float(np.clip((mu[ok] ** 2).sum() / max(extra, 1e-9), 1.0, 200.0))


def trend(daily, site_total):
    """Steady daily growth per artist, fitted over every day at once.

    Returns (slope, spread, spike). `slope` is log growth per day after the site's own growth is removed and after noisy
    artists are pulled toward 0. `spike` is above 0 when "flat, then one sudden jump" explains the days better than
    "climbing steadily": that is what a playlist add, a meme or a release-week rush looks like.
    """
    y = np.asarray(daily, float)
    n, days = y.shape
    share = np.asarray(site_total, float) / np.mean(site_total)
    r = spread_shape(y, share)
    t = np.arange(days) - (days - 1) / 2
    # A half listener of "flat" evidence, spread over the days, keeps artists with almost no data finite.
    y0 = y + 0.5 / days * share
    a, b = np.log(y0.sum(1) / share.sum()), np.zeros(n)
    for _ in range(12):
        lam = share * np.exp(np.clip(a[:, None] + b[:, None] * t, -20, 20))
        w = lam / (1 + lam / r)
        e = (y0 - lam) / (1 + lam / r)
        s0, s1, s2 = w.sum(1), (w * t).sum(1), (w * t * t).sum(1) + 1e-9
        d = np.maximum(s0 * s2 - s1 ** 2, 1e-12)
        g0, g1 = e.sum(1), (e * t).sum(1)
        a = a + np.clip((s2 * g0 - s1 * g1) / d, -1, 1)
        b = b + np.clip((s0 * g1 - s1 * g0) / d, -.2, .2)
    var = s0 / d
    fit = lambda m: (y0 * np.log(m / (m + r)) - r * np.log(m + r)).sum(1)
    lam = share * np.exp(np.clip(a[:, None] + b[:, None] * t, -20, 20))
    steady, jump = fit(np.maximum(lam, 1e-9)), np.full(n, -np.inf)
    for c in range(3, days - 2):
        lo = y0[:, :c].sum(1) / share[:c].sum()
        hi = y0[:, c:].sum(1) / share[c:].sum()
        m = np.where(np.arange(days) < c, lo[:, None], hi[:, None]) * share
        jump = np.maximum(jump, np.where(hi > lo, fit(np.maximum(m, 1e-9)), -np.inf))
    spike = np.where(np.isfinite(jump), np.maximum(jump - steady, 0), 0)
    solid = var <= np.percentile(var, 40)
    q = np.percentile(b[solid], [16, 84])
    tau2 = max(((q[1] - q[0]) / 2) ** 2 - float(np.median(var[solid])), 0.012 ** 2)
    k = tau2 / (tau2 + var)
    return k * b, np.sqrt(k * var), spike


# Growth does not go on forever, so the 28-day forecast lets it fade: half of its force is gone after three weeks.
def horizon(days_seen, ahead=28, half_life=21.0):
    k = math.log(2) / half_life
    f = np.arange(1, ahead + 1)
    return (days_seen - 1) / 2 + float(np.mean((1 - np.exp(-k * f)) / k))


def forecast(slope, spread, days_seen, target=1.5):
    """(expected size of the next 28 days against the days seen, chance that it reaches `target` times)."""
    h = horizon(days_seen)
    return np.exp(np.asarray(slope) * h), chance_growing(np.asarray(slope) * h, np.asarray(spread) * h, target)


def enter_chance(slope, spread, daily, group, bar):
    """Chance that a song's coming listeners a day are above `bar`, the level of the last song in the top 50.

    Its own level counts most and its trend moves it, which is what real days showed to work. Few listeners means an uncertain level."""
    share = np.asarray(group, float) / np.mean(group)
    y, days = np.asarray(daily, float).sum(1), len(share)
    per_day = y / share.sum()
    mu, var = per_day.mean(), max(float(per_day.var() - per_day.mean() / days), 1e-6)
    a, b = y + mu * mu / var, share.sum() + mu / var        # pulled toward the usual level, the more so with less data
    h = horizon(days)
    est, sd = np.log(a / b) + np.asarray(slope) * h, np.sqrt(1 / a + (np.asarray(spread) * h) ** 2)
    return chance_growing(est, sd, bar)


def chance_growing(est, sd, times=1.0):
    """Chance that growth (in log terms, with this spread) is above `times`. A model's opinion until real outcomes confirm it."""
    return 0.5 * (1 + np.vectorize(math.erf)((np.asarray(est) - math.log(times)) / (np.asarray(sd) * math.sqrt(2))))


def underground_score(chance, spike=0.0, curators=0, days_since_release=None, top_share=0.0):
    """One ranking number. Curators = how many separate sources picked the artist in the last 30 days."""
    s = np.log(np.maximum(np.asarray(chance, float), 1e-9)) - W["spike"] * np.asarray(spike, float)
    s = s + W["curators"] * np.log1p(np.asarray(curators, float))
    if days_since_release is not None:
        s = s + W["fresh"] * np.exp(-np.asarray(days_since_release, float) / 45)
    return s - W["one_fan"] * np.clip(np.asarray(top_share, float) - 0.35, 0, None)


def precision_at(k, order, truth):
    return float(np.mean([bool(truth[i]) for i in list(order)[:k]]))

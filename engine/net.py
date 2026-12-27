"""Polite HTTP: one User-Agent that names the project, retries with growing waits."""
import time
import requests

UA = "MusicPredictioner/0.1 (+https://github.com/anggada-pujakarya/musicallibration)"
S = requests.Session()
S.headers["User-Agent"] = UA


def get(url, tries=6, wait=5, **kw):
    kw.setdefault("timeout", 60)
    last = None
    for i in range(tries):
        try:
            r = S.get(url, **kw)
            if r.status_code < 400:
                return r
            last = f"HTTP {r.status_code}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            last = type(e).__name__
        time.sleep(wait * (i + 1))
    raise RuntimeError(f"{url} failed: {last}")

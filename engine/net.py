"""Polite HTTP: one User-Agent that names the project, retries with growing waits."""
import hashlib
import os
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


def fetch(url, path, tries=8, wait=15):
    """Downloads a big file over one connection. If the line drops, it carries on from where it stopped. Returns the SHA-256."""
    last = None
    for i in range(tries):
        have = os.path.getsize(path) if os.path.exists(path) else 0
        try:
            with S.get(url, stream=True, timeout=(60, 120), headers={"Range": f"bytes={have}-"} if have else {}) as r:
                if r.status_code == 416:        # nothing left to send
                    break
                if r.status_code >= 400:
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                more = r.status_code == 206     # 200 means the server starts again from the beginning
                want = int(r.headers.get("content-length") or 0) + (have if more else 0)
                with open(path, "ab" if more else "wb") as f:
                    for b in r.iter_content(1 << 20):
                        f.write(b)
            if want and os.path.getsize(path) < want:
                raise requests.ConnectionError("cut short")
            break
        except requests.RequestException as e:
            last = f"{type(e).__name__} {e}"
            print(f"Download paused at {os.path.getsize(path) / 1e6 if os.path.exists(path) else 0:.0f} MB: {last}")
            time.sleep(wait * (i + 1))
    else:
        raise RuntimeError(f"{url} failed: {last}")
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()

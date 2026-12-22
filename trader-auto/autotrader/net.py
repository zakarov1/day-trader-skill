"""HTTP and on-disk cache. Standard library only.

Every fetch goes through `get()`: one retry on 429/5xx with backoff, a polite
per-host rate limit (SEC asks for at most 10 requests a second), and an
optional cache file that makes reruns and backtests offline-repeatable.
"""

import gzip
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

UA_DEFAULT = "trader-auto/1.0 (+https://github.com/Jakeschincariol/day-trader-skill)"
_last_hit = {}
MIN_GAP = {"www.sec.gov": 0.13, "data.sec.gov": 0.13, "efdsearch.senate.gov": 0.5}


class NetError(Exception):
    pass


def sec_user_agent():
    """SEC requires a contact in the User-Agent. Set SEC_USER_AGENT="Name email"."""
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    return ua or "trader-auto research admin@trader-auto.org"


def _throttle(host):
    gap = MIN_GAP.get(host, 0.0)
    if gap:
        wait = _last_hit.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
    _last_hit[host] = time.time()


def get(url, headers=None, data=None, timeout=45, retries=3, opener=None, method=None):
    host = urllib.parse.urlparse(url).netloc
    h = {"User-Agent": UA_DEFAULT, "Accept-Encoding": "gzip"}
    if host.endswith("sec.gov"):
        h["User-Agent"] = sec_user_agent()
    h.update(headers or {})
    body = data
    if isinstance(data, dict):
        body = urllib.parse.urlencode(data, doseq=True).encode()
    last = None
    for attempt in range(retries):
        _throttle(host)
        req = urllib.request.Request(url, data=body, headers=h, method=method)
        try:
            with (opener.open(req, timeout=timeout) if opener else
                  urllib.request.urlopen(req, timeout=timeout)) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return raw
        except urllib.error.HTTPError as exc:
            last = "HTTP %s for %s" % (exc.code, url)
            if exc.code == 403 and host.endswith("sec.gov") and attempt == 0:
                # SEC rejects some User-Agent forms; try the "Company admin@domain" form once
                h["User-Agent"] = "TraderAuto admin@trader-auto.org"
                h.pop("Accept-Encoding", None)
                time.sleep(1)
                continue
            if exc.code in (429, 500, 502, 503, 504):
                time.sleep(2 * (attempt + 1))
                continue
            raise NetError(last)
        except (urllib.error.URLError, OSError) as exc:
            last = "could not reach %s: %s" % (url, getattr(exc, "reason", exc))
            time.sleep(1 + attempt)
    raise NetError(last)


def get_json(url, **kw):
    return json.loads(get(url, **kw).decode("utf-8", "replace"))


class Cache:
    """Files under a root folder. `max_age` in seconds; None = keep forever
    (for immutable things like a filed SEC document)."""

    def __init__(self, root, offline=False):
        self.root = root
        self.offline = offline

    def path(self, *parts):
        p = os.path.join(self.root, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def read(self, rel, max_age=None):
        p = os.path.join(self.root, rel)
        if not os.path.isfile(p):
            return None
        if max_age is not None and time.time() - os.path.getmtime(p) > max_age:
            return None
        with open(p, "rb") as fh:
            return fh.read()

    def write(self, rel, data):
        p = self.path(rel)
        tmp = p + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, p)

    def fetch(self, rel, url, max_age=None, offline=False, **kw):
        offline = offline or self.offline
        hit = self.read(rel, None if offline else max_age)
        if hit is not None:
            return hit
        if offline:
            stale = self.read(rel)
            if stale is not None:
                return stale
            raise NetError("offline and not cached: %s" % rel)
        data = get(url, **kw)
        self.write(rel, data)
        return data

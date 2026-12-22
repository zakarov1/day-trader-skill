"""Daily price bars and the aligned price panel.

Sources, in order: Yahoo Finance's chart endpoint (no key), then Alpaca's
market-data API when ALPACA_API_KEY / ALPACA_SECRET_KEY are set. Bars are
split- and dividend-adjusted. Symbols are Yahoo-style here (BRK-B, BTC-USD);
the broker layer maps them to Alpaca's (BRK.B, BTC/USD).
"""

import datetime as dt
import json
import math
import os
import urllib.parse

from . import net

# ---------------------------------------------------------------- the universe

ETFS = ["SPY", "QQQ", "IWM", "DIA", "EFA", "EEM", "VGK", "EWJ", "TLT", "IEF", "SHY", "LQD",
        "HYG", "TIP", "GLD", "SLV", "DBC", "USO", "VNQ", "XLK", "XLF", "XLE", "XLV", "XLI",
        "XLY", "XLP", "XLU", "XLB", "XLC", "SMH", "BIL"]
STOCKS = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "BRK-B", "JPM",
          "V", "UNH", "XOM", "LLY", "MA", "HD", "PG", "COST", "JNJ", "ABBV", "MRK", "PEP",
          "KO", "WMT", "BAC", "NFLX", "AMD", "CRM", "ORCL", "ADBE", "CSCO", "INTC", "QCOM",
          "TXN", "CAT", "GE", "IBM", "GS", "MS", "DIS", "NKE", "MCD", "UBER", "MU", "CVX",
          "AMAT", "LRCX", "NOW", "INTU", "ISRG"]
CRYPTO = ["BTC-USD", "ETH-USD", "SOL-USD", "LTC-USD", "DOGE-USD", "AVAX-USD", "LINK-USD"]
FX_EURUSD = "EURUSD=X"
CASH_PROXY = "BIL"


def is_crypto(sym):
    return sym.endswith("-USD")


# ---------------------------------------------------------------- fetching

YAHOO = ("https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d"
         "&interval=1d&events=div%%2Csplit&includeAdjustedClose=true")


def _epoch(d):
    return int((dt.datetime.combine(d, dt.time()) - dt.datetime(1970, 1, 1)).total_seconds())


def parse_yahoo(raw):
    """Yahoo chart JSON -> list of bar dicts (adjusted), oldest first, and the meta."""
    doc = json.loads(raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw)
    res = (doc.get("chart") or {}).get("result") or []
    if not res:
        err = (doc.get("chart") or {}).get("error")
        raise net.NetError("yahoo: %s" % (err or "no result"))
    r = res[0]
    ts = r.get("timestamp") or []
    q = (r.get("indicators", {}).get("quote") or [{}])[0]
    adj = ((r.get("indicators", {}).get("adjclose") or [{}])[0]).get("adjclose") or q.get("close")
    gmt = (r.get("meta") or {}).get("gmtoffset", 0) or 0
    bars = []
    for i, t in enumerate(ts):
        c, a = q["close"][i], adj[i] if adj else None
        o, h, l = q["open"][i], q["high"][i], q["low"][i]
        if c is None or a is None or o is None or c <= 0:
            continue
        k = a / c
        day = (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t + gmt)).date().isoformat()
        bar = {"d": day, "o": o * k, "h": (h or c) * k, "l": (l or c) * k, "c": a,
               "v": q.get("volume", [0] * len(ts))[i] or 0}
        if bars and bars[-1]["d"] == day:
            bars[-1] = bar
        else:
            bars.append(bar)
    return bars, r.get("meta") or {}


def alpaca_keys():
    k, s = os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_SECRET_KEY")
    return (k, s) if k and s else None


def fetch_alpaca(sym, start, end):
    """Adjusted daily bars from Alpaca market data (IEX feed on free plans)."""
    keys = alpaca_keys()
    if is_crypto(sym):
        base = "https://data.alpaca.markets/v1beta3/crypto/us/bars"
        params = {"symbols": sym.replace("-", "/"), "timeframe": "1Day",
                  "start": start.isoformat(), "end": end.isoformat(), "limit": 10000}
        headers = {}
    else:
        if not keys:
            raise net.NetError("alpaca stock bars need ALPACA_API_KEY/ALPACA_SECRET_KEY")
        base = "https://data.alpaca.markets/v2/stocks/bars"
        params = {"symbols": sym.replace("-", "."), "timeframe": "1Day", "adjustment": "all",
                  "start": start.isoformat(), "end": end.isoformat(), "limit": 10000,
                  "feed": os.environ.get("ALPACA_DATA_FEED", "iex")}
        headers = {}
    if keys:
        headers = {"APCA-API-KEY-ID": keys[0], "APCA-API-SECRET-KEY": keys[1]}
    out, token = [], None
    while True:
        p = dict(params)
        if token:
            p["page_token"] = token
        doc = net.get_json(base + "?" + urllib.parse.urlencode(p), headers=headers)
        rows = list((doc.get("bars") or {}).values())
        for b in (rows[0] if rows else []):
            out.append({"d": b["t"][:10], "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"],
                        "v": b.get("v", 0)})
        token = doc.get("next_page_token")
        if not token:
            break
    return out


class Bars:
    """Bar store with an on-disk cache under <root>/bars/<SYM>.json."""

    def __init__(self, cache_root, offline=False, max_age=6 * 3600, log=None):
        self.cache = net.Cache(cache_root)
        self.offline = offline
        self.max_age = max_age
        self.log = log or (lambda *_: None)
        self.meta = {}

    def get(self, sym, start=dt.date(2017, 1, 1), end=None):
        rel = os.path.join("bars", sym.replace("/", "_").replace("=", "_") + ".json")
        hit = self.cache.read(rel, None if self.offline else self.max_age)
        if hit is not None:
            doc = json.loads(hit.decode())
            self.meta[sym] = doc.get("meta", {})
            return doc["bars"]
        if self.offline:
            raise net.NetError("offline and no cached bars for %s" % sym)
        end = end or (dt.date.today() + dt.timedelta(days=1))
        bars, meta, errs = None, {}, []
        try:
            bars, meta = parse_yahoo(net.get(YAHOO % (urllib.parse.quote(sym), _epoch(start),
                                                      _epoch(end))))
        except (net.NetError, ValueError, KeyError) as exc:
            errs.append(str(exc))
        if not bars and sym != FX_EURUSD:
            try:
                bars = fetch_alpaca(sym, start, end)
            except (net.NetError, ValueError, KeyError) as exc:
                errs.append(str(exc))
        if not bars:
            stale = self.cache.read(rel)
            if stale is not None:
                self.log("bars %s: using stale cache (%s)" % (sym, "; ".join(errs)))
                return json.loads(stale.decode())["bars"]
            raise net.NetError("no bars for %s: %s" % (sym, "; ".join(errs)))
        self.meta[sym] = {k: meta.get(k) for k in ("regularMarketPrice", "currency",
                                                   "regularMarketTime") if k in meta}
        self.cache.write(rel, json.dumps({"meta": self.meta[sym], "bars": bars}).encode())
        return bars

    def many(self, syms, **kw):
        out, missing = {}, []
        for s in syms:
            try:
                out[s] = self.get(s, **kw)
            except net.NetError as exc:
                missing.append(s)
                self.log("skip %s: %s" % (s, exc))
        return out, missing


# ---------------------------------------------------------------- the panel

class Panel:
    """Prices aligned on one calendar: every weekday on which SPY (or the
    first non-crypto symbol) traded. Crypto is sampled on those days.
    Missing values are None. Indicators are memoized arrays."""

    def __init__(self, bars_by_sym, calendar_sym="SPY", start=None):
        cal_src = bars_by_sym.get(calendar_sym) or next(
            (b for s, b in bars_by_sym.items() if not is_crypto(s)), None) or next(
            iter(bars_by_sym.values()))
        dates = [b["d"] for b in cal_src if not start or b["d"] >= start]
        self.dates = dates
        self.index = {d: i for i, d in enumerate(dates)}
        self.symbols = sorted(bars_by_sym)
        self.close, self.open, self.high, self.low = {}, {}, {}, {}
        for s, bars in bars_by_sym.items():
            by = {b["d"]: b for b in bars}
            c, o, h, l = [], [], [], []
            last = None
            for d in dates:
                b = by.get(d)
                if b is None and is_crypto(s) and last is not None:
                    b = last  # crypto quote missing on this day: carry
                if b is None:
                    c.append(None); o.append(None); h.append(None); l.append(None)
                else:
                    c.append(b["c"]); o.append(b["o"]); h.append(b["h"]); l.append(b["l"])
                    last = b
            self.close[s], self.open[s], self.high[s], self.low[s] = c, o, h, l
        self._memo = {}

    def __len__(self):
        return len(self.dates)

    def px(self, s, i):
        col = self.close.get(s)
        return col[i] if col and 0 <= i < len(col) else None

    def has(self, s, i, lookback=0):
        col = self.close.get(s)
        if not col or i - lookback < 0:
            return False
        return col[i - lookback] is not None and col[i] is not None

    # --- indicators (each returns a full-length list, None where undefined)

    def _m(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def sma(self, s, n, field="close"):
        def f():
            col = getattr(self, field)[s]
            out, run, cnt = [None] * len(col), 0.0, 0
            window = []
            for i, v in enumerate(col):
                window.append(v)
                if v is not None:
                    run += v; cnt += 1
                if len(window) > n:
                    old = window.pop(0)
                    if old is not None:
                        run -= old; cnt -= 1
                if len(window) == n and cnt == n:
                    out[i] = run / n
            return out
        return self._m(("sma", s, n, field), f)

    def ret(self, s, n):
        def f():
            col = self.close[s]
            return [None if i < n or col[i] is None or col[i - n] is None or col[i - n] <= 0
                    else col[i] / col[i - n] - 1 for i in range(len(col))]
        return self._m(("ret", s, n), f)

    def daily_ret(self, s):
        return self.ret(s, 1)

    def vol(self, s, n=63):
        """Annualized stdev of daily returns over n days."""
        def f():
            r = self.daily_ret(s)
            out = [None] * len(r)
            for i in range(n, len(r)):
                w = r[i - n + 1:i + 1]
                if any(x is None for x in w):
                    continue
                m = sum(w) / n
                var = sum((x - m) ** 2 for x in w) / (n - 1)
                out[i] = math.sqrt(var * 252)
            return out
        return self._m(("vol", s, n), f)

    def rsi(self, s, n=2):
        def f():
            col = self.close[s]
            out = [None] * len(col)
            up = dn = None
            for i in range(1, len(col)):
                if col[i] is None or col[i - 1] is None:
                    up = dn = None
                    continue
                ch = col[i] - col[i - 1]
                u, d = max(ch, 0.0), max(-ch, 0.0)
                if up is None:
                    up, dn = u, d
                else:
                    up = (up * (n - 1) + u) / n
                    dn = (dn * (n - 1) + d) / n
                out[i] = 100.0 if dn == 0 else 100 - 100 / (1 + up / dn)
            return out
        return self._m(("rsi", s, n), f)

    def highest(self, s, n, field="high"):
        def f():
            col = getattr(self, field)[s]
            out = [None] * len(col)
            for i in range(n - 1, len(col)):
                w = col[i - n + 1:i + 1]
                if all(x is not None for x in w):
                    out[i] = max(w)
            return out
        return self._m(("hi", s, n, field), f)

    def lowest(self, s, n, field="low"):
        def f():
            col = getattr(self, field)[s]
            out = [None] * len(col)
            for i in range(n - 1, len(col)):
                w = col[i - n + 1:i + 1]
                if all(x is not None for x in w):
                    out[i] = min(w)
            return out
        return self._m(("lo", s, n, field), f)

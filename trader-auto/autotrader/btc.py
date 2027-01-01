"""The bitcoin demo: a separate EUR paper account that trades only bitcoin, day and
night, weekends included. Paper money only; no borrowing (at most 100% in BTC).

Each round (every 30 minutes):
  1. Trend, from daily closes: BTC above its 50-day average with the 20-day above
     the 50-day -> 100% in BTC; above the 200-day only -> 50%; otherwise cash.
  2. News, from the last 12 hours of bitcoin headlines: a bad-news headline (hack,
     ban, lawsuit, exchange collapse...) halves the position; good news (ETF
     inflows, approval, record high...) adds 25 points, but only while the trend is
     already up. News never buys against the trend.
  3. Safety stop: 25% below the account's peak -> sell everything and wait in cash
     until the trend turns up again from below the 50-day average; the peak then
     resets. (The stop is a pause, not a permanent halt.)
  4. Trade only when the target differs from what is held by more than 10% of the
     account, to avoid paying fees on noise.

The trend and the stop are backtested on daily closes; the news rule is not
(there is no reliable archive of timestamped headlines), so its effect is only
seen live.
"""

import datetime as dt
import json
import math
import os
import re
import urllib.parse

from . import net
from .backtest import cost_of

SYM = "BTC-USD"
DAILY = "https://query1.finance.yahoo.com/v8/finance/chart/BTC-USD?range=%s&interval=1d"
SEARCH = "https://query1.finance.yahoo.com/v1/finance/search?q=%s&newsCount=12&quotesCount=0"
BAD = re.compile(r"\b(hack(ed|s)?|exploit|stolen|theft|ban(s|ned)?|crackdown|lawsuit|sues?|sued|"
                 r"charged|indict|fraud|collapse|bankrupt|insolven|halts? withdrawals|outage|"
                 r"liquidations?|plunge[sd]?|crash(es|ed)?|sell-?off|outflows?)\b", re.I)
GOOD = re.compile(r"\b(inflows?|approv(al|es|ed)|record high|all-time high|adopt(s|ed|ion)|"
                  r"reserve|rall(y|ies)|surge[sd]?|soar(s|ed)?|breaks? above)\b", re.I)
RULES = {"stop": 0.25, "band": 0.10, "news_hours": 12, "good_add": 0.25, "bad_mult": 0.5}


# ---------------------------------------------------------------- signals

def sma(xs, n, i):
    if i + 1 < n:
        return None
    return sum(xs[i + 1 - n:i + 1]) / n


def trend_target(closes, i, px=None):
    """0, 0.5 or 1.0 from daily closes up to day i (px: the live price, else close i)."""
    px = px if px is not None else closes[i]
    s20, s50, s200 = sma(closes, 20, i), sma(closes, 50, i), sma(closes, 200, i)
    if s50 and s20 and px > s50 and s20 > s50:
        return 1.0
    if s200 and px > s200:
        return 0.5
    return 0.0


def news_signal(items, rules=RULES):
    """-> ('bad'|'good'|'none', headline or None) from [{title, age_h, ...}]."""
    recent = [n for n in items if n.get("age_h", 99) <= rules["news_hours"]]
    for n in recent:
        if BAD.search(n["title"]):
            return "bad", n
    for n in recent:
        if GOOD.search(n["title"]):
            return "good", n
    return "none", None


def apply_news(target, signal, rules=RULES):
    if signal == "bad":
        return target * rules["bad_mult"]
    if signal == "good" and target > 0:
        return min(1.0, target + rules["good_add"])
    return target


# ---------------------------------------------------------------- backtest

def backtest(dates, closes, start="2019-01-01", rules=RULES):
    """Trend + stop on daily closes, decided at close i, held from close i to i+1,
    fees on every change. Returns {strategy: [returns], hold: [returns], dates}."""
    c = cost_of(SYM)
    i0 = next((i for i, d in enumerate(dates) if d >= start), 0)
    i0 = max(i0, 200)
    strat, hold, held = [], [], 0.0
    eq, peak, stopped, was_below = 1.0, 1.0, False, False
    for i in range(i0, len(closes) - 1):
        prev = eq
        target = trend_target(closes, i)
        if stopped:
            s50 = sma(closes, 50, i)
            was_below = was_below or (s50 is not None and closes[i] < s50)
            if was_below and target == 1.0:
                stopped, peak = False, eq
            else:
                target = 0.0
        if abs(target - held) > rules["band"] or (target == 0.0 and held > 0):
            eq *= 1 - abs(target - held) * c
            held = target
        r = closes[i + 1] / closes[i] - 1
        eq *= 1 + held * r
        peak = max(peak, eq)
        if not stopped and eq < peak * (1 - rules["stop"]):
            eq *= 1 - held * c
            held, stopped, was_below = 0.0, True, False
        strat.append(eq / prev - 1)
        hold.append(r)
    return {"strategy": strat, "hold": hold, "dates": dates[i0 + 1:]}


def strat_eq(rets):
    e = 1.0
    for r in rets:
        e *= 1 + r
    return e


def stats(rets, periods=365):
    if len(rets) < 2:
        return {"cagr": 0.0, "vol": 0.0, "max_dd": 0.0, "total": 0.0, "last_1y": 0.0}
    e, peak, mdd = 1.0, 1.0, 0.0
    for r in rets:
        e *= 1 + r
        peak = max(peak, e)
        mdd = min(mdd, e / peak - 1)
    m = sum(rets) / len(rets)
    sd = math.sqrt(sum((x - m) ** 2 for x in rets) / (len(rets) - 1))
    years = len(rets) / periods
    return {"cagr": e ** (1 / years) - 1, "vol": sd * math.sqrt(periods), "max_dd": mdd,
            "total": e - 1, "last_1y": strat_eq(rets[-periods:]) - 1}


# ---------------------------------------------------------------- data

def daily_closes(get=net.get_json, rng="max"):
    doc = get(DAILY % rng)
    r = (doc.get("chart", {}).get("result") or [{}])[0]
    ts = r.get("timestamp") or []
    cl = ((r.get("indicators", {}).get("quote") or [{}])[0]).get("close") or []
    dates, closes = [], []
    for t, c in zip(ts, cl):
        if c:
            d = dt.datetime.utcfromtimestamp(t).date().isoformat()
            if dates and dates[-1] == d:
                closes[-1] = c
            else:
                dates.append(d)
                closes.append(float(c))
    live = (r.get("meta") or {}).get("regularMarketPrice")
    return dates, closes, float(live) if live else (closes[-1] if closes else None)


def headlines(now_utc, get=net.get_json):
    seen, out = set(), []
    for q in ("bitcoin", SYM):
        try:
            doc = get(SEARCH % urllib.parse.quote(q))
        except (net.NetError, ValueError):
            continue
        now_s = (now_utc - dt.datetime(1970, 1, 1)).total_seconds()
        for n in doc.get("news") or []:
            title = n.get("title", "")
            if not title or title in seen:
                continue
            seen.add(title)
            t = n.get("providerPublishTime")
            out.append({"title": title, "publisher": n.get("publisher", ""),
                        "age_h": round((now_s - t) / 3600, 1) if t else 99,
                        "link": n.get("link", "")})
    return sorted(out, key=lambda n: n["age_h"])


# ---------------------------------------------------------------- the account

class BtcAccount:
    def __init__(self, path, start_amount=3000.0, currency="EUR"):
        self.path = path
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                self.s = json.load(fh)
        else:
            self.s = {"currency": currency, "start_amount": start_amount, "created": None,
                      "cash_usd": None, "btc": 0.0, "fx_at_start": None, "btc_at_start": None,
                      "peak": None, "stopped": False, "was_below": False, "trades": [],
                      "marks": [], "rounds": []}

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.s, fh, indent=1)
        os.replace(tmp, self.path)

    def rate(self, fx):
        return 1.0 if self.s["currency"] == "USD" else fx

    def equity(self, px, fx):
        """In the account currency."""
        return (self.s["cash_usd"] + self.s["btc"] * px) / self.rate(fx)


def run_round(acct, now_utc, get=net.get_json, news_items=None, fx=None, rules=RULES,
              manual_buy=0.0):
    """One round. Returns the round record (also stored in the account)."""
    dates, closes, px = daily_closes(get, "2y")
    fx = fx or (acct.s["rounds"][-1]["fx"] if acct.s["rounds"] else 1.08)
    when = now_utc.strftime("%Y-%m-%d %H:%M UTC")
    s = acct.s
    if s["cash_usd"] is None:
        s["cash_usd"] = s["start_amount"] * acct.rate(fx)
        s["created"], s["fx_at_start"], s["btc_at_start"] = when, fx, px
    # a one-off manual buy (the owner's choice): bought once at the live price with
    # fees, kept apart from the rule until the trend turns fully up or the stop hits
    note = ""
    if manual_buy and not s.get("manual_done"):
        usd = min(manual_buy * acct.rate(fx), s["cash_usd"])
        fee = usd * cost_of(SYM) / 2
        qty = (usd - fee) / px
        s["cash_usd"] -= usd
        s["btc"] += qty
        s["manual_btc"] = qty
        s["manual_done"] = True
        s["manual"] = {"at": when, "price": round(px, 2), "qty": round(qty, 8),
                       "paid": round(usd / acct.rate(fx), 2), "fee": round(fee / acct.rate(fx), 2)}
        s["trades"].append({"at": when, "side": "buy", "qty": round(qty, 8), "price": round(px, 2),
                            "value": round(usd / acct.rate(fx), 2), "target": None,
                            "why": "manual buy (owner's choice)"})
        note = "manual buy of %s%.0f done" % ("\u20ac" if s["currency"] == "EUR" else "$",
                                              manual_buy)
    man = s.get("manual_btc") or 0.0
    eq = acct.equity(px, fx)
    s["peak"] = max(s["peak"] or eq, eq)

    # closes up to yesterday decide; today's live price is the price
    i = len(closes) - 2 if dates and dates[-1] == now_utc.date().isoformat() else len(closes) - 1
    base = trend_target(closes, i, px)
    items = news_items if news_items is not None else headlines(now_utc, get)
    sig, head = news_signal(items, rules)
    target = apply_news(base, sig, rules)
    if man and base == 1.0:
        s["manual_btc"] = man = 0.0          # trend fully up: the rule takes it over
        note = (note + "; " if note else "") + "trend up: manual buy handed to the rule"
    if s["stopped"]:
        s50 = sma(closes, 50, i)
        s["was_below"] = s["was_below"] or (s50 is not None and px < s50)
        if s["was_below"] and base == 1.0:
            s["stopped"], s["peak"] = False, eq
            note = "trend back up: safety stop cleared"
        else:
            target, note = 0.0, "safety stop: waiting in cash for the trend to turn up"
    elif eq < s["peak"] * (1 - rules["stop"]):
        target, note = 0.0, "safety stop: 25% below the peak, sold everything"
        s["stopped"], s["was_below"] = True, False
        s["manual_btc"] = man = 0.0          # the stop sells the manual buy too

    # the rule runs on the account minus the manual buy
    rule_btc = s["btc"] - man
    tot_usd = s["cash_usd"] + rule_btc * px
    held = rule_btc * px / tot_usd if tot_usd > 0 else 0.0
    trade = None
    if abs(target - held) > rules["band"] or (target == 0.0 and held > 1e-6):
        want = target * tot_usd
        delta = want - rule_btc * px
        fee = abs(delta) * cost_of(SYM) / 2
        if delta > 0:
            qty = (delta - fee) / px
            s["cash_usd"] -= delta
            s["btc"] += qty
        else:
            qty = -delta / px
            s["btc"] -= qty
            s["cash_usd"] += -delta - fee
        trade = {"at": when, "side": "buy" if delta > 0 else "sell", "qty": round(qty, 8),
                 "price": round(px, 2), "value": round(abs(delta) / acct.rate(fx), 2),
                 "target": target}
        s["trades"].append(trade)
    eq = acct.equity(px, fx)
    rec = {"at": when, "price": round(px, 2), "fx": fx, "trend": base, "news": sig,
           "headline": head and {k: head[k] for k in ("title", "publisher", "age_h", "link")},
           "target": target, "held_after": round(s["btc"] * px / max(1e-9, s["cash_usd"]
                                                                    + s["btc"] * px), 3),
           "equity": round(eq, 2), "note": note, "traded": bool(trade)}
    s["rounds"] = (s["rounds"] + [rec])[-500:]
    s["marks"] = (s["marks"] + [[int((now_utc - dt.datetime(1970, 1, 1)).total_seconds()),
                                 round(eq, 2), round(px, 2)]])[-6000:]
    s["news_seen"] = items[:12]
    return rec


# ---------------------------------------------------------------- report

def hold_value(acct, px, fx):
    """What the start amount would be worth had it simply bought BTC at the start."""
    s = acct.s
    if not s.get("btc_at_start"):
        return None
    usd0 = s["start_amount"] * acct.rate(s["fx_at_start"])
    return usd0 / s["btc_at_start"] * px / acct.rate(fx)


def svg(marks, start, hold_start_px=None, w=820, h=300):
    """Dark chart: account value (green/red) and buy-and-hold BTC (gray dashed)."""
    if len(marks) < 1:
        return None
    vals = [m[1] for m in marks]
    holds = [start * m[2] / hold_start_px for m in marks] if hold_start_px else []
    lo, hi = min(vals + holds + [start]), max(vals + holds + [start])
    span = max(hi - lo, start * 0.004)
    lo, hi = lo - span * 0.1, hi + span * 0.1
    L, T, B = 70, 40, 40
    W, H = w - L - 20, h - T - B
    n = max(1, len(vals) - 1)
    xy = lambda i, v: (L + W * i / n, T + H * (hi - v) / (hi - lo))
    col = "#2ecc71" if vals[-1] >= start else "#ff5c5c"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
           'font-family="Helvetica,Arial,sans-serif" font-size="12">' % (w, h, w, h),
           '<rect width="100%" height="100%" fill="#000000"/>',
           '<text x="%d" y="24" font-size="16" font-weight="bold" fill="#ffffff">Bitcoin demo: '
           '\u20ac%s (%+.2f%%)</text>' % (L, "{:,.2f}".format(vals[-1]),
                                          100 * (vals[-1] / start - 1))]
    for k in range(5):
        v = hi - (hi - lo) * k / 4
        y = T + H * k / 4
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#222222"/>' % (L, w - 20, y, y))
        out.append('<text x="6" y="%.1f" fill="#aaaaaa">\u20ac%s</text>' % (y + 4, "{:,.0f}".format(v)))
    if holds:
        out.append('<polyline fill="none" stroke="#8a8a8a" stroke-dasharray="5 4" '
                   'stroke-width="1.5" points="%s"/>'
                   % " ".join("%.1f,%.1f" % xy(i, v) for i, v in enumerate(holds)))
        out.append('<text x="%d" y="%d" fill="#8a8a8a" text-anchor="end">dashed: just holding '
                   'bitcoin</text>' % (w - 20, 24))
    out.append('<polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>'
               % (col, " ".join("%.1f,%.1f" % xy(i, v) for i, v in enumerate(vals))))
    x, y = xy(len(vals) - 1, vals[-1])
    out.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (x, y, col))
    fmt = lambda t: dt.datetime.utcfromtimestamp(t).strftime("%d %b %H:%M UTC")
    out.append('<text x="%d" y="%d" fill="#888888">%s</text>' % (L, h - 14, fmt(marks[0][0])))
    out.append('<text x="%d" y="%d" fill="#888888" text-anchor="end">%s</text>'
               % (w - 20, h - 14, fmt(marks[-1][0])))
    out.append("</svg>")
    return "\n".join(out)


def write_report(out_dir, acct, bt=None):
    s = acct.s
    r = s["rounds"][-1] if s["rounds"] else None
    os.makedirs(out_dir, exist_ok=True)
    if not r:
        return
    px, fx = r["price"], r["fx"]
    eq = acct.equity(px, fx)
    start = s["start_amount"]
    hv = hold_value(acct, px, fx)
    chart = svg(s["marks"], start, s.get("btc_at_start"))
    if chart:
        with open(os.path.join(out_dir, "btc.svg"), "w", encoding="utf-8") as fh:
            fh.write(chart)
    e = lambda v: "\u20ac" + "{:,.2f}".format(v)
    L = ["# Bitcoin demo account", "",
         "Paper money, separate from the stock demo. Trades only bitcoin, every 30 minutes, "
         "day and night, weekends included. No borrowing: at most 100% in bitcoin.", "",
         "**%s** at %s (started with %s on %s: **%+.2f%%**, %s%s)." % (
             e(eq), r["at"], e(start), s["created"], 100 * (eq / start - 1),
             "+" if eq >= start else "-", e(abs(eq - start)))]
    if hv:
        L.append("Just holding bitcoin from the same moment: **%s** (%+.2f%%)." % (
            e(hv), 100 * (hv / start - 1)))
    L += ["", "Now: %.0f%% in bitcoin at $%s. Trend says %.0f%%, news: %s%s." % (
        100 * r["held_after"], "{:,.0f}".format(px), 100 * r["trend"], r["news"],
        (" (\"%s\", %s, %.0fh ago)" % (r["headline"]["title"], r["headline"]["publisher"],
                                        r["headline"]["age_h"])) if r.get("headline") else ""),
          "" if not r["note"] else "\n**%s**" % r["note"], ""]
    m = s.get("manual")
    if m:
        now_v = m["qty"] * px / acct.rate(fx)
        L += ["## Manual buy (your choice, outside the rule)", "",
              "Bought %.6f BTC at $%s on %s for %s (fee %s). Worth %s now: **%+.2f%%**. %s" % (
                  m["qty"], "{:,.0f}".format(m["price"]), m["at"], e(m["paid"]), e(m["fee"]),
                  e(now_v), 100 * (now_v / m["paid"] - 1),
                  "Held apart until the trend turns fully up or the 25% stop hits."
                  if s.get("manual_btc") else "Now part of the rule's position (or sold by the "
                  "stop)."), ""]
    L += ["![bitcoin demo](btc.svg)", "",
          "## Trades", "", "| time | side | BTC | price | value |", "|---|---|---:|---:|---:|"]
    for t in s["trades"][-30:][::-1]:
        L.append("| %s | %s | %.6f | $%s | %s |" % (t["at"], t["side"], t["qty"],
                                                    "{:,.0f}".format(t["price"]), e(t["value"])))
    if not s["trades"]:
        L.append("| | no trades yet | | | |")
    L += ["", "## News the bot used (last rounds that saw a signal)", ""]
    used = [x for x in s["rounds"] if x.get("headline")][-10:][::-1]
    for x in used:
        h = x["headline"]
        L.append("- %s: **%s** \u2014 [%s](%s) (%s)" % (x["at"], x["news"], h["title"], h["link"],
                                                        h["publisher"]))
    if not used:
        L.append("- No good or bad bitcoin headline in the last 12 hours of any round yet.")
    L += ["", "Latest headlines checked:", ""]
    for n in (s.get("news_seen") or [])[:6]:
        L.append("- %s (%s, %.0fh ago)" % (n["title"], n["publisher"], n["age_h"]))
    if bt and len(bt["strategy"]) > 30:
        a, b = stats(bt["strategy"]), stats(bt["hold"])
        L += ["", "## Backtest since %s (daily closes; trend + 25%% stop, fees included; "
              "the news rule is NOT in it)" % bt["dates"][0], "",
              "| | per year | total | worst drop | swings (vol) | last 12 months |",
              "|---|---:|---:|---:|---:|---:|"]
        for name, m in (("this bot", a), ("just holding bitcoin", b)):
            L.append("| %s | %+.1f%% | %+.0f%% | %.1f%% | %.0f%% | %+.1f%% |" % (
                name, 100 * m["cagr"], 100 * m["total"], 100 * m["max_dd"], 100 * m["vol"],
                100 * m["last_1y"]))
    L += ["", "Rules: trend from the 20/50/200-day averages; bad news halves the position, "
          "good news adds 25 points only in an uptrend; 25% below the peak it sells "
          "everything and waits for the trend to turn up again. Not financial advice."]
    with open(os.path.join(out_dir, "BTC.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    summary = {"at": r["at"], "equity": round(eq, 2), "start": start,
               "pnl": round(eq - start, 2), "pnl_pct": round(100 * (eq / start - 1), 2),
               "hold_value": round(hv, 2) if hv else None, "btc_share": r["held_after"],
               "price": px, "trades": len(s["trades"]), "last_news": r["news"],
               "last_headline": r.get("headline")}
    with open(os.path.join(out_dir, "latest.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)

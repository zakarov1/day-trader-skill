"""The six-seat day-trading desk (from the "DESK Guide"), run inside the paper
account as its own sleeve of capital.

Every round (every 30 minutes while the US market is open):
  1. Volume Scanner  - top 30 most-active stocks, today's volume vs the
                       10-day average adjusted for time of day; <= 3 picks;
                       skips stocks under $5 and leveraged/inverse ETFs.
  2. News Checker    - why is it moving: HARD / SOFT / RUMOR / NO CLEAR CATALYST.
  3. Entry/Exit      - limit entry <= 1% above price, stop, target >= 2x risk.
  4. Risk Manager    - FAIL: stop > 5% away, reward/risk < 2, correlated picks,
                       RUMOR, last 30 minutes before the close.
  5. Skeptic         - argues against; defaults to WAIT.
  6. Desk Lead       - final call as "TRADES:" + a JSON list.

With an LLM (Anthropic API key) seats 1-6 are Claude, with web search for the
News Checker and the Skeptic. Without one, every seat is a fixed rule (news
from Yahoo Finance headlines), so the desk still runs.

Whatever the seats say, code enforces the money rules: risk 0.5% of the whole
account per trade, at most 10% of it in one stock, never a symbol already
held, at most 3 new trades a round, bracket exits (stop and target), and
everything flat 20 minutes before the close. Long only.
"""

import datetime as dt
import json
import math
import os
import re
import urllib.parse

from . import net
from .backtest import cost_of

MOST_ACTIVE = ("https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved"
               "?scrIds=most_actives&count=30&formatted=false")
QUOTE = "https://query1.finance.yahoo.com/v7/finance/quote?symbols=%s"
SEARCH = "https://query1.finance.yahoo.com/v1/finance/search?q=%s&newsCount=8&quotesCount=0"
CHART_5M = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=1d&interval=5m"

LEVERAGED = re.compile(r"\b(2X|3X|-1X|-2X|-3X|ULTRA|ULTRAPRO|BULL|BEAR|LEVERAGED|INVERSE|"
                       r"DAILY TARGET|SHORT)\b", re.I)
HARD_WORDS = re.compile(r"\b(earnings|results|revenue|guidance|beats?|misses?|quarter|Q[1-4]|"
                        r"FDA|approv|acquir|merger|buyout|to buy|deal|contract|8-K|filing|"
                        r"dividend|buyback|repurchase|split|offering|bankrupt|lawsuit|"
                        r"settle|recall|layoffs?|CEO|resign)\w*", re.I)
SOFT_WORDS = re.compile(r"\b(upgrade|downgrade|price target|analyst|initiat|rating|sector|"
                        r"peers?|rally|surge|jumps?|soars?|climbs?|gains?)\w*", re.I)
RUMOR_WORDS = re.compile(r"\b(rumou?r|reportedly|said to|sources say|speculat|unconfirmed|"
                         r"could|may|considering|exploring)\b", re.I)

RULES = {"risk_pct": 0.5, "max_pos_pct": 10.0, "max_new_per_round": 3, "max_stop_pct": 5.0,
         "min_rr": 2.0, "max_chase_pct": 1.0, "flatten_min": 30, "no_new_min": 45,
         "min_price": 5.0, "min_vol_ratio": 2.0, "min_change_pct": 2.0}

PROMPTS = {
    "scanner": "You are the VOLUME SCANNER on a small paper-trading desk. You get a table of "
               "the most-traded US stocks right now: price, % change today, and today's volume "
               "versus the 10-day average adjusted for the time of day. Pick at most 3 stocks "
               "with genuinely unusual activity: a high volume ratio together with a clear "
               "price move. Skip stocks under $5 and leveraged ETFs. For each pick write one "
               "line: symbol, price, % change, volume ratio, and why it stands out. If nothing "
               "is unusual, say NOTHING UNUSUAL and stop. No predictions.",
    "news": "You are the NEWS CHECKER. For each stock the Scanner picked, use web search to "
            "find out WHY it is moving today. Headlines from Yahoo Finance are also in the "
            "chat. For each one report: the catalyst in one sentence, how solid it is (HARD "
            "NEWS = earnings, filing, official announcement; SOFT = analyst note, sector move; "
            "RUMOR = unconfirmed posts), when it came out, and the source. If you find no "
            "reason, write NO CLEAR CATALYST. Never invent news. Quote sources, do not guess.",
    "entry_exit": "You are the ENTRY/EXIT PLANNER. For each stock with HARD NEWS or SOFT news, "
                  "propose a long trade plan for today only: entry price (a limit price near "
                  "the current price, never more than 1% above it), stop loss (where the idea "
                  "is clearly wrong, for example below today's low or a recent level), and "
                  "target. The target must be at least 2 times as far from the entry as the "
                  "stop is. Show the reward-to-risk ratio. If no sensible plan exists, write NO "
                  "SETUP for that stock. Use only prices from the data in this chat.",
    "risk": "You are the RISK MANAGER. Check every proposed plan. Flag: stops wider than 5% "
            "from entry, reward-to-risk under 2, stocks that move together (same sector or same "
            "news), plans that rely on RUMOR, and anything in the last 30 minutes before the "
            "market closes. The program sizes positions automatically with fixed rules, so you "
            "do not pick share counts. Give each plan PASS or FAIL with one short reason.",
    "skeptic": "You are the SKEPTIC. Your job is to talk the desk out of bad trades. For each "
               "plan that passed Risk, give the strongest reason it could fail: the news is "
               "already priced in, the move is a pump on social media, the volume is fading, "
               "earnings or a big event is coming, the broader market is weak. You may use web "
               "search to check. End each one with your vote: BUY, WAIT or SKIP, and one "
               "sentence why. Default to WAIT when in doubt.",
    "lead": "You are the DESK LEAD. Read the whole chat and make the final call. Only approve "
            "BUY when: the News Checker found HARD or SOFT news, the plan passed Risk, and the "
            "Skeptic voted BUY or gave only weak objections. Most rounds should end with no "
            "trades, and that is fine. Write 2 to 4 short sentences explaining the decisions. "
            "Then write the line TRADES: and on the next line a JSON list, for example "
            "[{\"symbol\":\"ABC\",\"action\":\"BUY\",\"entry\":10.50,\"stop\":10.10,"
            "\"target\":11.30,\"reason\":\"earnings beat, volume 3x\"}]. Use action WAIT or "
            "SKIP for the others. If there are no trades write TRADES: and then [].",
}


# ---------------------------------------------------------------- market data

_YH = {"opener": None, "crumb": None}


def yahoo_json(url):
    """Yahoo's quote and screener endpoints want a session cookie and a crumb."""
    import http.cookiejar
    import urllib.request
    if _YH["opener"] is None:
        jar = http.cookiejar.CookieJar()
        _YH["opener"] = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        ua = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0)"}
        try:
            net.get("https://fc.yahoo.com", opener=_YH["opener"], headers=ua, retries=1)
        except net.NetError:
            pass  # 404 is normal; the cookie is what matters
        try:
            _YH["crumb"] = net.get("https://query1.finance.yahoo.com/v1/test/getcrumb",
                                   opener=_YH["opener"], headers=ua).decode().strip()
        except net.NetError:
            _YH["crumb"] = None
    if _YH["crumb"]:
        url += ("&" if "?" in url else "?") + "crumb=" + urllib.parse.quote(_YH["crumb"])
    return json.loads(net.get(url, opener=_YH["opener"],
                              headers={"User-Agent": "Mozilla/5.0 (Macintosh)"}).decode())


def session_fraction(now_ny):
    """Share of the regular session elapsed (0.05 .. 1)."""
    mins = (now_ny.hour * 60 + now_ny.minute) - (9 * 60 + 30)
    return min(1.0, max(0.05, mins / 390.0))


def parse_quotes(doc):
    res = doc.get("finance", {}).get("result") or doc.get("quoteResponse", {}).get("result") or []
    if res and isinstance(res, list) and "quotes" in (res[0] or {}):
        res = res[0]["quotes"]
    return res


def scan_table(quotes, now_ny, rules=RULES):
    """Most-actives -> rows with the time-adjusted volume ratio, filtered."""
    frac = session_fraction(now_ny)
    rows = []
    for q in quotes:
        s = q.get("symbol") or ""
        px = q.get("regularMarketPrice")
        avg = q.get("averageDailyVolume10Day") or q.get("averageDailyVolume3Month")
        vol = q.get("regularMarketVolume")
        if not (s and px and avg and vol) or "." in s or "^" in s:
            continue
        name = q.get("longName") or q.get("shortName") or ""
        if px < rules["min_price"] or (q.get("quoteType") == "ETF" and LEVERAGED.search(name)):
            continue
        rows.append({"symbol": s, "name": name, "price": float(px),
                     "change_pct": float(q.get("regularMarketChangePercent") or 0.0),
                     "vol_ratio": float(vol) / (float(avg) * frac),
                     "day_low": float(q.get("regularMarketDayLow") or px),
                     "day_high": float(q.get("regularMarketDayHigh") or px),
                     "sector": q.get("sector") or q.get("industry") or "",
                     "type": q.get("quoteType") or ""})
    rows.sort(key=lambda r: -r["vol_ratio"])
    return rows


def render_table(rows):
    out = ["symbol | price | change % | volume vs 10-day avg (time-adjusted) | day low | day high"]
    for r in rows:
        out.append("%s | %.2f | %+.1f%% | %.2fx | %.2f | %.2f" % (
            r["symbol"], r["price"], r["change_pct"], r["vol_ratio"], r["day_low"],
            r["day_high"]))
    return "\n".join(out)


def headlines(sym, now_utc, get=net.get_json):
    try:
        doc = get(SEARCH % urllib.parse.quote(sym))
    except (net.NetError, ValueError):
        return []
    out = []
    for n in doc.get("news") or []:
        t = n.get("providerPublishTime")
        age_h = (now_utc - dt.datetime(1970, 1, 1)).total_seconds() / 3600 - t / 3600 if t else 99
        if age_h <= 30:
            out.append({"title": n.get("title", ""), "publisher": n.get("publisher", ""),
                        "age_h": round(age_h, 1), "link": n.get("link", "")})
    return out


def classify(news):
    """Rules-only News Checker: HARD / SOFT / RUMOR / NONE from headlines."""
    if not news:
        return "NONE", None
    best = None
    for n in news:
        t = n["title"]
        if RUMOR_WORDS.search(t) and not HARD_WORDS.search(t):
            label = "RUMOR"
        elif HARD_WORDS.search(t):
            label = "HARD"
        elif SOFT_WORDS.search(t):
            label = "SOFT"
        else:
            continue
        rank = {"HARD": 3, "SOFT": 2, "RUMOR": 1}[label]
        if best is None or rank > best[0]:
            best = (rank, label, n)
    return (best[1], best[2]) if best else ("NONE", None)


# ---------------------------------------------------------------- hard rules

def plan_for(row, rules=RULES):
    """Mechanical Entry/Exit: entry at the price, stop under today's low (or 3%),
    never wider than the 5% cap, target 2.2x the risk."""
    entry = row["price"]
    stop = min(row["day_low"] * 0.998, entry * 0.985)
    stop = max(stop, entry * (1 - 0.03))
    target = entry + 2.2 * (entry - stop)
    return {"symbol": row["symbol"], "action": "BUY", "entry": round(entry, 2),
            "stop": round(stop, 2), "target": round(target, 2)}


def check_trade(t, price, mins_left, held, rules=RULES):
    """The code-side Risk Manager. Returns a reason string if the trade fails."""
    try:
        e, s, g = float(t["entry"]), float(t["stop"]), float(t["target"])
    except (KeyError, TypeError, ValueError):
        return "malformed plan"
    if t.get("symbol") in held:
        return "already held"
    if mins_left is not None and mins_left <= rules["no_new_min"]:
        return "last %d minutes before the close" % rules["no_new_min"]
    if not (s < e < g):
        return "stop/entry/target out of order"
    if e > price * (1 + rules["max_chase_pct"] / 100):
        return "entry chases more than %.0f%% above the price" % rules["max_chase_pct"]
    if (e - s) / e * 100 > rules["max_stop_pct"]:
        return "stop more than %.0f%% away" % rules["max_stop_pct"]
    if (g - e) / (e - s) < rules["min_rr"] - 1e-9:
        return "reward/risk under %.1f" % rules["min_rr"]
    return None


def size(entry, stop, account_equity, cash, rules=RULES):
    """USD to put in: risk-based, capped at max_pos_pct of the account and by cash.
    Fractional shares, so no rounding to whole shares."""
    risk_ps = entry - stop
    if risk_ps <= 0:
        return 0.0
    by_risk = account_equity * rules["risk_pct"] / 100 / risk_ps * entry
    by_cap = account_equity * rules["max_pos_pct"] / 100
    return max(0.0, min(by_risk, by_cap, cash))


def parse_lead(text):
    try:
        tail = text[text.rindex("TRADES:") + 7:]
        return json.loads(tail[tail.index("["): tail.rindex("]") + 1])
    except ValueError:
        return None


# ---------------------------------------------------------------- the sleeve account

class DeskBook:
    """Desk sleeve: USD cash + open bracket trades + closed-trade log."""

    def __init__(self, path, start_amount, currency="EUR"):
        self.path = path
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                self.s = json.load(fh)
        else:
            self.s = {"currency": currency, "start_amount": start_amount, "cash_usd": None,
                      "open": [], "closed": [], "rounds": [], "history": []}

    def fund(self, fx):
        if self.s["cash_usd"] is None:
            self.s["cash_usd"] = self.s["start_amount"] * (1.0 if self.s["currency"] == "USD"
                                                            else fx)

    def deposit(self, amount, fx, when, ts=None):
        """Add money to the sleeve; start_amount rises with it (not profit)."""
        if self.s["cash_usd"] is not None:
            self.s["cash_usd"] += amount * (1.0 if self.s["currency"] == "USD" else fx)
        self.s["start_amount"] += amount
        self.s.setdefault("deposits", []).append({"at": when, "ts": ts, "amount": amount})

    def held(self):
        return {t["symbol"] for t in self.s["open"]}

    def equity_usd(self, prices):
        return self.s["cash_usd"] + sum(t["qty"] * prices.get(t["symbol"], t["entry_fill"])
                                        for t in self.s["open"])

    def open_trade(self, t, usd, when):
        c = cost_of(t["symbol"]) * 0.5
        fill = float(t["entry"]) * (1 + c)
        qty = usd * (1 - c) / fill
        self.s["cash_usd"] -= usd
        rec = {"symbol": t["symbol"], "opened": when, "entry_fill": fill, "qty": qty,
               "usd": usd, "stop": float(t["stop"]), "target": float(t["target"]),
               "reason": t.get("reason", ""), "source": t.get("source", "")}
        self.s["open"].append(rec)
        return rec

    def close_trade(self, rec, price, when, why):
        c = cost_of(rec["symbol"]) * 0.5
        fill = price * (1 - c)
        proceeds = rec["qty"] * fill * (1 - c)
        self.s["cash_usd"] += proceeds
        self.s["open"] = [t for t in self.s["open"] if t is not rec]
        done = dict(rec, closed=when, exit_fill=fill, pnl_usd=proceeds - rec["usd"],
                    r_multiple=(fill - rec["entry_fill"]) / max(1e-9, rec["entry_fill"]
                                                                - rec["stop"]),
                    exit_reason=why)
        self.s["closed"].append(done)
        return done

    def save(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.s, fh, indent=1)
        os.replace(tmp, self.path)


def bracket_exit(rec, bars):
    """First stop or target hit in 5-minute bars after entry. A bar touching
    both counts as the stop (worst case). -> (price, why) or None."""
    for b in bars:
        if b["t"] <= rec.get("opened_ts", 0):
            continue
        if b["l"] is not None and b["l"] <= rec["stop"]:
            return min(rec["stop"], b["o"] or rec["stop"]), "stop"
        if b["h"] is not None and b["h"] >= rec["target"]:
            return max(rec["target"], min(b["o"] or rec["target"], rec["target"] * 1.02)), "target"
    return None


def intraday_bars(sym, get=net.get_json):
    doc = get(CHART_5M % urllib.parse.quote(sym))
    r = (doc.get("chart", {}).get("result") or [{}])[0]
    q = (r.get("indicators", {}).get("quote") or [{}])[0]
    out = []
    for i, t in enumerate(r.get("timestamp") or []):
        out.append({"t": t, "o": q.get("open", [None])[i], "h": q.get("high", [None])[i],
                    "l": q.get("low", [None])[i], "c": q.get("close", [None])[i]})
    return out


def stats(closed):
    """The Friday grading numbers, on every closed desk trade."""
    n = len(closed)
    if not n:
        return {"trades": 0}
    wins = [t["pnl_usd"] for t in closed if t["pnl_usd"] > 0]
    losses = [-t["pnl_usd"] for t in closed if t["pnl_usd"] <= 0]
    wr = len(wins) / n
    aw = sum(wins) / len(wins) if wins else 0.0
    al = sum(losses) / len(losses) if losses else 0.0
    streak = worst = 0
    for t in closed:
        streak = streak + 1 if t["pnl_usd"] <= 0 else 0
        worst = max(worst, streak)
    return {"trades": n, "win_rate": wr, "avg_win": aw, "avg_loss": al,
            "expectancy": wr * aw - (1 - wr) * al, "worst_losing_streak": worst,
            "total_pnl": sum(t["pnl_usd"] for t in closed),
            "avg_r": sum(t["r_multiple"] for t in closed) / n}


# ---------------------------------------------------------------- one round

def telegram(text):
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return
    try:
        net.get("https://api.telegram.org/bot%s/sendMessage" % tok,
                data={"chat_id": chat, "text": text[:4000]}, retries=1)
    except net.NetError:
        pass


def _session_open_ts(now_utc):
    """Unix time of today's 9:30 New York open (now_utc is a naive UTC datetime)."""
    import datetime as dt
    from .engine import ny_now
    ny = ny_now(now_utc)
    off = now_utc - ny
    open_utc = dt.datetime.combine(ny.date(), dt.time(9, 30)) + off
    return int((open_utc - dt.datetime(1970, 1, 1)).total_seconds())


def run_round(book, now_ny, now_utc, mins_left, account_equity_usd, fx, log=print,
              get=None, use_llm=None, rules=RULES):
    """Manage open trades, then hold one desk meeting. Returns the round record."""
    from . import llm
    get = get or yahoo_json
    when = now_ny.strftime("%Y-%m-%d %H:%M")
    rec = {"at": when, "mode": None, "chat": [], "opened": [], "closed": [], "rejected": []}
    book.fund(fx)

    # 1) brackets and the end-of-day flatten
    for t in list(book.s["open"]):
        try:
            bars = intraday_bars(t["symbol"], get)
        except (net.NetError, ValueError) as exc:
            log("desk: no bars for %s: %s" % (t["symbol"], exc))
            continue
        last = next((b["c"] for b in reversed(bars) if b["c"]), None)
        if t.get("opened", when)[:10] < when[:10]:
            # a day trade still open from an earlier session (its flatten was missed):
            # close it at today's price, never at a past one
            today = [b for b in bars if b["c"] and b["t"] >= _session_open_ts(now_utc)]
            if today:
                rec["closed"].append(book.close_trade(t, today[-1]["c"], when,
                                                      "carried overnight, closed at the open"))
            continue
        hit = bracket_exit(t, bars)
        if hit:
            rec["closed"].append(book.close_trade(t, hit[0], when, hit[1]))
        elif mins_left is not None and mins_left <= rules["flatten_min"] and last:
            rec["closed"].append(book.close_trade(t, last, when, "end-of-day flatten"))
    if mins_left is not None and mins_left <= rules["flatten_min"]:
        rec["mode"] = "flatten"
        book.s["rounds"] = (book.s["rounds"] + [_slim(rec)])[-300:]
        return rec

    # 2) the meeting
    try:
        quotes = parse_quotes(get(MOST_ACTIVE))
    except (net.NetError, ValueError) as exc:
        rec["mode"] = "no data: %s" % exc
        book.s["rounds"] = (book.s["rounds"] + [_slim(rec)])[-300:]
        return rec
    rows = scan_table(quotes, now_ny, rules)
    news = {r["symbol"]: headlines(r["symbol"], now_utc, get) for r in rows[:10]}
    use_llm = llm.available() if use_llm is None else use_llm
    held = book.held()
    prices = {r["symbol"]: r["price"] for r in rows}
    if use_llm:
        rec["mode"] = "llm"
        plan = _llm_meeting(rec, rows, news, now_ny, mins_left, account_equity_usd)
    else:
        rec["mode"] = "rules"
        plan = _rules_meeting(rec, rows, news, now_ny, rules)
    if plan is None:
        rec["rejected"].append({"symbol": "-", "why": "no valid TRADES list from the lead"})
        plan = []

    # 3) code-side gate and sizing
    sectors = set()
    new = 0
    for t in plan:
        if str(t.get("action", "")).upper() != "BUY":
            continue
        sym = str(t.get("symbol", "")).upper()
        t["symbol"] = sym
        px = prices.get(sym)
        why = None if px else "not in the scanned table"
        why = why or check_trade(t, px, mins_left, held, rules)
        row = next((r for r in rows if r["symbol"] == sym), {})
        if not why and row.get("sector") and row["sector"] in sectors:
            why = "same sector as another pick this round"
        if not why and new >= rules["max_new_per_round"]:
            why = "max %d new trades a round" % rules["max_new_per_round"]
        usd = 0.0 if why else size(float(t["entry"]), float(t["stop"]), account_equity_usd,
                                   book.s["cash_usd"], rules)
        if not why and usd < 1.0:
            why = "size rounds to zero (not enough desk cash)"
        if why:
            rec["rejected"].append({"symbol": sym, "why": why})
            continue
        t["entry"] = min(float(t["entry"]), px)   # a limit at/above the price fills at the price
        o = book.open_trade(t, usd, when)
        o["opened_ts"] = int((now_utc - dt.datetime(1970, 1, 1)).total_seconds())
        rec["opened"].append(o)
        held.add(sym)
        sectors.add(row.get("sector"))
        new += 1
    eq = book.equity_usd(prices)
    book.s["history"].append({"at": when, "equity_usd": round(eq, 2),
                              "equity": round(eq / (fx if book.s["currency"] != "USD" else 1), 2)})
    book.s["history"] = book.s["history"][-2000:]
    book.s["rounds"] = (book.s["rounds"] + [_slim(rec)])[-300:]
    if rec["opened"] or rec["closed"]:
        telegram("DESK %s\n%s" % (when, "\n".join(
            ["BUY %s $%.2f @ %.2f stop %.2f target %.2f" % (o["symbol"], o["usd"],
                                                            o["entry_fill"], o["stop"],
                                                            o["target"]) for o in rec["opened"]]
            + ["SELL %s %s pnl $%.2f" % (c["symbol"], c["exit_reason"], c["pnl_usd"])
               for c in rec["closed"]])))
    return rec


def _slim(rec):
    return {"at": rec["at"], "mode": rec["mode"],
            "chat": [(k, v[:1500]) for k, v in rec["chat"]],
            "opened": [o["symbol"] for o in rec["opened"]],
            "closed": [(c["symbol"], c["exit_reason"], round(c["pnl_usd"], 2))
                       for c in rec["closed"]],
            "rejected": rec["rejected"]}


def _rules_meeting(rec, rows, news, now_ny, rules):
    picks = [r for r in rows if r["vol_ratio"] >= rules["min_vol_ratio"]
             and r["change_pct"] >= rules["min_change_pct"]][:3]
    rec["chat"].append(("SCANNER", "\n".join(
        "%s %.2f %+.1f%% vol %.1fx" % (r["symbol"], r["price"], r["change_pct"], r["vol_ratio"])
        for r in picks) or "NOTHING UNUSUAL"))
    plan, lines_n, lines_s = [], [], []
    for r in picks:
        label, item = classify(news.get(r["symbol"], []))
        lines_n.append("%s: %s%s" % (r["symbol"], label if label != "NONE" else
                                     "NO CLEAR CATALYST",
                                     (" - %s (%s, %.0fh ago)" % (item["title"], item["publisher"],
                                                                 item["age_h"])) if item else ""))
        if label not in ("HARD", "SOFT"):
            continue
        # Skeptic: no chasing a stock already up > 15%, or one sitting at its low
        rng = r["day_high"] - r["day_low"]
        pos_in_range = (r["price"] - r["day_low"]) / rng if rng > 0 else 0.5
        if r["change_pct"] > 15:
            lines_s.append("%s: up %.0f%% already, likely priced in. WAIT" % (r["symbol"],
                                                                             r["change_pct"]))
            continue
        if pos_in_range < 0.5:
            lines_s.append("%s: fading, price in the lower half of today's range. WAIT"
                           % r["symbol"])
            continue
        lines_s.append("%s: holding near the highs on %s news. BUY" % (r["symbol"], label))
        t = plan_for(r, rules)
        t["reason"] = "%s news, volume %.1fx" % (label, r["vol_ratio"])
        t["source"] = item["link"] if item else ""
        plan.append(t)
    rec["chat"].append(("NEWS", "\n".join(lines_n) or "-"))
    rec["chat"].append(("SKEPTIC", "\n".join(lines_s) or "-"))
    rec["chat"].append(("DESK LEAD", "TRADES:\n" + json.dumps(plan)))
    return plan


def _llm_meeting(rec, rows, news, now_ny, mins_left, eq_usd):
    from . import llm
    desk = llm.Desk()
    chat = ("New York time: %s. Minutes until the market closes: %s. Paper account value: "
            "$%s.\n\nMARKET DATA\n%s\n\nYAHOO FINANCE HEADLINES (last 30 hours)\n%s" % (
                now_ny.strftime("%Y-%m-%d %H:%M"), "%.0f" % mins_left if mins_left else "?",
                "{:,.0f}".format(eq_usd), render_table(rows[:30]),
                "\n".join("%s: %s" % (s, " | ".join("%s (%s, %.0fh)" % (n["title"],
                                                                         n["publisher"],
                                                                         n["age_h"])
                                                     for n in ns[:4]) or "none")
                          for s, ns in news.items())))
    msg = ""
    for name, key, search in [("SCANNER", "scanner", False), ("NEWS", "news", True),
                              ("ENTRY/EXIT", "entry_exit", False), ("RISK", "risk", False),
                              ("SKEPTIC", "skeptic", True), ("DESK LEAD", "lead", False)]:
        msg = desk.ask(PROMPTS[key], chat, search)
        rec["chat"].append((name, msg))
        chat += "\n\n[%s]\n%s" % (name, msg)
        if name == "SCANNER" and "NOTHING UNUSUAL" in msg.upper()[:200]:
            rec["chat"].append(("DESK LEAD", "TRADES:\n[]"))
            rec["llm_usage"] = desk.cost_tokens
            return []
    rec["llm_usage"] = desk.cost_tokens
    return parse_lead(msg)

"""Where orders go.

PaperBroker   built-in simulated account (default). Starts with a deposit
              in any currency (EUR 1,000 by default), converts to USD at the
              day's EUR/USD rate, buys fractional shares and coins at the
              current price plus slippage and fees, and keeps its whole
              history in one JSON file.
AlpacaBroker  Alpaca's trading API. Paper account unless BOTH the config says
              "live": true AND the environment has
              TRADER_AUTO_LIVE=I-UNDERSTAND-THIS-IS-REAL-MONEY.
"""

import datetime as dt
import json
import os
import urllib.parse

from . import net
from .backtest import cost_of
from .data import is_crypto

LIVE_PHRASE = "I-UNDERSTAND-THIS-IS-REAL-MONEY"


def plan_orders(target, qty, prices, equity, min_trade, mode="normal"):
    """Target weights + current quantities -> orders, sells first.
    Each order: {"sym", "side", "qty", "usd", "close": bool}."""
    sells, buys = [], []
    for s in sorted(set(target) | set(qty)):
        px = prices.get(s)
        if not px:
            continue
        have = qty.get(s, 0.0)
        want_usd = target.get(s, 0.0) * equity
        diff = want_usd - have * px
        if abs(diff) < min_trade and not (s not in target and have > 0):
            continue
        if diff < 0:
            q = have if s not in target else min(have, -diff / px)
            if q * px >= 1.0 or s not in target:
                sells.append({"sym": s, "side": "sell", "qty": q, "usd": q * px,
                              "close": s not in target})
        elif mode == "normal":
            buys.append({"sym": s, "side": "buy", "qty": diff / px, "usd": diff,
                         "close": False})
    return sells + buys


class PaperBroker:
    def __init__(self, path, start_amount=1000.0, currency="EUR"):
        self.path = path
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                self.s = json.load(fh)
        else:
            self.s = {"currency": currency, "start_amount": start_amount, "created": None,
                      "cash_usd": None, "positions": {}, "history": [], "trades": [],
                      "peak": start_amount, "halted": False, "fx_at_start": None}

    @property
    def started(self):
        return self.s["cash_usd"] is not None

    def fund(self, fx_usd_per_ccy, when):
        """First run: deposit the start amount, converted to USD."""
        if self.started:
            return
        rate = 1.0 if self.s["currency"] == "USD" else fx_usd_per_ccy
        self.s["cash_usd"] = self.s["start_amount"] * rate
        self.s["fx_at_start"] = rate
        self.s["created"] = when

    def deposit(self, amount, fx_usd_per_ccy, when, ts=None):
        """Add money (account currency). Raises start_amount by the same amount so it
        is never counted as profit, and the drawdown peak with it."""
        if self.started:
            rate = 1.0 if self.s["currency"] == "USD" else fx_usd_per_ccy
            self.s["cash_usd"] += amount * rate
        if self.s.get("peak"):
            self.s["peak"] += amount
        self.s["start_amount"] += amount
        self.s.setdefault("deposits", []).append({"at": when, "ts": ts, "amount": amount})

    def positions(self):
        return {k: v for k, v in self.s["positions"].items() if v > 1e-12}

    def equity_usd(self, prices):
        return self.s["cash_usd"] + sum(q * prices.get(s, 0.0) for s, q in self.positions().items())

    def execute(self, orders, prices, when):
        done = []
        for o in orders:
            px = prices[o["sym"]]
            c = cost_of(o["sym"])
            slip, fee = c * 0.5, c * 0.5
            pos = self.s["positions"]
            if o["side"] == "sell":
                q = min(o["qty"], pos.get(o["sym"], 0.0))
                fill = px * (1 - slip)
                gross = q * fill
                self.s["cash_usd"] += gross * (1 - fee)
                pos[o["sym"]] = pos.get(o["sym"], 0.0) - q
                if o.get("close") or pos[o["sym"]] < 1e-9:
                    pos.pop(o["sym"], None)
            else:
                usd = min(o["usd"], self.s["cash_usd"])
                if usd < 1.0:
                    continue
                fill = px * (1 + slip)
                q = usd * (1 - fee) / fill
                self.s["cash_usd"] -= usd
                pos[o["sym"]] = pos.get(o["sym"], 0.0) + q
                gross = usd
            t = {"at": when, "sym": o["sym"], "side": o["side"], "qty": round(q, 8),
                 "price": round(fill, 6), "usd": round(gross, 2)}
            self.s["trades"].append(t)
            done.append(t)
        return done

    def mark(self, prices, fx, when):
        """Record today's equity in the account currency."""
        eq_usd = self.equity_usd(prices)
        rate = 1.0 if self.s["currency"] == "USD" else fx
        eq = eq_usd / rate
        h = self.s["history"]
        row = {"date": when[:10], "at": when, "equity": round(eq, 2),
               "equity_usd": round(eq_usd, 2), "fx": rate,
               "cash_usd": round(self.s["cash_usd"], 2)}
        if h and h[-1]["date"] == row["date"]:
            h[-1] = row
        else:
            h.append(row)
        self.s["peak"] = max(self.s.get("peak") or eq, eq)
        return eq

    def last_equity(self):
        h = self.s["history"]
        return h[-2]["equity"] if len(h) >= 2 else (h[-1]["equity"] if h else None)

    def save(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.s, fh, indent=1)
        os.replace(tmp, self.path)


def to_alpaca(sym):
    if is_crypto(sym):
        return sym.replace("-", "/")
    return sym.replace("-", ".")


def from_alpaca(sym, asset_class=""):
    if asset_class == "crypto" or "/" in sym:
        s = sym.replace("/", "")
        return s[:-3] + "-USD" if s.endswith("USD") else s
    return sym.replace(".", "-")


class AlpacaBroker:
    PAPER = "https://paper-api.alpaca.markets"
    LIVE = "https://api.alpaca.markets"

    def __init__(self, live=False):
        k, s = os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_SECRET_KEY")
        if not (k and s):
            raise net.NetError("set ALPACA_API_KEY and ALPACA_SECRET_KEY (paper keys)")
        if live and os.environ.get("TRADER_AUTO_LIVE") != LIVE_PHRASE:
            raise net.NetError("live trading needs TRADER_AUTO_LIVE=%s in the environment"
                               % LIVE_PHRASE)
        self.base = self.LIVE if live else self.PAPER
        self.h = {"APCA-API-KEY-ID": k, "APCA-API-SECRET-KEY": s,
                  "Content-Type": "application/json"}

    def _req(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        raw = net.get(self.base + path, headers=self.h, data=data, method=method, retries=2)
        return json.loads(raw.decode()) if raw else {}

    def account(self):
        return self._req("GET", "/v2/account")

    def clock(self):
        return self._req("GET", "/v2/clock")

    def positions(self):
        out = {}
        for p in self._req("GET", "/v2/positions"):
            out[from_alpaca(p["symbol"], p.get("asset_class", ""))] = float(p["qty"])
        return out

    def execute(self, orders, prices, when, market_open=True):
        done = []
        for o in orders:
            sym = to_alpaca(o["sym"])
            crypto = is_crypto(o["sym"])
            if not crypto and not market_open:
                done.append({"at": when, "sym": o["sym"], "side": o["side"],
                             "status": "skipped: market closed"})
                continue
            try:
                if o["side"] == "sell" and o.get("close"):
                    r = self._req("DELETE", "/v2/positions/%s" % urllib.parse.quote(sym, safe=""))
                else:
                    body = {"symbol": sym, "side": o["side"], "type": "market",
                            "time_in_force": "gtc" if crypto else "day"}
                    if o["side"] == "buy":
                        body["notional"] = "%.2f" % o["usd"]
                    else:
                        body["qty"] = "%.9f" % o["qty"]
                    r = self._req("POST", "/v2/orders", body)
                done.append({"at": when, "sym": o["sym"], "side": o["side"],
                             "usd": round(o["usd"], 2), "status": r.get("status", "sent"),
                             "id": r.get("id")})
            except net.NetError as exc:
                done.append({"at": when, "sym": o["sym"], "side": o["side"],
                             "status": "failed: %s" % exc})
        return done

"""One full run: data -> every strategy -> allocator -> risk -> broker -> report."""

import datetime as dt
import json
import os
import sys

from . import allocator, backtest, copytrade, net, report, risk
from .brokers import AlpacaBroker, PaperBroker, plan_orders
from .data import FX_EURUSD, Bars, Panel, is_crypto
from .strategies import all_universe, rules_strategies

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

DEFAULT_CONFIG = {
    "broker": "paper",
    "paper": {"start_amount": 750.0, "currency": "EUR"},
    "desk": {"enabled": True, "start_amount": 250.0},
    "alpaca": {"live": False},
    "history_start": "2017-01-01",
    "report_start": "2019-01-01",
    "copy_since": "2023-01-01",
    "copy_sources": ["congress_house", "congress_senate", "insiders", "funds_13f",
                     "activists_13d", "superinvestors", "ark"],
    "max_copy_symbols": 350,
    "min_trade": 5.0,
    "allocator": {},
    "risk": {},
    "cache_dir": os.path.join(ROOT, ".cache"),
    "results_dir": os.path.join(ROOT, "live"),
}


def log(*a):
    print("[trader-auto]", *a, file=sys.stderr, flush=True)


def load_config(path=None):
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            user = json.load(fh)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    for k in ("cache_dir", "results_dir"):
        if not os.path.isabs(cfg[k]):
            cfg[k] = os.path.join(ROOT, cfg[k])
    return cfg


# ---------------------------------------------------------------- New York time

def _nth_sunday(y, m, n):
    d = dt.date(y, m, 1)
    d += dt.timedelta(days=(6 - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def ny_now(utc=None):
    utc = utc or dt.datetime.utcnow()
    start = dt.datetime.combine(_nth_sunday(utc.year, 3, 2), dt.time(7))
    end = dt.datetime.combine(_nth_sunday(utc.year, 11, 1), dt.time(6))
    return utc + dt.timedelta(hours=-4 if start <= utc < end else -5)


# ---------------------------------------------------------------- the run

def _copy_universe(copies, limit):
    if not copies:
        return []
    per = max(10, limit // len(copies))
    out = []
    for c in copies:
        if hasattr(c, "events"):
            last = {}
            for e in c.events:
                if e["side"] == "buy":
                    last[e["sym"]] = max(last.get(e["sym"], ""), e["date"])
            syms = sorted(last, key=lambda s: last[s], reverse=True)[:per]
        else:
            syms = c.universe()[:per]
        out.extend(syms)
    return sorted(set(out))


def held_symbols(cfg):
    p = os.path.join(cfg["results_dir"], "paper-account.json")
    if not os.path.isfile(p):
        return set()
    with open(p, encoding="utf-8") as fh:
        return set(json.load(fh).get("positions", {}))


def evaluate(cfg, offline=False, now_utc=None, sources=None):
    """Everything except trading. Returns a dict the report and the broker use."""
    now = ny_now(now_utc)
    today = now.date().isoformat()
    strats = rules_strategies()
    copies, counts = [], {}
    if cfg.get("copy_sources"):
        copies, counts = copytrade.build_copy_strategies(
            cfg["cache_dir"], cfg["copy_since"], offline=offline, log=log,
            sources=sources or cfg["copy_sources"])
    syms = sorted(set(all_universe(strats)) | set(_copy_universe(copies, cfg["max_copy_symbols"]))
                  | {FX_EURUSD, "SPY"} | held_symbols(cfg))
    bars = Bars(cfg["cache_dir"], offline=offline, log=log)
    log("fetching daily bars for %d symbols" % len(syms))
    got, missing = bars.many(syms, start=dt.date.fromisoformat(cfg["history_start"]))
    if "SPY" not in got:
        raise net.NetError("no SPY data; cannot build the calendar")

    # live prices = the latest bar (may be today's unfinished one); decisions use finished days
    live = {s: b[-1]["c"] for s, b in got.items() if b}
    for s, m in bars.meta.items():
        if m.get("regularMarketPrice"):
            live[s] = float(m["regularMarketPrice"])
    session_open = now.weekday() < 5 and dt.time(9, 30) <= now.time() < dt.time(16, 0)
    done = {}
    for s, b in got.items():
        if b and b[-1]["d"] >= today and (session_open or is_crypto(s)):
            done[s] = b[:-1]
        else:
            done[s] = b
    panel = Panel(done, start=cfg["history_start"])
    n = len(panel)
    log("panel: %d days %s .. %s, %d symbols" % (n, panel.dates[0], panel.dates[-1],
                                                len(panel.symbols)))

    results = {}
    for s in strats + copies:
        r = backtest.run(s, panel)
        results[s.name] = {"strategy": s, "run": r}
    rep_i = next((i for i, d in enumerate(panel.dates) if d >= cfg["report_start"]), 0)
    returns = {k: v["run"]["returns"] for k, v in results.items()}
    fwd = [s.name for s in copies if getattr(s, "forward_only", False)]
    gross = {k: [sum(w.values()) for w in v["run"]["weights"]] for k, v in results.items()}
    meta_r, meta_hist = allocator.meta_backtest(returns, n, cfg["allocator"], fwd, gross)
    alloc, scores = allocator.allocate(returns, n - 1, cfg["allocator"], fwd)
    targets = {k: v["run"]["target"] for k, v in results.items()}
    book, notes = risk.limit_book(allocator.combine(alloc, targets, cfg["allocator"]),
                                 cfg["risk"])

    table = []
    for k, v in results.items():
        m = backtest.metrics(v["run"]["returns"][rep_i:], panel.dates[rep_i:])
        table.append(dict(m, name=k, kind=v["strategy"].kind,
                          description=v["strategy"].description,
                          score=scores.get(k), alloc=alloc.get(k, 0.0),
                          holdings=targets.get(k) or {}))
    meta_m = backtest.metrics(meta_r[rep_i:], panel.dates[rep_i:])
    return {"now_ny": now.strftime("%Y-%m-%d %H:%M"), "today": today, "panel": panel,
            "rep_i": rep_i, "results": results, "table": table, "meta": meta_m,
            "meta_returns": meta_r, "meta_hist": meta_hist, "alloc": alloc, "book": book,
            "risk_notes": notes, "live_prices": live, "missing": missing,
            "source_counts": counts, "session_open": session_open,
            "fx": live.get(FX_EURUSD)}


def trade(cfg, ev, dry_run=False):
    """Rebalance the account to ev['book']. Returns the account summary."""
    prices = ev["live_prices"]
    when = ev["now_ny"]
    os.makedirs(cfg["results_dir"], exist_ok=True)
    if cfg["broker"] == "alpaca":
        return _trade_alpaca(cfg, ev, prices, when, dry_run)
    p = PaperBroker(os.path.join(cfg["results_dir"], "paper-account.json"),
                    cfg["paper"]["start_amount"], cfg["paper"]["currency"])
    fx = ev["fx"] or 1.0
    p.fund(fx, when)
    rate = 1.0 if p.s["currency"] == "USD" else fx
    eq_usd = p.equity_usd(prices)
    eq = eq_usd / rate
    last = p.s["history"][-1]["equity"] if p.s["history"] else None
    mode, why = risk.guards(eq, p.s.get("peak"), last, p.s.get("halted"), cfg["risk"])
    target = {} if mode in ("liquidate", "halted") else ev["book"]
    if mode == "liquidate":
        p.s["halted"] = True
    orders = plan_orders(target, p.positions(), prices, eq_usd,
                         max(cfg["min_trade"] * rate, 0.005 * eq_usd), mode)
    fills = [] if dry_run else p.execute(orders, prices, when)
    eq_after = p.mark(prices, fx, when) if not dry_run else eq
    if not dry_run:
        p.s.setdefault("runs", []).append({"at": when, "mode": mode, "why": why,
                                           "orders": len(fills),
                                           "alloc": {k: round(v, 4) for k, v in
                                                     ev["alloc"].items()}})
        p.s["runs"] = p.s["runs"][-400:]
        p.save()
    return {"broker": "paper", "currency": p.s["currency"], "mode": mode, "why": why,
            "orders": orders, "fills": fills, "equity": eq_after,
            "start_amount": p.s["start_amount"], "created": p.s["created"],
            "positions": {s: {"qty": q, "usd": q * prices.get(s, 0.0)}
                          for s, q in p.positions().items()},
            "cash_usd": p.s["cash_usd"], "history": p.s["history"], "trades": p.s["trades"],
            "fx": rate, "peak": p.s.get("peak")}


def _trade_alpaca(cfg, ev, prices, when, dry_run):
    br = AlpacaBroker(live=bool(cfg["alpaca"].get("live")))
    st_path = os.path.join(cfg["results_dir"], "alpaca-state.json")
    st = json.load(open(st_path)) if os.path.isfile(st_path) else {"peak": None, "halted": False,
                                                                   "history": []}
    acct = br.account()
    eq = float(acct["equity"])
    last = float(acct.get("last_equity") or eq)
    mode, why = risk.guards(eq, st.get("peak"), last, st.get("halted"), cfg["risk"])
    target = {} if mode in ("liquidate", "halted") else ev["book"]
    if mode == "liquidate":
        st["halted"] = True
    pos = br.positions()
    orders = plan_orders(target, pos, prices, eq, max(cfg["min_trade"], 0.005 * eq), mode)
    is_open = bool(br.clock().get("is_open"))
    fills = [] if dry_run else br.execute(orders, prices, when, market_open=is_open)
    st["peak"] = max(st.get("peak") or eq, eq)
    st["history"] = (st.get("history") or [])[-1000:] + [{"date": when[:10], "equity": eq}]
    if not dry_run:
        with open(st_path, "w") as fh:
            json.dump(st, fh, indent=1)
    return {"broker": "alpaca-live" if cfg["alpaca"].get("live") else "alpaca-paper",
            "currency": "USD", "mode": mode, "why": why, "orders": orders, "fills": fills,
            "equity": eq, "positions": {s: {"qty": q, "usd": q * prices.get(s, 0.0)}
                                        for s, q in pos.items()},
            "history": st["history"], "trades": fills, "fx": 1.0, "peak": st["peak"],
            "start_amount": None, "created": None, "cash_usd": float(acct.get("cash", 0))}


def desk_book(cfg):
    from .desk import DeskBook
    return DeskBook(os.path.join(cfg["results_dir"], "desk-account.json"),
                    cfg["desk"]["start_amount"], cfg["paper"]["currency"])


def top_up(cfg, fx, when, ts=None):
    """If the config now asks for more money than the paper accounts started with,
    deposit the difference (raising the start amounts, so it is not profit).
    Returns [(account, amount)] deposited. Never takes money out."""
    done = []
    if cfg["broker"] != "paper":
        return done
    path = os.path.join(cfg["results_dir"], "paper-account.json")
    if os.path.isfile(path):
        p = PaperBroker(path)
        add = round(float(cfg["paper"]["start_amount"]) - p.s["start_amount"], 2)
        if add > 0:
            p.deposit(add, fx, when, ts)
            p.save()
            done.append(("long-term", add))
    if cfg["desk"].get("enabled") and os.path.isfile(os.path.join(cfg["results_dir"],
                                                                  "desk-account.json")):
        d = desk_book(cfg)
        add = round(float(cfg["desk"]["start_amount"]) - d.s["start_amount"], 2)
        if add > 0:
            d.deposit(add, fx, when, ts)
            d.save()
            done.append(("desk", add))
    return done


def run(cfg, offline=False, dry_run=False, now_utc=None):
    ev = evaluate(cfg, offline=offline, now_utc=now_utc)
    acct = trade(cfg, ev, dry_run=dry_run)
    desk = desk_book(cfg) if cfg["desk"].get("enabled") and cfg["broker"] == "paper" else None
    report.write(cfg["results_dir"], ev, acct, desk)
    return ev, acct

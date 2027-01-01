#!/usr/bin/env python3
"""trader-auto: a fully automated, multi-strategy, copy-trading paper trader.

    python3 auto.py backtest            # every strategy + the allocator, no trading
    python3 auto.py run                 # rebalance the long-term account (paper by default)
    python3 auto.py run --dry-run       # show the orders, place nothing
    python3 auto.py desk                # one meeting of the six-seat day-trading desk
    python3 auto.py tick                # what the scheduler calls: desk every 30 min in
                                        # market hours, the long-term rebalance once a day
    python3 auto.py mark                # price the account now, redraw LIVE.md
    python3 auto.py feed --out F        # live value now + holdings as JSON for the watch page
    python3 auto.py btc                 # one round of the separate bitcoin demo (24/7)
    python3 auto.py status              # the latest results
    python3 auto.py resume              # turn the drawdown kill switch back off

Options: --config FILE (default trader-auto/config.json if present), --offline
(cached data only), --now "YYYY-MM-DD HH:MM" (pin the New York clock).

Paper money by default. Not financial advice.
"""

import argparse
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from autotrader import engine, live, net, report  # noqa: E402
from autotrader import desk as deskmod  # noqa: E402


def _now_utc(args):
    if not args.now:
        return None
    ny = dt.datetime.strptime(args.now, "%Y-%m-%d %H:%M")
    for off in (4, 5):
        utc = ny + dt.timedelta(hours=off)
        if engine.ny_now(utc) == ny:
            return utc
    return ny + dt.timedelta(hours=5)


EARLY_CLOSE = {"2026-11-27", "2026-12-24", "2027-11-26"}


def market_state(get=None):
    """(is_open, minutes_left) from Yahoo's SPY quote, with the clock as backup."""
    now = engine.ny_now()
    close = dt.time(13, 0) if now.date().isoformat() in EARLY_CLOSE else dt.time(16, 0)
    mins_left = (dt.datetime.combine(now.date(), close) - now).total_seconds() / 60
    try:
        q = deskmod.parse_quotes((get or deskmod.yahoo_json)(deskmod.QUOTE % "SPY"))
        state = (q[0] if q else {}).get("marketState")
    except (net.NetError, ValueError):
        state = None
    clock_open = now.weekday() < 5 and dt.time(9, 30) <= now.time() < close
    is_open = (state == "REGULAR") if state else clock_open
    return is_open, mins_left


def cmd_desk(cfg, args, mins_left=None):
    book = engine.desk_book(cfg)
    now_utc = _now_utc(args) or dt.datetime.utcnow()
    now_ny = engine.ny_now(now_utc)
    fx = None
    try:
        fx = engine.Bars(cfg["cache_dir"], log=engine.log).get(engine.FX_EURUSD)[-1]["c"]
    except net.NetError:
        pass
    fx = fx or 1.0
    core = os.path.join(cfg["results_dir"], "latest.json")
    core_eq = 0.0
    if os.path.isfile(core):
        with open(core) as fh:
            j = json.load(fh)
        core_eq = float(j.get("equity") or 0) * (fx if j.get("currency") == "EUR" else 1.0)
    book.fund(fx)
    total = core_eq + book.equity_usd({})
    if mins_left is None:
        _, mins_left = market_state()
    rec = deskmod.run_round(book, now_ny, now_utc, mins_left, total, fx, log=engine.log)
    book.save()
    report.write_desk(cfg["results_dir"], book)
    print("desk %s (%s): opened %s, closed %s, blocked %d" % (
        rec["at"], rec["mode"], [o["symbol"] for o in rec["opened"]] or "none",
        [(c["symbol"], c["exit_reason"]) for c in rec["closed"]] or "none",
        len(rec["rejected"])))
    return 0


def cmd_run(cfg, args):
    ev, acct = engine.run(cfg, offline=args.offline, dry_run=args.dry_run,
                          now_utc=_now_utc(args))
    print("%s: %s, mode %s, %d orders%s" % (acct["broker"], report.money(acct["equity"],
                                                                         acct["currency"]),
                                            acct["mode"], len(acct["orders"]),
                                            " (dry run)" if args.dry_run else ""))
    for k, a in sorted(ev["alloc"].items(), key=lambda kv: -kv[1]):
        print("  %-24s %5.1f%%" % (k, 100 * a))
    print("report: %s" % os.path.join(cfg["results_dir"], "REPORT.md"))
    return 0


def cmd_backtest(cfg, args):
    ev = engine.evaluate(cfg, offline=args.offline, now_utc=_now_utc(args))
    print("%-24s %-6s %8s %7s %8s %8s %7s %6s" % ("strategy", "type", "CAGR", "Sharpe",
                                                   "maxDD", "last12m", "score", "share"))
    for r in sorted(ev["table"], key=lambda r: -(r["sharpe"] or 0)):
        print("%-24s %-6s %8s %7.2f %8s %8s %7s %5.0f%%" % (
            r["name"], r["kind"], report.pct(r["cagr"]), r["sharpe"], report.pct(r["max_dd"]),
            report.pct(r["last_1y"]), "%.2f" % r["score"] if r["score"] is not None else "-",
            100 * r["alloc"]))
    m = ev["meta"]
    print("\nallocator (walk-forward): CAGR %s, Sharpe %.2f, max DD %s, last 12m %s" % (
        report.pct(m["cagr"]), m["sharpe"], report.pct(m["max_dd"]), report.pct(m["last_1y"])))
    print("sources:", ev["source_counts"])
    if args.write:
        stub = {"broker": "backtest only", "currency": cfg["paper"]["currency"], "mode": "-",
                "why": "", "orders": [], "fills": [], "equity": None, "positions": {},
                "history": [], "trades": [], "fx": ev["fx"] or 1.0, "peak": None,
                "start_amount": None, "created": None, "cash_usd": 0}
        report.write(cfg["results_dir"], ev, stub)
    return 0


def _desk_met_recently(cfg, now, minutes=20):
    """True if the desk already met in this 30-minute slot (a late scheduled run and
    the price job's kick can both arrive; the desk must not trade the slot twice)."""
    rounds = engine.desk_book(cfg).s.get("rounds") or []
    if not rounds:
        return False
    try:
        last = dt.datetime.strptime(rounds[-1]["at"][:16], "%Y-%m-%d %H:%M")
    except (KeyError, ValueError):
        return False
    return dt.timedelta(0) <= now - last < dt.timedelta(minutes=minutes)


def cmd_tick(cfg, args):
    """Scheduler entry point. Safe to call every 30 minutes, any day. Each step runs on
    its own: a failure in the desk must not stop the rebalance or the live mark. Exits 1
    if any step failed (after the others ran), so the failure is still reported."""
    import traceback
    is_open, mins_left = market_state()
    now = engine.ny_now()
    ran, failed = [], []

    def step(name, fn):
        try:
            return fn()
        except Exception:   # noqa: BLE001 - log it, keep the other steps going
            traceback.print_exc()
            failed.append(name)
            return None

    if is_open:
        def _top_up():
            import time
            fx = live.quotes([engine.FX_EURUSD]).get(engine.FX_EURUSD)
            if not fx:
                raise net.NetError("no EUR/USD rate for the deposit")
            return engine.top_up(cfg, fx, now.strftime("%Y-%m-%d %H:%M"), int(time.time()))
        for acct, amt in step("deposit", _top_up) or []:
            ran.append("deposited %.2f into %s" % (amt, acct))
    if cfg["desk"].get("enabled") and cfg["broker"] == "paper" and is_open:
        if _desk_met_recently(cfg, now):
            ran.append("desk skipped (met under 20 min ago)")
        elif step("desk", lambda: cmd_desk(cfg, args, mins_left)) is not None:
            ran.append("desk")
    # the long-term rebalance: once a day, in the last 90 minutes of the session
    stamp = os.path.join(cfg["results_dir"], ".last-core-run")
    last = open(stamp).read().strip() if os.path.isfile(stamp) else ""
    first_ever = not os.path.isfile(os.path.join(cfg["results_dir"], "latest.json"))
    if last != now.date().isoformat() and is_open and (mins_left <= 90 or first_ever or args.force):
        if step("core", lambda: cmd_run(cfg, args)) is not None:
            os.makedirs(cfg["results_dir"], exist_ok=True)
            with open(stamp, "w") as fh:
                fh.write(now.date().isoformat())
            ran.append("core")
    if is_open and cfg["broker"] == "paper":
        book = engine.desk_book(cfg) if cfg["desk"].get("enabled") else None
        m = step("mark", lambda: live.mark(cfg, book, engine.ny_now().strftime("%Y-%m-%d %H:%M")))
        if m:
            ran.append("live mark %.2f" % m["total"])
    print("tick %s NY: market %s, %.0f min left, ran %s%s" % (
        now.strftime("%Y-%m-%d %H:%M"), "open" if is_open else "closed", mins_left,
        ran or "nothing", ", FAILED %s" % failed if failed else ""))
    return 1 if failed else 0


def cmd_mark(cfg, args):
    book = engine.desk_book(cfg) if cfg["desk"].get("enabled") else None
    m = live.mark(cfg, book, engine.ny_now(_now_utc(args)).strftime("%Y-%m-%d %H:%M"))
    print(m or "no paper account yet")
    return 0


def cmd_feed(cfg, args):
    """One point for the watch page. Reads --out (the previous feed) and rewrites it.
    Prints "open" or "closed" so the caller knows whether to keep looping."""
    out = args.out or os.path.join(cfg["results_dir"], "feed.json")
    prev = None
    if os.path.isfile(out):
        try:
            prev = json.load(open(out))
        except ValueError:
            prev = None
    is_open, _ = market_state()
    book = engine.desk_book(cfg) if cfg["desk"].get("enabled") else None
    f = live.feed(cfg, book, prev, market_open=is_open)
    if f is None:
        print("no paper account yet")
        return 1
    tmp = out + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(f, fh, separators=(",", ":"))
    os.replace(tmp, out)
    print("%s %.2f" % ("open" if is_open else "closed", f["total"]))
    return 0


def cmd_btc(cfg, args):
    """One round of the bitcoin demo + its report (live/btc/)."""
    from autotrader import btc
    out = os.path.join(cfg["results_dir"], "btc")
    bcfg = cfg.get("bitcoin") or {}
    acct = btc.BtcAccount(os.path.join(out, "account.json"),
                          float(bcfg.get("start_amount", 3000)), cfg["paper"]["currency"])
    now = _now_utc(args) or dt.datetime.utcnow()
    fx = live.quotes([engine.FX_EURUSD]).get(engine.FX_EURUSD)
    rec = btc.run_round(acct, now, fx=fx, manual_buy=float(bcfg.get("manual_buy", 0)))
    acct.save()
    bt = None
    try:
        d, c, _ = btc.daily_closes(rng="10y")   # "max" comes back monthly
        bt = btc.backtest(d, c)
    except (net.NetError, ValueError) as exc:
        print("btc backtest skipped: %s" % exc, file=sys.stderr)
    btc.write_report(out, acct, bt)
    print("btc %s: price %.0f, trend %.0f%%, news %s, target %.0f%%, %s, equity %.2f%s" % (
        rec["at"], rec["price"], 100 * rec["trend"], rec["news"], 100 * rec["target"],
        "traded" if rec["traded"] else "no trade", rec["equity"],
        " (%s)" % rec["note"] if rec["note"] else ""))
    return 0


def cmd_status(cfg, args):
    p = os.path.join(cfg["results_dir"], "REPORT.md")
    if not os.path.isfile(p):
        print("no results yet; run `auto.py run`")
        return 1
    print(open(p, encoding="utf-8").read())
    return 0


def cmd_resume(cfg, args):
    p = os.path.join(cfg["results_dir"], "paper-account.json")
    for f in (p, os.path.join(cfg["results_dir"], "alpaca-state.json")):
        if os.path.isfile(f):
            s = json.load(open(f))
            s["halted"] = False
            s["peak"] = None
            json.dump(s, open(f, "w"), indent=1)
    print("kill switch off; the peak resets on the next run")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["backtest", "run", "desk", "tick", "mark", "feed",
                                       "btc", "status", "resume"])
    ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write", action="store_true", help="backtest: also write REPORT.md")
    ap.add_argument("--force", action="store_true", help="tick: run the rebalance now")
    ap.add_argument("--out", help="feed: the JSON file to update")
    ap.add_argument("--now")
    args = ap.parse_args(argv)
    cfg = engine.load_config(args.config)
    try:
        return {"backtest": cmd_backtest, "run": cmd_run, "desk": cmd_desk, "tick": cmd_tick,
                "mark": cmd_mark, "feed": cmd_feed, "btc": cmd_btc, "status": cmd_status, "resume": cmd_resume}[args.cmd](cfg, args)
    except net.NetError as exc:
        print("trader-auto: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

"""Results: REPORT.md (renders on GitHub), latest.json and two SVG charts."""

import json
import os

from .backtest import equity

SYM = {"EUR": "€", "USD": "$", "GBP": "£"}


def pct(x, d=1):
    return "-" if x is None else ("%+.*f%%" % (d, 100 * x))


def money(x, ccy):
    return "-" if x is None else "%s%s" % (SYM.get(ccy, ccy + " "), "{:,.2f}".format(x))


def svg_lines(series, w=760, h=260, title=""):
    """series: [(label, color, [values])] sharing an x axis. Log-free, simple."""
    vals = [v for _, _, s in series for v in s if v is not None]
    if not vals or max(len(s) for _, _, s in series) < 2:
        return None
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-9:
        hi = lo + 1
    pad = 36
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" font-family="Helvetica,Arial,sans-serif" font-size="12">'
           % (w, h, w, h), '<rect width="100%" height="100%" fill="#000000"/>',
           '<text x="%d" y="18" font-weight="bold" fill="#ffffff">%s</text>' % (pad, title)]
    for k in range(5):
        y = pad + (h - 2 * pad) * k / 4
        v = hi - (hi - lo) * k / 4
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#2a2a2a"/>'
                   % (pad, w - 10, y, y))
        out.append('<text x="2" y="%.1f" fill="#aaaaaa">%s</text>' % (y + 4, "{:,.0f}".format(v)
                                                                   if hi > 50 else "%.2f" % v))
    lx = pad
    for label, color, s in series:
        n = len(s)
        pts = []
        for i, v in enumerate(s):
            if v is None:
                continue
            x = pad + (w - pad - 10) * i / max(1, n - 1)
            y = pad + (h - 2 * pad) * (hi - v) / (hi - lo)
            pts.append("%.1f,%.1f" % (x, y))
        out.append('<polyline fill="none" stroke="%s" stroke-width="2" points="%s"/>'
                   % (color, " ".join(pts)))
        out.append('<rect x="%d" y="%d" width="10" height="10" fill="%s"/>'
                   % (lx, h - 18, color))
        out.append('<text x="%d" y="%d" fill="#dddddd">%s</text>' % (lx + 14, h - 9, label))
        lx += 20 + 8 * len(label)
    out.append("</svg>")
    return "\n".join(out)


def desk_value(desk, fx):
    """Desk sleeve value in the account currency (open trades at their last mark)."""
    if desk is None:
        return None
    if desk.s.get("cash_usd") is None:
        return float(desk.s["start_amount"])
    h = desk.s.get("history") or []
    usd = h[-1]["equity_usd"] if h else desk.s["cash_usd"]
    if not desk.s["open"]:
        usd = desk.s["cash_usd"]
    return usd / (fx if desk.s["currency"] != "USD" else 1.0)


def desk_section(desk, ccy, fx):
    from .desk import stats
    L = ["## Day-trading desk (six seats, from the DESK Guide)", ""]
    if desk is None:
        return L + ["Off.", ""]
    v = desk_value(desk, fx)
    st = stats(desk.s["closed"])
    L.append("Sleeve started at %s, now **%s**. Rounds held: %d (last: %s, mode %s)." % (
        money(desk.s["start_amount"], ccy), money(v, ccy), len(desk.s["rounds"]),
        desk.s["rounds"][-1]["at"] if desk.s["rounds"] else "none",
        desk.s["rounds"][-1]["mode"] if desk.s["rounds"] else "-"))
    L.append("")
    if st["trades"]:
        L.append("Closed trades **%d**, win rate **%.0f%%**, average win $%.2f, average loss "
                 "$%.2f, expectancy **$%.2f** a trade, worst losing streak %d, total P&L $%.2f."
                 % (st["trades"], 100 * st["win_rate"], st["avg_win"], st["avg_loss"],
                    st["expectancy"], st["worst_losing_streak"], st["total_pnl"]))
    else:
        L.append("No closed trades yet. Most rounds should end with no trade.")
    bar = st["trades"] >= 50 and st.get("expectancy", 0) > 0
    L.append("")
    L.append("Real-money bar (50+ trades, positive expectancy, beats SPY): **%s**."
             % ("met on trades and expectancy; check SPY" if bar else "not met"))
    if desk.s["open"]:
        L.append("")
        L.append("| open | invested USD | entry | stop | target | why |\n|---|---:|---:|---:|---:|---|")
        for t in desk.s["open"]:
            L.append("| %s | %.2f | %.2f | %.2f | %.2f | %s |" % (
                t["symbol"], t["usd"], t["entry_fill"], t["stop"], t["target"], t["reason"]))
    if desk.s["closed"]:
        L.append("")
        L.append("| closed | P&L USD | R | exit | when |\n|---|---:|---:|---|---|")
        for t in desk.s["closed"][-15:][::-1]:
            L.append("| %s | %+.2f | %+.2f | %s | %s |" % (
                t["symbol"], t["pnl_usd"], t["r_multiple"], t["exit_reason"], t["closed"]))
    L.append("")
    L.append("Full meeting transcripts: [DESK.md](DESK.md).")
    L.append("")
    return L


def write_desk(results_dir, desk):
    """DESK.md: the last 20 meetings, seat by seat."""
    L = ["# Desk meetings", "", "Newest first. Paper money, not financial advice.", ""]
    for r in desk.s["rounds"][-20:][::-1]:
        L.append("## %s (%s)" % (r["at"], r["mode"]))
        L.append("")
        for seat, text in r.get("chat", []):
            L.append("**%s**" % seat)
            L.append("")
            L.append("```")
            L.append(text)
            L.append("```")
        if r.get("opened"):
            L.append("Opened: %s" % ", ".join(r["opened"]))
        if r.get("closed"):
            L.append("Closed: %s" % ", ".join("%s %s %+.2f" % tuple(c) for c in r["closed"]))
        if r.get("rejected"):
            L.append("Blocked by the code rules: %s" % "; ".join(
                "%s (%s)" % (x["symbol"], x["why"]) for x in r["rejected"]))
        L.append("")
    os.makedirs(results_dir, exist_ok=True)
    with open(os.path.join(results_dir, "DESK.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def write(results_dir, ev, acct, desk=None):
    os.makedirs(results_dir, exist_ok=True)
    ccy = acct.get("currency", "USD")
    panel, rep_i = ev["panel"], ev["rep_i"]
    table = sorted(ev["table"], key=lambda r: -(r["sharpe"] or 0))
    L = []
    L.append("# trader-auto results")
    L.append("")
    L.append("Updated %s New York time. Broker: **%s**. Paper money, not financial advice. "
             "Live value every 30 minutes: [LIVE.md](LIVE.md)." % (ev["now_ny"], acct["broker"]))
    L.append("")
    start = acct.get("start_amount")
    hist = acct.get("history") or []
    eq = acct.get("equity")
    dv = desk_value(desk, acct.get("fx") or 1.0)
    if start and dv is not None:
        tot0 = start + desk.s["start_amount"]
        tot1 = (eq or 0) + dv
        L.append("**Total: %s from %s (%s)**: long-term strategies %s + day-trading desk %s."
                 % (money(tot1, ccy), money(tot0, ccy), pct(tot1 / tot0 - 1, 2),
                    money(eq, ccy), money(dv, ccy)))
        L.append("")
    L.append("## The account (long-term strategies)")
    L.append("")
    if start:
        L.append("| | |\n|---|---|")
        L.append("| Started | %s on %s |" % (money(start, ccy), (acct.get("created") or "")[:10]))
        L.append("| Value now | **%s** |" % money(eq, ccy))
        L.append("| Return | **%s** |" % pct(eq / start - 1 if eq else None, 2))
        spy = _spy_since(panel, ev["live_prices"], (acct.get("created") or "")[:10])
        if spy is not None:
            L.append("| S&P 500 (SPY) over the same days | %s |" % pct(spy, 2))
        L.append("| Peak | %s |" % money(acct.get("peak"), ccy))
        L.append("| Days running | %d |" % len(hist))
    else:
        L.append("Equity: **%s**" % money(eq, ccy))
    L.append("")
    L.append("Risk mode today: **%s**%s" % (acct["mode"], (" (%s)" % acct["why"]) if acct["why"]
                                           else ""))
    L.append("")
    if os.path.exists(os.path.join(results_dir, "account.svg")) or len(hist) >= 2:
        L.append("![account](account.svg)")
        L.append("")
    L.append("## Holdings")
    L.append("")
    pos = acct.get("positions") or {}
    tot = (eq or 0) * (acct.get("fx") or 1.0)
    if pos:
        L.append("| symbol | value (USD) | weight |\n|---|---:|---:|")
        for s, p in sorted(pos.items(), key=lambda kv: -kv[1]["usd"]):
            L.append("| %s | %s | %.1f%% |" % (s, "{:,.2f}".format(p["usd"]),
                                               100 * p["usd"] / tot if tot else 0))
        L.append("| cash | %s | %.1f%% |" % ("{:,.2f}".format(acct.get("cash_usd") or 0),
                                             100 * (acct.get("cash_usd") or 0) / tot if tot else 0))
    else:
        L.append("All cash.")
    L.append("")
    fills = acct.get("fills") or []
    L.append("## Trades this run (%d)" % len(fills))
    L.append("")
    if fills:
        L.append("| side | symbol | USD | price |\n|---|---|---:|---:|")
        for f in fills:
            L.append("| %s | %s | %s | %s |" % (f["side"], f["sym"],
                                               "{:,.2f}".format(f.get("usd", 0) or 0),
                                               f.get("price", f.get("status", ""))))
    else:
        L.append("None.")
    L.append("")
    if desk is not None:
        L.extend(desk_section(desk, ccy, acct.get("fx") or 1.0))
    L.append("## Where the money goes (allocator)")
    L.append("")
    L.append("Each strategy is scored on its own last 6 and 12 months (Sharpe ratio, after "
             "costs). The best 4 above 0.25 get capital in proportion to their score, max 40% "
             "each. Re-decided every week.")
    L.append("")
    if ev["alloc"]:
        L.append("| strategy | share | score | holds |\n|---|---:|---:|---|")
        for k, a in sorted(ev["alloc"].items(), key=lambda kv: -kv[1]):
            row = next(r for r in table if r["name"] == k)
            hold = ", ".join("%s %.0f%%" % (s, 100 * w) for s, w in
                             sorted(row["holdings"].items(), key=lambda kv: -kv[1])[:6])
            L.append("| %s | %.0f%% | %s | %s |" % (k, 100 * a, "%.2f" % row["score"]
                                                    if row["score"] is not None else "new",
                                                    hold or "cash"))
    else:
        L.append("Nothing qualifies right now, so the account sits in cash.")
    if ev["risk_notes"]:
        L.append("")
        L.append("Risk limits applied: " + "; ".join(ev["risk_notes"]) + ".")
    L.append("")
    m = ev["meta"]
    L.append("## Backtest since %s (walk-forward, after costs)" % panel.dates[rep_i])
    L.append("")
    L.append("The allocator itself, run day by day on past data only: CAGR **%s**, Sharpe "
             "**%.2f**, max drawdown **%s**, last 12 months **%s**."
             % (pct(m["cagr"]), m["sharpe"], pct(m["max_dd"]), pct(m["last_1y"])))
    L.append("")
    L.append("![backtest](backtest.svg)")
    L.append("")
    L.append("| strategy | type | CAGR | Sharpe | max DD | last 12m | score now | share |\n"
             "|---|---|---:|---:|---:|---:|---:|---:|")
    for r in table:
        L.append("| %s | %s | %s | %.2f | %s | %s | %s | %.0f%% |"
                 % (r["name"], r["kind"], pct(r["cagr"]), r["sharpe"], pct(r["max_dd"]),
                    pct(r["last_1y"]), "%.2f" % r["score"] if r["score"] is not None else "-",
                    100 * r["alloc"]))
    L.append("")
    L.append("Copy-trading sources this run (events found): " + ", ".join(
        "%s %d" % kv for kv in sorted(ev["source_counts"].items())) + ".")
    if ev["missing"]:
        L.append("")
        L.append("No price data for: %s." % ", ".join(ev["missing"][:40]))
    L.append("")
    L.append("## What each strategy does")
    L.append("")
    for r in sorted(table, key=lambda r: r["name"]):
        L.append("- **%s**: %s" % (r["name"], r["description"]))
    L.append("")
    L.append("Backtests are hypothetical. Copy-trading uses disclosure dates, which arrive days "
             "to weeks after the original trade. Past results do not predict future results.")
    with open(os.path.join(results_dir, "REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

    if len(hist) >= 2:
        svg = svg_lines([("account (%s)" % ccy, "#3d9bff", [h["equity"] for h in hist])],
                        title="Paper account value")
        if svg:
            _save(os.path.join(results_dir, "account.svg"), svg)
    meta_eq = equity(ev["meta_returns"][rep_i:], 100.0)
    spy_r = ev["results"]["benchmark_spy"]["run"]["returns"][rep_i:]
    step = max(1, len(meta_eq) // 400)
    svg = svg_lines([("allocator", "#3d9bff", meta_eq[::step]),
                     ("S&P 500", "#8a8a8a", equity(spy_r, 100.0)[::step])],
                    title="Backtest: 100 invested on %s" % panel.dates[rep_i])
    if svg:
        _save(os.path.join(results_dir, "backtest.svg"), svg)

    latest = {"updated_ny": ev["now_ny"], "broker": acct["broker"], "currency": ccy,
              "equity": eq, "start_amount": start, "mode": acct["mode"], "why": acct["why"],
              "allocation": ev["alloc"], "book": ev["book"],
              "positions": pos, "fills": fills, "meta_backtest": m,
              "strategies": [{k: v for k, v in r.items() if k != "description"} for r in table],
              "sources": ev["source_counts"], "history": hist[-400:]}
    with open(os.path.join(results_dir, "latest.json"), "w", encoding="utf-8") as fh:
        json.dump(latest, fh, indent=1, default=str)


def _save(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _spy_since(panel, live, day):
    if not day:
        return None
    col = panel.close.get("SPY") or []
    for d, c in zip(panel.dates, col):
        if d >= day and c:
            return live.get("SPY", col[-1]) / c - 1
    return None

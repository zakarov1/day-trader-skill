"""Live marks: every tick, price what the paper accounts hold right now and
redraw LIVE.md + live.svg (total value since the start, current holdings).
Dark charts (black background)."""

import os
import urllib.parse

from . import net
from .brokers import PaperBroker
from .data import FX_EURUSD
from .report import SYM


def quotes(symbols, get=None):
    """{symbol: price} from Yahoo's quote endpoint, 40 symbols per request."""
    from .desk import QUOTE, parse_quotes, yahoo_json
    get = get or yahoo_json
    out = {}
    syms = sorted(set(symbols))
    for k in range(0, len(syms), 40):
        part = ",".join(urllib.parse.quote(s) for s in syms[k:k + 40])
        try:
            for q in parse_quotes(get(QUOTE % part)):
                if q.get("symbol") and q.get("regularMarketPrice"):
                    out[q["symbol"]] = float(q["regularMarketPrice"])
        except (net.NetError, ValueError):
            continue
    return out


def mark(cfg, desk, when, get=None, prices=None):
    """Append one mark {at, core, desk, total} to the paper account; returns it."""
    path = os.path.join(cfg["results_dir"], "paper-account.json")
    if not os.path.isfile(path):
        return None
    p = PaperBroker(path)
    held = list(p.positions()) + [t["symbol"] for t in desk.s["open"]] if desk else list(
        p.positions())
    px = dict(prices) if prices is not None else quotes(held + [FX_EURUSD], get)
    fx = px.get(FX_EURUSD) or (p.s["history"][-1]["fx"] if p.s["history"] else 1.0)
    rate = 1.0 if p.s["currency"] == "USD" else fx
    last_px = p.s.get("last_prices", {})
    for s in p.positions():
        if s not in px and s in last_px:
            px[s] = last_px[s]
    p.s["last_prices"] = {s: px[s] for s in p.positions() if s in px}
    core = p.equity_usd(px) / rate
    dv = 0.0
    if desk is not None and desk.s.get("cash_usd") is not None:
        dv = sum(t["qty"] * px.get(t["symbol"], t["entry_fill"]) for t in desk.s["open"])
        dv = (dv + desk.s["cash_usd"]) / rate
    elif desk is not None:
        dv = float(desk.s["start_amount"])
    m = {"at": when, "core": round(core, 2), "desk": round(dv, 2), "total": round(core + dv, 2)}
    marks = p.s.setdefault("marks", [])
    if not marks and p.s.get("created"):
        d0 = float(desk.s["start_amount"]) if desk is not None else 0.0
        marks.append({"at": p.s["created"], "core": p.s["start_amount"], "desk": d0,
                      "total": p.s["start_amount"] + d0})
    if marks and marks[-1]["at"] == when:
        marks[-1] = m
    else:
        marks.append(m)
    p.s["marks"] = marks[-5000:]
    p.save()
    write_live(cfg["results_dir"], p, desk, px, rate)
    return m


def deposits(p, desk=None):
    """[(unix ts, 'YYYY-MM-DD HH:MM', amount)] of money added after the start."""
    out = []
    for book in (p, desk):
        if book is None:
            continue
        for d in book.s.get("deposits", []):
            out.append((d.get("ts") or _ny_epoch(d["at"]), d["at"], d["amount"]))
    return sorted(out)


def _merged(deps):
    """[[ts, amount]] with deposits made in the same run added together."""
    out = []
    for t, _, a in deps:
        if out and abs(out[-1][0] - t) < 120:
            out[-1][1] = round(out[-1][1] + a, 2)
        else:
            out.append([t, a])
    return out


def invested_at(start_now, deps, ts=None, at=None):
    """Money put in as of a moment (by unix ts, or by NY 'at' string)."""
    later = sum(a for t, s, a in deps if (t > ts if ts is not None else s > at))
    return start_now - later


def svg_live(marks, start, ccy, w=820, h=300, deps=()):
    vals = [m["total"] for m in marks]
    if not vals:
        return None
    inv = [invested_at(start, deps, at=m["at"]) for m in marks]
    lo, hi = min(vals + inv), max(vals + inv)
    span = max(hi - lo, start * 0.002)
    lo, hi = lo - span * 0.1, hi + span * 0.1
    pad_l, pad_t, pad_b = 70, 40, 40
    W, H = w - pad_l - 20, h - pad_t - pad_b
    sym = SYM.get(ccy, ccy + " ")

    def xy(i, v):
        x = pad_l + (W * i / max(1, len(vals) - 1) if len(vals) > 1 else W)
        return x, pad_t + H * (hi - v) / (hi - lo)

    last = vals[-1]
    color = "#2ecc71" if last >= start else "#ff5c5c"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
           'font-family="Helvetica,Arial,sans-serif" font-size="12">' % (w, h, w, h),
           '<rect width="100%" height="100%" fill="#000000"/>',
           '<text x="%d" y="24" font-size="16" font-weight="bold" fill="#ffffff">Live demo: '
           '%s%s (%+.2f%%)</text>' % (pad_l, sym, "{:,.2f}".format(last),
                                      100 * (last / start - 1))]
    for k in range(5):
        v = hi - (hi - lo) * k / 4
        y = pad_t + H * k / 4
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#222222"/>'
                   % (pad_l, w - 20, y, y))
        out.append('<text x="6" y="%.1f" fill="#aaaaaa">%s%s</text>' % (y + 4, sym,
                                                                        "{:,.2f}".format(v)))
    # money put in (a step up on each deposit), dashed: the gap to the line is profit
    ipts = " ".join("%.1f,%.1f" % xy(i, v) for i, v in enumerate(inv))
    if len(inv) == 1:
        ipts = "%d,%.1f %d,%.1f" % (pad_l, xy(0, inv[0])[1], w - 20, xy(0, inv[0])[1])
    out.append('<polyline fill="none" stroke="#555555" stroke-dasharray="4 4" '
               'points="%s"/>' % ipts)
    pts = " ".join("%.1f,%.1f" % xy(i, v) for i, v in enumerate(vals))
    out.append('<polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>' % (color, pts))
    x, y = xy(len(vals) - 1, last)
    out.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (x, y, color))
    out.append('<text x="%d" y="%d" fill="#888888">%s</text>' % (pad_l, h - 14, marks[0]["at"]))
    out.append('<text x="%d" y="%d" fill="#888888" text-anchor="end">%s</text>'
               % (w - 20, h - 14, marks[-1]["at"]))
    out.append("</svg>")
    return "\n".join(out)


def holdings(p, desk, px, rate):
    """Rows {s, v, paid, pnl, desk} for every position, biggest first (values in the
    account currency; pnl in % against what was paid)."""
    cost = {}
    for t in p.s.get("trades", []):
        c = cost.setdefault(t["sym"], [0.0, 0.0])
        if t["side"] == "buy":
            c[0] += t["qty"]
            c[1] += t["usd"]
        elif c[0] > 0:
            frac = min(1.0, t["qty"] / c[0])
            c[1] *= 1 - frac
            c[0] -= t["qty"]
    rows = []
    for s, q in p.positions().items():
        rows.append((q * px.get(s, 0.0) / rate, s, cost.get(s, [0, 0])[1] / rate, False))
    if desk is not None:
        for t in desk.s["open"]:
            rows.append((t["qty"] * px.get(t["symbol"], t["entry_fill"]) / rate, t["symbol"],
                         t["usd"] / rate, True))
    return [{"s": s, "v": round(v, 2), "paid": round(paid, 2), "desk": d,
             "pnl": round(100 * (v / paid - 1), 2) if paid else None}
            for v, s, paid, d in sorted(rows, reverse=True)]


def _ny_epoch(at):
    """'YYYY-MM-DD HH:MM' New York time -> unix seconds."""
    import datetime as dt
    from .engine import ny_now
    ny = dt.datetime.strptime(at[:16], "%Y-%m-%d %H:%M")
    for off in (5, 4):
        utc = ny + dt.timedelta(hours=off)
        if ny_now(utc) == ny:
            return int((utc - dt.datetime(1970, 1, 1)).total_seconds())
    return int((ny + dt.timedelta(hours=5) - dt.datetime(1970, 1, 1)).total_seconds())


def feed(cfg, desk, prev=None, now=None, market_open=True, get=None, prices=None):
    """The data behind the watch page: value now, a point per call (one a minute in
    market hours), holdings, recent trades and desk calls. Reads the accounts and
    never writes them, so it can run beside the trading job."""
    import time
    path = os.path.join(cfg["results_dir"], "paper-account.json")
    if not os.path.isfile(path):
        return None
    now = int(now or time.time())
    p = PaperBroker(path)
    held = list(p.positions()) + ([t["symbol"] for t in desk.s["open"]] if desk else [])
    px = dict(prices) if prices is not None else quotes(held + [FX_EURUSD], get)
    last_px = p.s.get("last_prices", {})
    stale = [s for s in held if s not in px]
    for s in stale:
        if s in last_px:
            px[s] = last_px[s]
    fx = px.get(FX_EURUSD) or (p.s["history"][-1]["fx"] if p.s["history"] else 1.0)
    rate = 1.0 if p.s["currency"] == "USD" else fx
    core = p.equity_usd(px) / rate
    dv = float(desk.s["start_amount"]) if desk is not None else 0.0
    if desk is not None and desk.s.get("cash_usd") is not None:
        dv = desk.equity_usd(px) / rate
    total = round(core + dv, 2)
    start = p.s["start_amount"] + (desk.s["start_amount"] if desk is not None else 0)
    pts = [list(x) for x in (prev or {}).get("points", [])]
    if not pts:
        pts = [[_ny_epoch(m["at"]), m["total"]] for m in p.s.get("marks", [])]
    if market_open or not pts:
        if pts and now - pts[-1][0] < 20:
            pts[-1] = [now, total]
        else:
            pts.append([now, total])
    pts = [x for x in pts if x[0] > now - 14 * 86400][-6000:]
    trades = [{"t": _ny_epoch(t["at"]), "side": t["side"], "s": t["sym"],
               "v": round(t["usd"] / rate, 2), "who": "long-term"}
              for t in p.s.get("trades", [])]
    if desk is not None:
        for t in desk.s.get("closed", []) + desk.s["open"]:
            if t.get("opened"):
                trades.append({"t": _ny_epoch(t["opened"]), "side": "buy", "s": t["symbol"],
                               "v": round(t["usd"] / rate, 2), "who": "desk"})
            if t.get("closed"):
                trades.append({"t": _ny_epoch(t["closed"]), "side": "sell", "s": t["symbol"],
                               "v": round((t["usd"] + t.get("pnl_usd", 0)) / rate, 2),
                               "who": "desk",
                               "why": t.get("exit_reason")})
    trades.sort(key=lambda t: -t["t"])
    calls = []
    if desk is not None and desk.s.get("rounds"):
        r = desk.s["rounds"][-1]
        calls = [{"t": _ny_epoch(r["at"]), "seat": seat, "text": text[:600]}
                 for seat, text in r.get("chat", [])]
    return {"updated": now, "market_open": bool(market_open), "ccy": p.s["currency"],
            "start": start, "total": total, "core": round(core, 2), "desk": round(dv, 2),
            "cash": round(p.s["cash_usd"] / rate + ((desk.s.get("cash_usd") or 0) / rate
                                                   if desk is not None else 0), 2),
            "halted": bool(p.s.get("halted")), "stale": sorted(stale),
            "deposits": _merged(deposits(p, desk)),
            "points": pts, "holdings": holdings(p, desk, px, rate), "trades": trades[:40],
            "desk_calls": calls}


def write_live(results_dir, p, desk, px, rate):
    ccy = p.s["currency"]
    sym = SYM.get(ccy, ccy + " ")
    marks = p.s.get("marks", [])
    start = p.s["start_amount"] + (desk.s["start_amount"] if desk is not None else 0)
    deps = deposits(p, desk)
    svg = svg_live(marks, start, ccy, deps=deps)
    if svg:
        with open(os.path.join(results_dir, "live.svg"), "w", encoding="utf-8") as fh:
            fh.write(svg)
    m = marks[-1] if marks else None
    L = ["# Live demo account", ""]
    if deps:
        L.append("Money added: %s. Added money is not profit: the start amount rose with it."
                 % ", ".join("%s%s on %s" % (sym, "{:,.0f}".format(a), at[:10])
                             for _, at, a in deps))
        L.append("")
    if m:
        L.append("**%s%s** at %s New York time (money put in %s%s: **%+.2f%%**). Long-term "
                 "strategies %s%s, day-trading desk %s%s. Updated every 30 minutes in market "
                 "hours." % (sym, "{:,.2f}".format(m["total"]), m["at"], sym,
                             "{:,.2f}".format(start), 100 * (m["total"] / start - 1), sym,
                             "{:,.2f}".format(m["core"]), sym, "{:,.2f}".format(m["desk"])))
    L += ["", "![live](live.svg)", "", "## What it holds right now", "",
          "| symbol | value (%s) | bought for | P&L |" % ccy, "|---|---:|---:|---:|"]
    for r in holdings(p, desk, px, rate):
        L.append("| %s | %s%s | %s%s | %s |" % (r["s"] + (" (desk)" if r["desk"] else ""), sym,
                                               "{:,.2f}".format(r["v"]), sym,
                                               "{:,.2f}".format(r["paid"]),
                                               "%+.1f%%" % r["pnl"] if r["pnl"] is not None
                                               else "-"))
    cash = p.s["cash_usd"] / rate + ((desk.s["cash_usd"] or 0) / rate if desk is not None and
                                     desk.s.get("cash_usd") is not None else 0)
    L.append("| cash | %s%s | | |" % (sym, "{:,.2f}".format(cash)))
    L += ["", "Watch it live (updates every minute in market hours): "
          "https://raw.githack.com/zakarov1/day-trader-skill/main/trader-auto/watch/index.html",
          "", "Full report: [REPORT.md](REPORT.md). Paper money, not financial advice."]
    with open(os.path.join(results_dir, "LIVE.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

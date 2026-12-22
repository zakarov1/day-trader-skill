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


def svg_live(marks, start, ccy, w=820, h=300):
    vals = [m["total"] for m in marks]
    if not vals:
        return None
    lo, hi = min(vals + [start]), max(vals + [start])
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
    _, ys = xy(0, start)
    out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#555555" '
               'stroke-dasharray="4 4"/>' % (pad_l, w - 20, ys, ys))
    pts = " ".join("%.1f,%.1f" % xy(i, v) for i, v in enumerate(vals))
    out.append('<polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>' % (color, pts))
    x, y = xy(len(vals) - 1, last)
    out.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (x, y, color))
    out.append('<text x="%d" y="%d" fill="#888888">%s</text>' % (pad_l, h - 14, marks[0]["at"]))
    out.append('<text x="%d" y="%d" fill="#888888" text-anchor="end">%s</text>'
               % (w - 20, h - 14, marks[-1]["at"]))
    out.append("</svg>")
    return "\n".join(out)


def write_live(results_dir, p, desk, px, rate):
    ccy = p.s["currency"]
    sym = SYM.get(ccy, ccy + " ")
    marks = p.s.get("marks", [])
    start = p.s["start_amount"] + (desk.s["start_amount"] if desk is not None else 0)
    svg = svg_live(marks, start, ccy)
    if svg:
        with open(os.path.join(results_dir, "live.svg"), "w", encoding="utf-8") as fh:
            fh.write(svg)
    m = marks[-1] if marks else None
    L = ["# Live demo account", ""]
    if m:
        L.append("**%s%s** at %s New York time (started at %s%s: **%+.2f%%**). Long-term "
                 "strategies %s%s, day-trading desk %s%s. Updated every 30 minutes in market "
                 "hours." % (sym, "{:,.2f}".format(m["total"]), m["at"], sym,
                             "{:,.2f}".format(start), 100 * (m["total"] / start - 1), sym,
                             "{:,.2f}".format(m["core"]), sym, "{:,.2f}".format(m["desk"])))
    L += ["", "![live](live.svg)", "", "## What it holds right now", "",
          "| symbol | value (%s) | bought for | P&L |" % ccy, "|---|---:|---:|---:|"]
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
        val = q * px.get(s, 0.0) / rate
        paid = cost.get(s, [0, 0])[1] / rate
        rows.append((val, s, paid))
    if desk is not None:
        for t in desk.s["open"]:
            val = t["qty"] * px.get(t["symbol"], t["entry_fill"]) / rate
            rows.append((val, t["symbol"] + " (desk)", t["usd"] / rate))
    for val, s, paid in sorted(rows, reverse=True):
        L.append("| %s | %s%s | %s%s | %s |" % (s, sym, "{:,.2f}".format(val), sym,
                                               "{:,.2f}".format(paid),
                                               "%+.1f%%" % (100 * (val / paid - 1)) if paid
                                               else "-"))
    cash = p.s["cash_usd"] / rate + ((desk.s["cash_usd"] or 0) / rate if desk is not None and
                                     desk.s.get("cash_usd") is not None else 0)
    L.append("| cash | %s%s | | |" % (sym, "{:,.2f}".format(cash)))
    L += ["", "Full report: [REPORT.md](REPORT.md). Paper money, not financial advice."]
    with open(os.path.join(results_dir, "LIVE.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

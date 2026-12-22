"""Hard risk limits, applied in code to every target book before any order.

- long only, gross exposure <= max_gross
- no single asset above max_weight
- all crypto together <= max_crypto
- drawdown kill switch: equity more than max_drawdown below its peak ->
  sell everything and halt until `auto.py resume`
- daily loss brake: equity down more than daily_loss_brake since the last
  run -> no new buying today (selling and trimming still allowed)
- dust: weights under min_weight are dropped
"""

from .data import is_crypto

DEFAULTS = {"max_gross": 1.0, "max_weight": 0.20, "max_crypto": 0.30, "max_drawdown": 0.25,
            "daily_loss_brake": 0.05, "min_weight": 0.005}


def limit_book(book, cfg=None):
    cfg = dict(DEFAULTS, **(cfg or {}))
    notes = []
    b = {s: min(w, cfg["max_weight"]) for s, w in book.items() if w > 0}
    if any(book[s] > cfg["max_weight"] + 1e-9 for s in book):
        notes.append("capped single positions at %.0f%%" % (100 * cfg["max_weight"]))
    c = sum(w for s, w in b.items() if is_crypto(s))
    if c > cfg["max_crypto"]:
        k = cfg["max_crypto"] / c
        b = {s: (w * k if is_crypto(s) else w) for s, w in b.items()}
        notes.append("scaled crypto from %.0f%% to %.0f%%" % (100 * c, 100 * cfg["max_crypto"]))
    g = sum(b.values())
    if g > cfg["max_gross"]:
        b = {s: w * cfg["max_gross"] / g for s, w in b.items()}
        notes.append("scaled gross from %.0f%% to %.0f%%" % (100 * g, 100 * cfg["max_gross"]))
    b = {s: w for s, w in b.items() if w >= cfg["min_weight"]}
    return b, notes


def guards(equity, peak, last_equity, halted, cfg=None):
    """-> (mode, reason). mode: 'normal' | 'no_buys' | 'liquidate' | 'halted'."""
    cfg = dict(DEFAULTS, **(cfg or {}))
    if halted:
        return "halted", "kill switch is on; run `auto.py resume` to trade again"
    if peak and equity < peak * (1 - cfg["max_drawdown"]):
        return "liquidate", ("equity %.2f is %.1f%% below its peak %.2f (limit %.0f%%)"
                             % (equity, 100 * (1 - equity / peak), peak,
                                100 * cfg["max_drawdown"]))
    if last_equity and equity < last_equity * (1 - cfg["daily_loss_brake"]):
        return "no_buys", ("down %.1f%% since the last run (brake %.0f%%)"
                           % (100 * (1 - equity / last_equity), 100 * cfg["daily_loss_brake"]))
    return "normal", ""

"""The meta-strategy: decide how much capital each strategy gets.

Every `every` trading days, score each strategy by its own trailing
risk-adjusted return (blend of 6- and 12-month Sharpe ratio, net of costs).
Strategies scoring above `min_score` compete; the best `top_k` get capital in
proportion to their score, each capped at `cap`. If nothing qualifies, the
money sits in cash. A strategy with no backtestable history (forward-only
sources such as ARK's daily files) gets a small probation slice until it has
`probation_days` of its own record.

The allocator only ever looks at returns up to the day it decides, so its
own backtest is walk-forward and honest.

Optional `target_gross` (e.g. 0.95): strategies often hold part of their slice
in cash. When the combined book is invested less than this, every position is
scaled up (at most `max_scale` times) so idle cash goes to work, and the
backtest applies the same scaling day by day. The hard limits in risk.py still
cap single positions and keep gross exposure at or below 100% (no leverage).
"""

from .backtest import trailing_sharpe

DEFAULTS = {"every": 5, "top_k": 4, "cap": 0.40, "min_score": 0.25, "short": 126,
            "long": 252, "probation": 0.05, "probation_days": 63, "realloc_cost": 0.0010,
            "exclude": ["benchmark_spy", "bitcoin_hold", "bitcoin_trend"], "fixed": {},
            "target_gross": None, "max_scale": 1.5}


def scale_factor(gross, cfg):
    """How much to scale a book that is `gross` invested (1.0 = no change)."""
    tg = cfg.get("target_gross")
    if not tg or gross <= 1e-9 or gross >= tg:
        return 1.0
    return min(cfg.get("max_scale", 1.5), tg / gross)


def scores(returns, t, cfg):
    out = {}
    for name, r in returns.items():
        a = trailing_sharpe(r, t, cfg["short"])
        b = trailing_sharpe(r, t, cfg["long"])
        if a is None and b is None:
            out[name] = None
        else:
            out[name] = 0.5 * (a if a is not None else b) + 0.5 * (b if b is not None else a)
    return out


def allocate(returns, t, cfg=None, forward_only=()):
    cfg = dict(DEFAULTS, **(cfg or {}))
    sc = scores(returns, t, cfg)
    alloc = {}
    # fixed sleeves (e.g. {"bitcoin_trend": 0.15}) always get their share, whatever
    # their score; the rest is shared out as usual
    for name, w in (cfg.get("fixed") or {}).items():
        if name in returns and w > 0:
            alloc[name] = float(w)
    for name in forward_only:
        r = returns.get(name, [])
        live_days = sum(1 for x in r[:t + 1] if x != 0.0)
        if (live_days < cfg["probation_days"] and name not in cfg["exclude"]
                and name not in alloc):
            alloc[name] = cfg["probation"]
    pool = sorted(((s, n) for n, s in sc.items()
                   if s is not None and s > cfg["min_score"] and n not in alloc
                   and n not in cfg["exclude"]), reverse=True)[:cfg["top_k"]]
    room = 1.0 - sum(alloc.values())
    tot = sum(s for s, _ in pool) or 1.0
    for s, n in pool:
        alloc[n] = min(cfg["cap"], room * s / tot)
    return alloc, sc


def meta_backtest(returns, n_days, cfg=None, forward_only=(), gross=None):
    """Walk-forward meta portfolio. Returns (daily returns, allocation history).
    gross: {strategy: [invested fraction per day]}, needed for target_gross."""
    cfg = dict(DEFAULTS, **(cfg or {}))
    out = [0.0] * n_days
    hist = []
    cur, pending = {}, None
    for t in range(n_days):
        r = sum(w * returns[n][t] for n, w in cur.items())
        if cfg.get("target_gross") and gross and cur:
            r *= scale_factor(sum(w * gross[n][t] for n, w in cur.items() if n in gross), cfg)
        if pending is not None:  # decided yesterday, money moves at today's close
            moved = sum(abs(pending.get(k, 0.0) - cur.get(k, 0.0))
                        for k in set(pending) | set(cur))
            r -= moved * cfg["realloc_cost"]
            if pending != cur:
                hist.append((t, dict(pending)))
            cur, pending = pending, None
        if t % cfg["every"] == 0:
            pending, _ = allocate(returns, t, cfg, forward_only)
        out[t] = r
    return out, hist


def combine(alloc, targets, cfg=None):
    """Strategy allocations x each strategy's target weights -> one book."""
    cfg = dict(DEFAULTS, **(cfg or {}))
    book = {}
    for name, a in alloc.items():
        for sym, w in (targets.get(name) or {}).items():
            book[sym] = book.get(sym, 0.0) + a * w
    k = scale_factor(sum(book.values()), cfg)
    return {s: w * k for s, w in book.items()}

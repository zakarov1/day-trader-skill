"""Walk-forward backtester and performance metrics.

Timing (deliberately conservative): a strategy decides at the close of day i
using data up to day i. The trade fills at the close of day i+1, paying
costs, and the position earns returns from day i+2. The live run decides on
the last finished day and trades during the next session, so live fills come
no later than the backtest assumes.

Costs per unit of turnover (one side): equities/ETFs 5 bps + 5 bps slippage;
crypto 25 bps fee (Alpaca's top taker tier) + 15 bps slippage.
"""

import math

from .data import is_crypto

COST_EQ = 0.0010
COST_CRYPTO = 0.0040


def cost_of(sym):
    return COST_CRYPTO if is_crypto(sym) else COST_EQ


def run(strategy, panel, start_i=0):
    """Step a fresh strategy through every day. Returns
    {"returns": [...per day...], "weights": [dict per day], "turnover": [...]}
    where returns[t] is the strategy's net return on day t."""
    strategy.reset()
    n = len(panel)
    rets = [0.0] * n
    weights = [{}] * n
    turnover = [0.0] * n
    decided = {}   # decided at close i-1, filled at close i
    held = {}      # earning returns on day i
    for i in range(n):
        # 1) earn day i's return on what was held coming into the day
        r = 0.0
        for s, w in held.items():
            dr = panel.daily_ret(s)[i]
            if dr is not None:
                r += w * dr
        # 2) fill yesterday's decision at today's close, pay costs
        cost = 0.0
        if decided is not None and i > 0:
            new = decided
            keys = set(new) | set(held)
            to = 0.0
            for s in keys:
                d = abs(new.get(s, 0.0) - held.get(s, 0.0))
                to += d
                cost += d * cost_of(s)
            turnover[i] = to
            held = dict(new)
        rets[i] = r - cost
        weights[i] = held
        # 3) decide today
        if i >= start_i:
            decided = {s: w for s, w in (strategy.step(panel, i) or {}).items()
                       if w > 1e-6 and panel.px(s, i) is not None}
        else:
            decided = {}
    return {"returns": rets, "weights": weights, "turnover": turnover, "target": decided}


def equity(rets, start=1.0):
    out, e = [], start
    for r in rets:
        e *= 1 + r
        out.append(e)
    return out


def metrics(rets, dates=None, periods=252):
    """Standard stats on a list of daily returns (skip leading zeros)."""
    k = 0
    while k < len(rets) and rets[k] == 0.0:
        k += 1
    r = rets[k:]
    n = len(r)
    if n < 2:
        return {"days": n, "cagr": 0.0, "vol": 0.0, "sharpe": 0.0, "sortino": 0.0,
                "max_dd": 0.0, "total": 0.0, "calmar": 0.0, "last_1y": 0.0, "exposure_start":
                dates[k] if dates and k < len(dates) else None}
    eq = equity(r)
    total = eq[-1] - 1
    years = n / periods
    cagr = (eq[-1]) ** (1 / years) - 1 if eq[-1] > 0 else -1.0
    m = sum(r) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (n - 1))
    dn = [min(x, 0.0) for x in r]
    dsd = math.sqrt(sum(x * x for x in dn) / n)
    peak, mdd = 1.0, 0.0
    for e in eq:
        peak = max(peak, e)
        mdd = min(mdd, e / peak - 1)
    last = r[-periods:]
    l1 = 1.0
    for x in last:
        l1 *= 1 + x
    return {
        "days": n,
        "start": dates[k] if dates else None,
        "total": total,
        "cagr": cagr,
        "vol": sd * math.sqrt(periods),
        "sharpe": (m / sd * math.sqrt(periods)) if sd > 0 else 0.0,
        "sortino": (m / dsd * math.sqrt(periods)) if dsd > 0 else 0.0,
        "max_dd": mdd,
        "calmar": (cagr / -mdd) if mdd < 0 else 0.0,
        "last_1y": l1 - 1,
    }


def trailing_sharpe(rets, end, window):
    """Sharpe of rets[end-window+1 .. end] (inclusive), annualized; None if short."""
    lo = end - window + 1
    if lo < 0:
        return None
    w = rets[lo:end + 1]
    if sum(1 for x in w if x != 0.0) < window // 3:
        return None
    m = sum(w) / len(w)
    sd = math.sqrt(sum((x - m) ** 2 for x in w) / (len(w) - 1))
    return (m / sd * math.sqrt(252)) if sd > 0 else None

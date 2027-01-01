"""Rule-based strategies. Each one is long-only, sees only data up to and
including day i, and returns target weights (fractions of its own capital,
summing to at most 1; the rest is cash).

A strategy may keep state between days (open trades), so it must be stepped
through days in order from a fresh instance. The live run replays history the
same way the backtest does, so there is no hidden state between runs.
"""

from .data import ETFS, STOCKS, CRYPTO, is_crypto

RISK_ETFS = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "LQD", "HYG", "GLD", "SLV",
             "DBC", "VNQ", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "SMH"]


def inverse_vol(panel, i, syms, target_vol=None, cap=None, lookback=63):
    """Weights proportional to 1/vol. With target_vol, scale the whole book so
    its naive (zero-correlation-free, i.e. sum of w*vol) vol is <= target."""
    inv = {}
    for s in syms:
        v = panel.vol(s, lookback)[i] if panel.has(s, i, lookback) else None
        if v and v > 0:
            inv[s] = 1.0 / v
    if not inv:
        return {}
    tot = sum(inv.values())
    w = {s: x / tot for s, x in inv.items()}
    if cap:
        w = cap_weights(w, cap)
    if target_vol:
        book = sum(w[s] * panel.vol(s, lookback)[i] for s in w)
        if book > target_vol:
            k = target_vol / book
            w = {s: x * k for s, x in w.items()}
    return w


def cap_weights(w, cap):
    """Cap each weight; leftover stays in cash (no redistribution)."""
    return {s: min(x, cap) for s, x in w.items() if x > 0}


def equal(syms, cap=None):
    if not syms:
        return {}
    w = {s: 1.0 / len(syms) for s in syms}
    return cap_weights(w, cap) if cap else w


class Strategy:
    name = "base"
    kind = "rules"
    rebalance_every = 1          # trading days between re-computations
    description = ""

    def __init__(self):
        self.reset()

    def reset(self):
        self._last = {}
        self._n = 0

    def universe(self):
        return []

    def step(self, panel, i):
        """Called once per day in order. Re-computes every `rebalance_every`
        days; holds the previous weights in between."""
        if self._n % self.rebalance_every == 0:
            self._last = self.compute(panel, i) or {}
        self._n += 1
        return self._last

    def compute(self, panel, i):
        raise NotImplementedError


class BuyHoldSPY(Strategy):
    name = "benchmark_spy"
    description = "Buy and hold the S&P 500 (SPY). The bar everything else must beat."

    def universe(self):
        return ["SPY"]

    def compute(self, panel, i):
        return {"SPY": 1.0} if panel.has("SPY", i) else {}


class TrendSMA(Strategy):
    name = "trend_sma"
    rebalance_every = 5
    description = ("Multi-asset trend: hold ETFs and crypto trading above their 200-day "
                   "average with the 50-day above the 200-day, sized by inverse volatility.")

    def universe(self):
        return RISK_ETFS + ["BTC-USD", "ETH-USD"]

    def compute(self, panel, i):
        pick = []
        for s in self.universe():
            if not panel.has(s, i, 200):
                continue
            s50, s200 = panel.sma(s, 50)[i], panel.sma(s, 200)[i]
            if s50 and s200 and panel.px(s, i) > s200 and s50 > s200:
                pick.append(s)
        return inverse_vol(panel, i, pick, target_vol=0.12, cap=0.25)


class TimeSeriesMomentum(Strategy):
    name = "tsmom_12m"
    rebalance_every = 21
    description = ("Time-series momentum: hold every asset whose 12-month return is "
                   "positive, inverse-volatility weighted, 10% vol target.")

    def universe(self):
        return RISK_ETFS + ["BTC-USD"]

    def compute(self, panel, i):
        pick = [s for s in self.universe()
                if panel.has(s, i, 252) and (panel.ret(s, 252)[i] or 0) > 0]
        return inverse_vol(panel, i, pick, target_vol=0.10, cap=0.25)


class CrossSectionMomentum(Strategy):
    name = "stock_momentum"
    rebalance_every = 21
    description = ("Stock momentum: the 5 large caps with the best 6-month return "
                   "(skipping the last month), only while SPY is above its 200-day average.")

    def universe(self):
        return STOCKS + ["SPY"]

    def compute(self, panel, i):
        if not panel.has("SPY", i, 200) or panel.px("SPY", i) < panel.sma("SPY", 200)[i]:
            return {}
        scores = []
        for s in STOCKS:
            if not panel.has(s, i, 126):
                continue
            r6, r1 = panel.ret(s, 126)[i], panel.ret(s, 21)[i]
            if r6 is None or r1 is None:
                continue
            scores.append(((1 + r6) / (1 + r1) - 1, s))
        scores.sort(reverse=True)
        top = [s for sc, s in scores[:5] if sc > 0]
        return equal(top)


class DualMomentum(Strategy):
    name = "dual_momentum"
    rebalance_every = 21
    description = ("Dual momentum: hold whichever of US stocks (SPY) or international "
                   "(EFA) has the higher 12-month return, if it beats T-bills; else bonds (IEF).")

    def universe(self):
        return ["SPY", "EFA", "IEF", "BIL"]

    def compute(self, panel, i):
        if not all(panel.has(s, i, 252) for s in ("SPY", "EFA", "IEF")):
            return {}
        rs = {s: panel.ret(s, 252)[i] for s in ("SPY", "EFA")}
        best = max(rs, key=rs.get)
        bil = panel.ret("BIL", 252)[i] if panel.has("BIL", i, 252) else 0.0
        return {best: 1.0} if rs[best] > (bil or 0.0) else {"IEF": 1.0}


class RSI2MeanReversion(Strategy):
    name = "rsi2_reversion"
    description = ("Short-term mean reversion: buy index and sector ETFs above their "
                   "200-day average after RSI(2) drops under 10; sell when price closes "
                   "above the 5-day average or after 10 days.")

    def universe(self):
        return ["SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP",
                "XLU", "SMH"]

    def reset(self):
        super().reset()
        self.open = {}  # sym -> day index entered

    def step(self, panel, i):
        for s in list(self.open):
            px, s5 = panel.px(s, i), panel.sma(s, 5)[i]
            if px is None or (s5 and px > s5) or i - self.open[s] >= 10:
                del self.open[s]
        for s in self.universe():
            if s in self.open or not panel.has(s, i, 200):
                continue
            r, s200 = panel.rsi(s, 2)[i], panel.sma(s, 200)[i]
            if r is not None and r < 10 and s200 and panel.px(s, i) > s200:
                self.open[s] = i
        return {s: min(0.25, 1.0 / max(4, len(self.open))) for s in self.open}


class DonchianBreakout(Strategy):
    name = "donchian_breakout"
    description = ("Turtle-style breakout: enter on a new 55-day high, exit on a 20-day "
                   "low, sized by inverse volatility. ETFs, mega caps and crypto.")

    def universe(self):
        return RISK_ETFS + ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA",
                            "AVGO", "BTC-USD", "ETH-USD", "SOL-USD"]

    def reset(self):
        super().reset()
        self.open = set()

    def step(self, panel, i):
        for s in list(self.open):
            lo = panel.lowest(s, 20, "low")[i - 1] if i > 0 else None
            px = panel.px(s, i)
            if px is None or (lo is not None and px < lo):
                self.open.discard(s)
        for s in self.universe():
            if s in self.open or not panel.has(s, i, 56):
                continue
            hi = panel.highest(s, 55, "high")[i - 1]
            if hi is not None and panel.px(s, i) > hi:
                self.open.add(s)
        return inverse_vol(panel, i, sorted(self.open), target_vol=0.15, cap=0.15)


class LowVolatility(Strategy):
    name = "low_volatility"
    rebalance_every = 21
    description = "Defensive equities: the 8 least volatile large caps, equal weight."

    def universe(self):
        return STOCKS

    def compute(self, panel, i):
        vs = [(panel.vol(s, 126)[i], s) for s in STOCKS
              if panel.has(s, i, 126) and panel.vol(s, 126)[i]]
        vs.sort()
        return equal([s for _, s in vs[:8]])


class CryptoTrend(Strategy):
    name = "crypto_trend"
    rebalance_every = 1
    description = ("Crypto trend: hold coins whose 20-day average is above the 100-day, "
                   "inverse-volatility weighted, 40% vol target.")

    def universe(self):
        return CRYPTO

    def compute(self, panel, i):
        pick = []
        for s in CRYPTO:
            if not panel.has(s, i, 100):
                continue
            a, b = panel.sma(s, 20)[i], panel.sma(s, 100)[i]
            if a and b and a > b:
                pick.append(s)
        return inverse_vol(panel, i, pick, target_vol=0.40, cap=0.5)


class BitcoinHold(Strategy):
    name = "bitcoin_hold"
    description = "Bitcoin, bought and held (only used as a fixed sleeve)."

    def universe(self):
        return ["BTC-USD"]

    def compute(self, panel, i):
        return {"BTC-USD": 1.0} if panel.has("BTC-USD", i) else {}


class BitcoinTrend(Strategy):
    name = "bitcoin_trend"
    rebalance_every = 1
    description = ("Bitcoin trend: hold BTC while it is above its 100-day average and the "
                   "20-day average is above the 100-day; otherwise cash. Fixed sleeve.")

    def universe(self):
        return ["BTC-USD"]

    def compute(self, panel, i):
        if not panel.has("BTC-USD", i, 100):
            return {}
        px = panel.px("BTC-USD", i)
        a, b = panel.sma("BTC-USD", 20)[i], panel.sma("BTC-USD", 100)[i]
        return {"BTC-USD": 1.0} if (a and b and px and px > b and a > b) else {}


class RiskParity(Strategy):
    name = "risk_parity"
    rebalance_every = 21
    description = ("All-weather style: stocks, long bonds, mid bonds, gold and "
                   "commodities, each sized to contribute equal volatility.")

    def universe(self):
        return ["SPY", "TLT", "IEF", "GLD", "DBC"]

    def compute(self, panel, i):
        return inverse_vol(panel, i, self.universe(), lookback=126)


class SectorRotation(Strategy):
    name = "sector_rotation"
    rebalance_every = 21
    description = ("Sector rotation: the 3 US sector ETFs with the best 3-month return, "
                   "only while SPY is above its 200-day average; else short bonds.")

    SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLC", "SMH"]

    def universe(self):
        return self.SECTORS + ["SPY", "SHY"]

    def compute(self, panel, i):
        if not panel.has("SPY", i, 200) or panel.px("SPY", i) < panel.sma("SPY", 200)[i]:
            return {"SHY": 1.0} if panel.has("SHY", i) else {}
        sc = sorted(((panel.ret(s, 63)[i], s) for s in self.SECTORS
                     if panel.has(s, i, 63) and panel.ret(s, 63)[i] is not None), reverse=True)
        return equal([s for r, s in sc[:3] if r > 0])


def rules_strategies():
    return [BuyHoldSPY(), TrendSMA(), TimeSeriesMomentum(), CrossSectionMomentum(),
            DualMomentum(), RSI2MeanReversion(), DonchianBreakout(), LowVolatility(),
            CryptoTrend(), RiskParity(), SectorRotation(), BitcoinHold(), BitcoinTrend()]


def all_universe(strats):
    syms = set()
    for s in strats:
        syms.update(s.universe())
    return sorted(syms)

"""trader-auto: offline tests (synthetic prices, hand-made source snippets)."""

import datetime as dt
import json
import os
import random
import shutil
import sys
import tempfile
import unittest

from _load import ROOT

sys.path.insert(0, os.path.join(ROOT, "trader-auto"))

from autotrader import (allocator, backtest, brokers, copytrade, data, desk, engine,  # noqa: E402
                        net, report, risk, strategies)


def weekdays(start, n):
    d, out = dt.date.fromisoformat(start), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def walk(dates, seed, mu=0.0004, sig=0.01, p=100.0):
    rnd = random.Random(seed)
    out = []
    for d in dates:
        o = p
        p *= 1 + rnd.gauss(mu, sig)
        out.append({"d": d, "o": o, "h": max(o, p) * 1.004, "l": min(o, p) * 0.996, "c": p,
                    "v": 1e6})
    return out


def synth_cache(root, n=900, start="2022-01-03"):
    dates = weekdays(start, n)
    syms = set(strategies.all_universe(strategies.rules_strategies())) | {data.FX_EURUSD}
    os.makedirs(os.path.join(root, "bars"), exist_ok=True)
    for i, s in enumerate(sorted(syms)):
        bars = walk(dates, i, sig=0.003 if s == data.FX_EURUSD else 0.012,
                    p=1.1 if s == data.FX_EURUSD else 100.0)
        with open(os.path.join(root, "bars", s.replace("=", "_") + ".json"), "w") as fh:
            json.dump({"meta": {}, "bars": bars}, fh)
    return dates


class Panel(unittest.TestCase):
    def test_indicators(self):
        dates = weekdays("2024-01-01", 30)
        bars = [{"d": d, "o": i + 1.0, "h": i + 1.5, "l": i + 0.5, "c": i + 1.0, "v": 1}
                for i, d in enumerate(dates)]
        p = data.Panel({"SPY": bars})
        self.assertIsNone(p.sma("SPY", 5)[3])
        self.assertAlmostEqual(p.sma("SPY", 5)[4], 3.0)
        self.assertAlmostEqual(p.ret("SPY", 1)[1], 1.0)
        self.assertEqual(p.highest("SPY", 3)[2], 3.5)
        self.assertEqual(p.rsi("SPY", 2)[5], 100.0)

    def test_crypto_carried_on_missing_days(self):
        dates = weekdays("2024-01-01", 5)
        spy = [{"d": d, "o": 1, "h": 1, "l": 1, "c": 1, "v": 1} for d in dates]
        btc = [dict(b, c=10.0 + i) for i, b in enumerate(spy) if i != 2]
        p = data.Panel({"SPY": spy, "BTC-USD": btc})
        self.assertEqual(p.close["BTC-USD"][2], p.close["BTC-USD"][1])

    def test_parse_yahoo_adjusts(self):
        doc = {"chart": {"result": [{"meta": {"gmtoffset": -14400}, "timestamp": [1704205800],
                                     "indicators": {"quote": [{"open": [10.0], "high": [11.0],
                                                               "low": [9.0], "close": [10.0],
                                                               "volume": [5]}],
                                                    "adjclose": [{"adjclose": [5.0]}]}}]}}
        bars, _ = data.parse_yahoo(json.dumps(doc))
        self.assertEqual(bars[0]["d"], "2024-01-02")
        self.assertAlmostEqual(bars[0]["o"], 5.0)
        self.assertAlmostEqual(bars[0]["c"], 5.0)


class Backtest(unittest.TestCase):
    def test_no_lookahead_one_day_lag(self):
        """A strategy that buys on day i earns nothing until day i+2."""
        dates = weekdays("2024-01-01", 6)
        closes = [100, 100, 100, 110, 121, 121]
        bars = [{"d": d, "o": c, "h": c, "l": c, "c": c, "v": 1} for d, c in zip(dates, closes)]
        p = data.Panel({"SPY": bars})

        class BuyDay1(strategies.Strategy):
            name = "t"

            def step(self, panel, i):
                return {"SPY": 1.0} if i >= 1 else {}

        r = backtest.run(BuyDay1(), p)["returns"]
        # decided at close 1, filled at close 2 (cost), earns day 3's +10%
        self.assertLess(r[2], 0)
        self.assertAlmostEqual(r[3], 0.10)

    def test_metrics(self):
        m = backtest.metrics([0.0, 0.01, -0.005, 0.01] * 100)
        self.assertGreater(m["sharpe"], 0)
        self.assertLess(m["max_dd"], 0)

    def test_every_strategy_runs_and_stays_long_only(self):
        tmp = tempfile.mkdtemp()
        try:
            synth_cache(tmp, n=400)
            bars, _ = data.Bars(tmp, offline=True).many(
                strategies.all_universe(strategies.rules_strategies()))
            p = data.Panel(bars)
            for s in strategies.rules_strategies():
                out = backtest.run(s, p)
                for w in out["weights"]:
                    self.assertTrue(all(x >= 0 for x in w.values()), s.name)
                    self.assertLessEqual(sum(w.values()), 1.0 + 1e-9, s.name)
        finally:
            shutil.rmtree(tmp)


class Allocator(unittest.TestCase):
    def test_picks_the_better_strategy_and_caps(self):
        rnd = random.Random(3)
        good = [0.001 + rnd.gauss(0, 0.005) for _ in range(400)]
        bad = [-0.001 + rnd.gauss(0, 0.005) for _ in range(400)]
        alloc, sc = allocator.allocate({"good": good, "bad": bad}, 399)
        self.assertIn("good", alloc)
        self.assertNotIn("bad", alloc)
        self.assertLessEqual(alloc["good"], allocator.DEFAULTS["cap"])

    def test_probation_for_forward_only(self):
        alloc, _ = allocator.allocate({"new": [0.0] * 300}, 299, forward_only=["new"])
        self.assertEqual(alloc, {"new": allocator.DEFAULTS["probation"]})

    def test_meta_is_walk_forward(self):
        r = {"a": [0.0] * 300 + [0.01] * 10}
        out, _ = allocator.meta_backtest(r, 310)
        self.assertEqual(sum(out[:300]), 0.0)


class Risk(unittest.TestCase):
    def test_limits(self):
        b, notes = risk.limit_book({"AAPL": 0.5, "BTC-USD": 0.3, "ETH-USD": 0.3, "X": 0.001})
        self.assertAlmostEqual(b["AAPL"], 0.20)
        self.assertLessEqual(b["BTC-USD"] + b["ETH-USD"], 0.30 + 1e-9)
        self.assertNotIn("X", b)
        self.assertTrue(notes)

    def test_guards(self):
        self.assertEqual(risk.guards(70, 100, 72, False)[0], "liquidate")
        self.assertEqual(risk.guards(90, 100, 96, False)[0], "no_buys")
        self.assertEqual(risk.guards(99, 100, 99, False)[0], "normal")
        self.assertEqual(risk.guards(99, 100, 99, True)[0], "halted")


class Brokers(unittest.TestCase):
    def test_plan_sells_first_and_skips_dust(self):
        o = brokers.plan_orders({"A": 0.5, "B": 0.001}, {"C": 2.0, "A": 1.0},
                                {"A": 100, "B": 10, "C": 50}, 1000, 5.0)
        self.assertEqual([x["side"] for x in o], ["sell", "buy"])
        self.assertTrue(o[0]["close"] and o[0]["sym"] == "C")
        self.assertAlmostEqual(o[1]["usd"], 400)

    def test_no_buys_mode(self):
        o = brokers.plan_orders({"A": 0.5}, {}, {"A": 100}, 1000, 5.0, mode="no_buys")
        self.assertEqual(o, [])

    def test_paper_account_in_euros(self):
        tmp = tempfile.mkdtemp()
        try:
            p = brokers.PaperBroker(os.path.join(tmp, "a.json"), 1000, "EUR")
            p.fund(1.10, "2026-12-21 15:30")
            self.assertAlmostEqual(p.s["cash_usd"], 1100)
            p.execute([{"sym": "SPY", "side": "buy", "qty": 1, "usd": 550}], {"SPY": 550},
                      "2026-12-21 15:30")
            eq = p.mark({"SPY": 550}, 1.10, "2026-12-21 15:31")
            self.assertLess(eq, 1000)
            self.assertGreater(eq, 999)
            p.save()
            again = brokers.PaperBroker(os.path.join(tmp, "a.json"))
            self.assertIn("SPY", again.positions())
        finally:
            shutil.rmtree(tmp)

    def test_alpaca_refuses_live_without_the_phrase(self):
        os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"] = "k", "s"
        os.environ.pop("TRADER_AUTO_LIVE", None)
        try:
            with self.assertRaises(net.NetError):
                brokers.AlpacaBroker(live=True)
            self.assertEqual(brokers.AlpacaBroker().base, brokers.AlpacaBroker.PAPER)
        finally:
            del os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"]

    def test_symbol_mapping(self):
        self.assertEqual(brokers.to_alpaca("BRK-B"), "BRK.B")
        self.assertEqual(brokers.to_alpaca("BTC-USD"), "BTC/USD")
        self.assertEqual(brokers.from_alpaca("BTCUSD", "crypto"), "BTC-USD")
        self.assertEqual(brokers.from_alpaca("BRK.B", "us_equity"), "BRK-B")


OPENINSIDER = """<table class="tinytable"><thead><tr><th>X</th><th>Filing&nbsp;Date</th>
<th>Trade&nbsp;Date</th><th>Ticker</th><th>Company Name</th><th>Insider Name</th>
<th>Title</th><th>Trade&nbsp;Type</th><th>Price</th><th>Qty</th><th>Owned</th>
<th>&Delta;Own</th><th>Value</th></tr></thead><tbody>
<tr><td>M</td><td><a href="x">2026-12-18 16:05:11</a></td><td>2026-12-16</td><td><a href="/ACME">ACME</a></td>
<td>Acme Corp</td><td>Doe Jane</td><td>CEO</td><td>P - Purchase</td><td>$10.00</td>
<td>+50,000</td><td>500,000</td><td>+11%</td><td>+$500,000</td></tr>
<tr><td></td><td>2026-12-18 10:00:00</td><td>2026-12-17</td><td>ZZZ</td><td>Z</td><td>Roe</td>
<td>Dir</td><td>S - Sale</td><td>$1</td><td>-1</td><td>1</td><td>-1%</td><td>-$1</td></tr>
</tbody></table>"""

FORM4 = b"""<?xml version="1.0"?><ownershipDocument><reportingOwner><reportingOwnerId>
<rptOwnerName>Doe Jane</rptOwnerName></reportingOwnerId></reportingOwner>
<nonDerivativeTable><nonDerivativeTransaction><transactionCoding><transactionCode>P</transactionCode>
</transactionCoding><transactionAmounts><transactionShares><value>1000</value></transactionShares>
<transactionPricePerShare><value>150</value></transactionPricePerShare></transactionAmounts>
</nonDerivativeTransaction><nonDerivativeTransaction><transactionCoding><transactionCode>S
</transactionCode></transactionCoding><transactionAmounts><transactionShares><value>5</value>
</transactionShares><transactionPricePerShare><value>1</value></transactionPricePerShare>
</transactionAmounts></nonDerivativeTransaction></nonDerivativeTable></ownershipDocument>"""

INFOTABLE = b"""<informationTable xmlns="http://www.sec.gov/edgar/document/thirteenf/informationtable">
<infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><cusip>037833100</cusip><value>600</value></infoTable>
<infoTable><nameOfIssuer>COCA COLA CO</nameOfIssuer><cusip>191216100</cusip><value>400</value></infoTable>
<infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><cusip>037833100</cusip><value>50</value>
<putCall>Put</putCall></infoTable></informationTable>"""

SENATE = """<table><thead><tr><th>#</th><th>Transaction Date</th><th>Owner</th><th>Ticker</th>
<th>Asset Name</th><th>Asset Type</th><th>Type</th><th>Amount</th><th>Comment</th></tr></thead>
<tbody><tr><td>1</td><td>12/01/2026</td><td>Self</td><td><a href="x">NVDA</a></td><td>NVIDIA</td>
<td>Stock</td><td>Purchase</td><td>$15,001 - $50,000</td><td>--</td></tr></tbody></table>"""

DATAROMA = """<table id="grid"><thead><tr><th>Stock</th><th>Portfolio %</th>
<th>Ownership count</th></tr></thead><tbody><tr><td><a>MSFT - Microsoft Corp.</a></td><td>3.1</td>
<td>31</td></tr><tr><td>GOOGL - Alphabet Inc.</td><td>2.0</td><td>25</td></tr></tbody></table>"""

ARK = """date,fund,company,ticker,cusip,shares,"market value ($)","weight (%)"
12/18/2026,ARKK,TESLA INC,TSLA,88160R101,"1,000,000","$400,000,000",10.00%
12/18/2026,ARKK,ROKU INC,ROKU,77543R102,"500,000","$40,000,000",1.00%
"""


class Copy(unittest.TestCase):
    def test_openinsider(self):
        ev = copytrade.parse_openinsider(OPENINSIDER)
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["sym"], ev[0]["date"], ev[0]["usd"]),
                         ("ACME", "2026-12-18", 500000))

    def test_form4(self):
        usd, who = copytrade.parse_form4(FORM4)
        self.assertEqual((usd, who), (150000.0, "Doe Jane"))

    def test_13f_and_name_match(self):
        rows = copytrade.parse_13f_infotable(INFOTABLE)
        self.assertEqual(len(rows), 3)
        idx = copytrade.name_index({"AAPL": {"title": "Apple Inc."},
                                    "KO": {"title": "Coca-Cola Co"}})
        self.assertEqual(idx[copytrade.norm_name("APPLE INC")], "AAPL")
        self.assertEqual(idx[copytrade.norm_name("COCA COLA CO")], "KO")

    def test_senate_ptr(self):
        rows = copytrade.parse_senate_ptr(SENATE)
        self.assertEqual(rows[0]["Ticker"], "NVDA")
        self.assertEqual(rows[0]["Type"], "Purchase")

    def test_dataroma(self):
        self.assertEqual(copytrade.parse_dataroma_grand(DATAROMA),
                         [("MSFT", 31), ("GOOGL", 25)])

    def test_ark(self):
        h = copytrade.parse_ark_csv(ARK)
        self.assertEqual(h["TSLA"]["shares"], 1000000)

    def test_13d_subject(self):
        hdr = "SUBJECT COMPANY:\n COMPANY DATA:\n  COMPANY CONFORMED NAME: X\n  CENTRAL INDEX KEY: 0000320193\n"
        self.assertEqual(copytrade.subject_cik(hdr), 320193)

    def test_copy_events_hold_and_exit(self):
        dates = weekdays("2026-01-05", 120)
        bars = {s: walk(dates, i) for i, s in enumerate(["SPY", "AAA", "BBB"])}
        p = data.Panel(bars)
        evs = [copytrade.ev(dates[5], "AAA", "buy", "Rep X", "t", 50000),
               copytrade.ev(dates[5], "BBB", "buy", "Rep Y", "t", 15000),
               copytrade.ev(dates[20], "BBB", "sell", "Rep Y", "t")]
        s = copytrade.CopyEvents("c", evs, hold_days=60)
        w = [s.step(p, i) for i in range(len(dates))]
        self.assertEqual(w[4], {})
        self.assertEqual(set(w[6]), {"AAA", "BBB"})
        self.assertEqual(set(w[21]), {"AAA"})
        self.assertEqual(w[-1], {})   # 60 calendar days later the buy expired

    def test_no_penny_stocks(self):
        dates = weekdays("2026-01-05", 10)
        bars = {"SPY": walk(dates, 1), "PNY": walk(dates, 2, p=1.0)}
        p = data.Panel(bars)
        s = copytrade.CopyEvents("c", [copytrade.ev(dates[1], "PNY", "buy", "X", "t", 1e6)])
        self.assertEqual([s.step(p, i) for i in range(10)][-1], {})

    def test_snapshots_consensus_uses_only_filed(self):
        dates = weekdays("2026-01-05", 30)
        bars = {s: walk(dates, i) for i, s in enumerate(["SPY", "AAPL", "KO"])}
        p = data.Panel(bars)
        snaps = [{"date": dates[10], "actor": "F1", "weights": {"AAPL": 0.6, "KO": 0.4}}]
        s = copytrade.CopySnapshots("f", snaps)
        s.rebalance_every = 1
        self.assertEqual(s.step(p, 9), {})
        self.assertAlmostEqual(s.step(p, 10)["AAPL"], 0.2)   # capped at 20%

    def test_broken_source_never_fatal(self):
        tmp = tempfile.mkdtemp()
        try:
            strats, counts = copytrade.build_copy_strategies(tmp, "2026-01-01", offline=True,
                                                             log=lambda *_: None)
            self.assertEqual(strats, [])
            self.assertTrue(all(v == 0 for v in counts.values()))
        finally:
            shutil.rmtree(tmp)


class Desk(unittest.TestCase):
    NOW = dt.datetime(2026, 12, 21, 11, 0)

    def quotes(self):
        return {"finance": {"result": [{"quotes": [
            {"symbol": "ACME", "regularMarketPrice": 20.0, "regularMarketChangePercent": 6.0,
             "regularMarketVolume": 9e6, "averageDailyVolume10Day": 3e6,
             "regularMarketDayLow": 18.9, "regularMarketDayHigh": 20.2, "quoteType": "EQUITY",
             "longName": "Acme"},
            {"symbol": "TQQQ", "regularMarketPrice": 60.0, "regularMarketChangePercent": 5.0,
             "regularMarketVolume": 9e7, "averageDailyVolume10Day": 1e7,
             "quoteType": "ETF", "longName": "ProShares UltraPro QQQ"},
            {"symbol": "PENNY", "regularMarketPrice": 2.0, "regularMarketChangePercent": 30.0,
             "regularMarketVolume": 9e8, "averageDailyVolume10Day": 1e6,
             "quoteType": "EQUITY", "longName": "Penny"}]}]}}

    def fake_get(self, news_title, bars=None):
        now_ts = (dt.datetime(2026, 12, 21, 16, 0) - dt.datetime(1970, 1, 1)).total_seconds()

        def get(url, **kw):
            if "screener" in url:
                return self.quotes()
            if "search" in url:
                return {"news": [{"title": news_title, "publisher": "Wire",
                                  "providerPublishTime": now_ts - 3600, "link": "https://x"}]}
            if "chart" in url:
                return {"chart": {"result": [bars or {"timestamp": [], "indicators": {
                    "quote": [{}]}}]}}
            raise net.NetError("unexpected " + url)
        return get

    def test_scan_filters(self):
        rows = desk.scan_table(desk.parse_quotes(self.quotes()), self.NOW)
        self.assertEqual([r["symbol"] for r in rows], ["ACME"])
        self.assertGreater(rows[0]["vol_ratio"], 2)

    def test_classify(self):
        self.assertEqual(desk.classify([{"title": "Acme beats earnings, raises guidance"}])[0],
                         "HARD")
        self.assertEqual(desk.classify([{"title": "Analyst upgrade lifts Acme"}])[0], "SOFT")
        self.assertEqual(desk.classify([{"title": "Acme reportedly exploring options"}])[0],
                         "RUMOR")
        self.assertEqual(desk.classify([])[0], "NONE")

    def test_code_rules(self):
        ok = {"symbol": "A", "entry": 10.0, "stop": 9.7, "target": 10.7}
        self.assertIsNone(desk.check_trade(ok, 10.0, 200, set()))
        self.assertIn("5%", desk.check_trade(dict(ok, stop=9.0, target=12.5), 10.0, 200, set()))
        self.assertIn("reward", desk.check_trade(dict(ok, target=10.3), 10.0, 200, set()))
        self.assertIn("chases", desk.check_trade(dict(ok, entry=10.2, stop=9.9, target=10.9),
                                                 10.0, 200, set()))
        self.assertIn("held", desk.check_trade(ok, 10.0, 200, {"A"}))
        self.assertIn("last", desk.check_trade(ok, 10.0, 25, set()))

    def test_size_risk_and_cap(self):
        # risk 0.5% of 1000 = 5; risk/share 0.3 -> 16.7 shares * 10 = 166 -> capped at 10% = 100
        self.assertAlmostEqual(desk.size(10.0, 9.7, 1000, 500), 100.0)
        self.assertAlmostEqual(desk.size(10.0, 9.0, 1000, 500), 50.0)
        self.assertAlmostEqual(desk.size(10.0, 9.0, 1000, 20), 20.0)

    def test_parse_lead(self):
        t = desk.parse_lead('blah\nTRADES:\n[{"symbol":"A","action":"BUY","entry":1,"stop":0.9,'
                            '"target":1.3}]')
        self.assertEqual(t[0]["symbol"], "A")
        self.assertIsNone(desk.parse_lead("no list"))

    def test_round_rules_only_opens_then_brackets_out(self):
        tmp = tempfile.mkdtemp()
        try:
            book = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")
            now_utc = dt.datetime(2026, 12, 21, 16, 0)
            rec = desk.run_round(book, self.NOW, now_utc, 300, 1100.0, 1.1, log=lambda *_: None,
                                 get=self.fake_get("Acme beats earnings estimates"),
                                 use_llm=False)
            self.assertEqual([o["symbol"] for o in rec["opened"]], ["ACME"])
            t = book.s["open"][0]
            self.assertLessEqual(t["usd"], 110.0 + 1e-6)          # 10% of the account
            self.assertLessEqual((t["entry_fill"] - t["stop"]) * t["qty"], 5.5 + 0.2)  # ~0.5%
            # next round: a 5-minute bar trades through the target
            ts = t["opened_ts"] + 300
            bars = {"timestamp": [ts], "indicators": {"quote": [{
                "open": [20.1], "high": [t["target"] + 0.1], "low": [20.0], "close": [21.5]}]}}
            rec2 = desk.run_round(book, self.NOW, now_utc, 280, 1100.0, 1.1, log=lambda *_: None,
                                  get=self.fake_get("Acme beats earnings estimates", bars),
                                  use_llm=False)
            self.assertEqual(rec2["closed"][0]["exit_reason"], "target")
            self.assertGreater(rec2["closed"][0]["pnl_usd"], 0)
            st = desk.stats(book.s["closed"])
            self.assertEqual(st["trades"], 1)
            book.save()
            report.write_desk(tmp, book)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "DESK.md")))
        finally:
            shutil.rmtree(tmp)

    def test_no_news_no_trade(self):
        tmp = tempfile.mkdtemp()
        try:
            book = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")
            rec = desk.run_round(book, self.NOW, dt.datetime(2026, 12, 21, 16, 0), 300, 1100.0,
                                 1.1, log=lambda *_: None,
                                 get=self.fake_get("Weekly market wrap"), use_llm=False)
            self.assertEqual(rec["opened"], [])
        finally:
            shutil.rmtree(tmp)

    def test_flatten_before_close(self):
        tmp = tempfile.mkdtemp()
        try:
            book = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")
            book.fund(1.1)
            o = book.open_trade({"symbol": "ACME", "entry": 20, "stop": 19.5, "target": 21}, 100,
                                "x")
            o["opened_ts"] = 0
            bars = {"timestamp": [10], "indicators": {"quote": [{
                "open": [20.0], "high": [20.2], "low": [19.8], "close": [20.1]}]}}
            rec = desk.run_round(book, self.NOW, dt.datetime(2026, 12, 21, 20, 45), 15, 1100.0,
                                 1.1, log=lambda *_: None, get=self.fake_get("x", bars),
                                 use_llm=False)
            self.assertEqual(rec["mode"], "flatten")
            self.assertEqual(book.s["open"], [])
            self.assertEqual(rec["closed"][0]["exit_reason"], "end-of-day flatten")
        finally:
            shutil.rmtree(tmp)

    def test_trade_left_open_overnight_closes_at_todays_price(self):
        tmp = tempfile.mkdtemp()
        try:
            book = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")
            book.fund(1.1)
            o = book.open_trade({"symbol": "ACME", "entry": 20, "stop": 19.5, "target": 21}, 100,
                                "2026-12-20 10:00")
            o["opened_ts"] = 0
            now_utc = dt.datetime(2026, 12, 21, 16, 0)        # 11:00 New York
            open_ts = desk._session_open_ts(now_utc)
            # yesterday's bar hit the target; today's bar is at 19.9: it must close at 19.9
            bars = {"timestamp": [open_ts - 86400, open_ts + 300],
                    "indicators": {"quote": [{"open": [20, 19.9], "high": [22, 20.0],
                                              "low": [20, 19.8], "close": [21.5, 19.9]}]}}
            rec = desk.run_round(book, self.NOW, now_utc, 300, 1100.0, 1.1,
                                 log=lambda *_: None, get=self.fake_get("x", bars),
                                 use_llm=False)
            c = rec["closed"][0]
            self.assertEqual(c["exit_reason"], "carried overnight, closed at the open")
            self.assertLess(c["exit_fill"], 19.9 + 1e-9)
            self.assertEqual(book.s["open"], [])
        finally:
            shutil.rmtree(tmp)

    def test_desk_page_survives_a_reload(self):
        tmp = tempfile.mkdtemp()
        try:
            book = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")
            book.s["rounds"] = [{"at": "2026-12-23 10:35", "mode": "rules", "chat": [],
                                 "opened": [], "closed": [("MP", "stop", -3.43)],
                                 "rejected": []}]
            book.save()
            again = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")   # tuples -> lists
            report.write_desk(tmp, again)
            self.assertIn("MP stop -3.43", open(os.path.join(tmp, "DESK.md")).read())
        finally:
            shutil.rmtree(tmp)


class EndToEnd(unittest.TestCase):
    def test_offline_run_writes_the_report(self):
        tmp = tempfile.mkdtemp()
        try:
            dates = synth_cache(os.path.join(tmp, "cache"), n=700)
            cfg = engine.load_config(None)
            cfg.update({"cache_dir": os.path.join(tmp, "cache"),
                        "results_dir": os.path.join(tmp, "live"), "copy_sources": [],
                        "report_start": dates[300]})
            last = dt.date.fromisoformat(dates[-1])
            ev, acct = engine.run(cfg, offline=True,
                                  now_utc=dt.datetime.combine(last, dt.time(20, 30)))
            self.assertEqual(acct["broker"], "paper")
            self.assertAlmostEqual(sum(ev["alloc"].values()) <= 1.0 + 1e-9, True)
            for s, w in ev["book"].items():
                self.assertLessEqual(w, 0.20 + 1e-9)
            text = open(os.path.join(tmp, "live", "REPORT.md"), encoding="utf-8").read()
            self.assertIn("Total:", text)
            self.assertIn("€", text)
            self.assertIn("Day-trading desk", text)
            j = json.load(open(os.path.join(tmp, "live", "latest.json")))
            self.assertEqual(j["currency"], "EUR")
        finally:
            shutil.rmtree(tmp)

    def test_live_mark_and_chart(self):
        from autotrader import live
        tmp = tempfile.mkdtemp()
        try:
            cfg = {"results_dir": tmp}
            p = brokers.PaperBroker(os.path.join(tmp, "paper-account.json"), 750, "EUR")
            p.fund(1.0, "2026-12-21 12:33")
            p.execute([{"sym": "SPY", "side": "buy", "qty": 1, "usd": 500}], {"SPY": 500},
                      "2026-12-21 12:33")
            p.save()
            d = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")
            m1 = live.mark(cfg, d, "2026-12-21 13:05", prices={"SPY": 500, data.FX_EURUSD: 1.0})
            m2 = live.mark(cfg, d, "2026-12-21 13:35", prices={"SPY": 550, data.FX_EURUSD: 1.0})
            self.assertGreater(m2["total"], m1["total"])
            marks = brokers.PaperBroker(os.path.join(tmp, "paper-account.json")).s["marks"]
            self.assertEqual(marks[0]["total"], 1000.0)   # seeded at the start amount
            self.assertEqual(len(marks), 3)
            svg = open(os.path.join(tmp, "live.svg"), encoding="utf-8").read()
            self.assertIn('fill="#000000"', svg)
            md = open(os.path.join(tmp, "LIVE.md"), encoding="utf-8").read()
            self.assertIn("| SPY |", md)
        finally:
            shutil.rmtree(tmp)

    def test_feed_for_the_watch_page(self):
        from autotrader import live
        tmp = tempfile.mkdtemp()
        try:
            cfg = {"results_dir": tmp}
            p = brokers.PaperBroker(os.path.join(tmp, "paper-account.json"), 750, "EUR")
            p.fund(1.0, "2026-12-21 12:33")
            p.execute([{"sym": "SPY", "side": "buy", "qty": 1, "usd": 500}], {"SPY": 500},
                      "2026-12-21 12:33")
            p.save()
            before = open(os.path.join(tmp, "paper-account.json")).read()
            d = desk.DeskBook(os.path.join(tmp, "d.json"), 250, "EUR")
            f1 = live.feed(cfg, d, None, now=1766400000,
                           prices={"SPY": 500, data.FX_EURUSD: 1.0})
            f2 = live.feed(cfg, d, f1, now=1766400060,
                           prices={"SPY": 510, data.FX_EURUSD: 1.0})
            self.assertEqual(len(f2["points"]), 2)
            self.assertGreater(f2["total"], f1["total"])
            self.assertEqual(f2["holdings"][0]["s"], "SPY")
            self.assertAlmostEqual(f2["holdings"][0]["pnl"], 2.0, delta=0.3)
            self.assertEqual(f2["trades"][0]["s"], "SPY")
            f3 = live.feed(cfg, d, f2, now=1766403600, market_open=False,
                           prices={"SPY": 520, data.FX_EURUSD: 1.0})
            self.assertEqual(len(f3["points"]), 2)      # no new point when closed
            self.assertEqual(open(os.path.join(tmp, "paper-account.json")).read(), before)
            json.dumps(f3)
        finally:
            shutil.rmtree(tmp)

    def test_target_gross_puts_idle_cash_to_work(self):
        cfg = {"target_gross": 0.95, "max_scale": 1.5}
        book = allocator.combine({"a": 0.5, "b": 0.5}, {"a": {"X": 0.6}, "b": {"Y": 1.0}}, cfg)
        self.assertAlmostEqual(sum(book.values()), 0.95)
        self.assertAlmostEqual(book["X"] / book["Y"], 0.6)
        tiny = allocator.combine({"a": 1.0}, {"a": {"X": 0.2}}, cfg)
        self.assertAlmostEqual(tiny["X"], 0.3)            # capped at 1.5x
        same = allocator.combine({"a": 1.0}, {"a": {"X": 0.2}}, {})
        self.assertAlmostEqual(same["X"], 0.2)            # off by default
        rets = {"a": [0.01] * 20}
        plain, _ = allocator.meta_backtest(rets, 20, {"min_score": -9, "short": 2, "long": 3})
        scaled, _ = allocator.meta_backtest(rets, 20, dict(cfg, min_score=-9, short=2, long=3),
                                            gross={"a": [0.5] * 20})
        self.assertAlmostEqual(scaled[-1], plain[-1] * 1.5)

    def test_desk_does_not_meet_twice_in_a_slot(self):
        import auto
        tmp = tempfile.mkdtemp()
        try:
            cfg = {"results_dir": tmp, "desk": {"start_amount": 250},
                   "paper": {"currency": "EUR"}}
            d = engine.desk_book(cfg)
            d.s["rounds"] = [{"at": "2026-12-23 10:05"}]
            d.save()
            self.assertTrue(auto._desk_met_recently(cfg, dt.datetime(2026, 12, 23, 10, 12)))
            self.assertFalse(auto._desk_met_recently(cfg, dt.datetime(2026, 12, 23, 10, 35)))
        finally:
            shutil.rmtree(tmp)

    def test_top_up_to_3000_is_not_profit(self):
        from autotrader import live
        tmp = tempfile.mkdtemp()
        try:
            cfg = engine.load_config(None)
            cfg["results_dir"] = tmp
            p = brokers.PaperBroker(os.path.join(tmp, "paper-account.json"), 750, "EUR")
            p.fund(1.0, "2026-12-21 12:33")
            p.execute([{"sym": "SPY", "side": "buy", "qty": 1, "usd": 500}], {"SPY": 500},
                      "2026-12-21 12:33")
            p.save()
            d = engine.desk_book(cfg)
            d.fund(1.0)
            d.save()
            px = {"SPY": 500, data.FX_EURUSD: 1.0}
            before = live.feed(cfg, d, None, now=1766400000, prices=px)
            cfg["paper"]["start_amount"], cfg["desk"]["start_amount"] = 2250, 750
            got = engine.top_up(cfg, 1.0, "2026-12-24 09:35", 1766500000)
            self.assertEqual(got, [("long-term", 1500.0), ("desk", 500.0)])
            self.assertEqual(engine.top_up(cfg, 1.0, "2026-12-24 10:05", 1766501800), [])
            d = engine.desk_book(cfg)
            after = live.feed(cfg, d, before, now=1766500060, prices=px)
            self.assertEqual(after["start"], 3000)
            self.assertAlmostEqual(after["total"] - after["start"],
                                   before["total"] - before["start"], places=2)
            self.assertEqual(after["deposits"], [[1766500000, 2000.0]])
            m = live.mark(cfg, d, "2026-12-24 10:06", prices=px)
            self.assertAlmostEqual(m["total"], after["total"], places=2)
            md = open(os.path.join(tmp, "LIVE.md"), encoding="utf-8").read()
            self.assertIn("not profit", md)
        finally:
            shutil.rmtree(tmp)

    def test_bitcoin_demo(self):
        from autotrader import btc
        import math as _m
        days = 700
        base = dt.date(2025, 1, 1)
        dates = [(base + dt.timedelta(days=i)).isoformat() for i in range(days)]
        closes = [30000 * (1 + 0.5 * _m.sin(i / 60)) + 20 * i for i in range(days)]
        self.assertEqual(btc.trend_target([1.0] * 250 + [2.0] * 30, 279), 1.0)
        self.assertEqual(btc.trend_target([2.0] * 250 + [1.0] * 30, 279), 0.0)
        self.assertEqual(btc.news_signal([{"title": "Exchange hacked, $200m stolen", "age_h": 2},
                                          {"title": "ETF inflows hit record", "age_h": 1}])[0],
                         "bad")
        self.assertEqual(btc.news_signal([{"title": "Bitcoin ETF inflows surge", "age_h": 3}])[0],
                         "good")
        self.assertEqual(btc.news_signal([{"title": "Bitcoin hacked", "age_h": 20}])[0], "none")
        self.assertEqual(btc.apply_news(0.0, "good"), 0.0)       # news never buys a downtrend
        self.assertEqual(btc.apply_news(1.0, "bad"), 0.5)
        bt = btc.backtest(dates, closes, start="2025-06-01")
        a, h = btc.stats(bt["strategy"]), btc.stats(bt["hold"])
        self.assertGreater(a["max_dd"], -0.40)                   # the stop limits the drop
        self.assertLess(h["max_dd"], a["max_dd"])
        ts = [int((dt.datetime.fromisoformat(d) - dt.datetime(1970, 1, 1)).total_seconds())
              for d in dates]

        def get(url, **kw):
            return {"chart": {"result": [{"timestamp": ts, "meta": {"regularMarketPrice":
                                                                    closes[-1]},
                                          "indicators": {"quote": [{"close": closes}]}}]}}
        tmp = tempfile.mkdtemp()
        try:
            acct = btc.BtcAccount(os.path.join(tmp, "account.json"), 3000, "EUR")
            now = dt.datetime.fromisoformat(dates[-1]) + dt.timedelta(hours=15)
            rec = btc.run_round(acct, now, get=get, news_items=[], fx=1.1)
            self.assertAlmostEqual(acct.equity(closes[-1], 1.1), 3000, delta=10)
            acct.save()
            btc.write_report(tmp, acct, bt)
            md = open(os.path.join(tmp, "BTC.md"), encoding="utf-8").read()
            self.assertIn("Just holding bitcoin", md)
            self.assertIn('fill="#000000"', open(os.path.join(tmp, "btc.svg")).read())
            self.assertIn(rec["trend"], (0.0, 0.5, 1.0))
        finally:
            shutil.rmtree(tmp)

    def test_bitcoin_manual_buy_is_kept_apart(self):
        from autotrader import btc
        closes = [60000.0] * 250 + [40000.0] * 20          # downtrend: rule says 0%
        base = dt.date(2026, 4, 1)
        ts = [int((dt.datetime.combine(base + dt.timedelta(days=i), dt.time()) -
                   dt.datetime(1970, 1, 1)).total_seconds()) for i in range(len(closes))]

        def get(url, **kw):
            return {"chart": {"result": [{"timestamp": ts, "meta": {"regularMarketPrice": 40000},
                                          "indicators": {"quote": [{"close": closes}]}}]}}
        tmp = tempfile.mkdtemp()
        try:
            acct = btc.BtcAccount(os.path.join(tmp, "a.json"), 3000, "EUR")
            now = dt.datetime.combine(base + dt.timedelta(days=len(closes)), dt.time(18))
            btc.run_round(acct, now, get=get, news_items=[], fx=1.0, manual_buy=1000)
            q = acct.s["btc"]
            self.assertAlmostEqual(q * 40000, 1000 * (1 - btc.cost_of("BTC-USD") / 2), places=2)
            btc.run_round(acct, now + dt.timedelta(minutes=30), get=get, news_items=[], fx=1.0,
                          manual_buy=1000)
            self.assertEqual(acct.s["btc"], q)                # not sold, not bought twice
            self.assertEqual(len(acct.s["trades"]), 1)
        finally:
            shutil.rmtree(tmp)

    def test_ny_clock(self):
        self.assertEqual(engine.ny_now(dt.datetime(2026, 7, 1, 14, 0)).hour, 10)
        self.assertEqual(engine.ny_now(dt.datetime(2026, 12, 1, 14, 0)).hour, 9)


if __name__ == "__main__":
    unittest.main()

---
name: trader-auto
description: >-
  The Autopilot. A fully automated paper trader that runs by itself on a
  schedule: 11 rule-based strategies (trend, momentum, mean reversion,
  breakouts, risk parity, sector rotation, crypto trend), 9 copy-trading
  strategies built from public disclosures (Congress House and Senate PTRs,
  Nancy Pelosi, SEC Form 4 insider buying and insider clusters, 13F
  holdings of 17 famous funds, Schedule 13D activist stakes, Dataroma
  superinvestors, ARK Invest's daily trades) and a six-seat intraday desk
  (scanner, news checker, entry/exit planner, risk manager, skeptic, desk
  lead; Claude or rules-only). It backtests everything walk-forward after
  costs, gives capital to whatever is working, enforces hard risk limits in
  code and writes a results page. US stocks, ETFs and crypto. Starts with a
  EUR 3,000 built-in paper account; Alpaca paper is optional. Use when the
  user says "trade automatically", "autopilot", "run the strategies",
  "copy other traders", "how is my demo account doing", "backtest all
  strategies", "start the paper account", or "show me the results".
argument-hint: "[backtest | run | desk | tick | status]"
---

# trader-auto

The rest of this pack keeps a human in the loop: every order needs a typed
yes. This skill is the opposite by design. It is for **paper money**: it
decides and trades on its own, on a schedule, so its record can be judged
before anyone thinks about real money. Not financial advice.

`${CLAUDE_SKILL_DIR}` is this folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/auto.py" backtest            # every strategy + the allocator
python3 "${CLAUDE_SKILL_DIR}/auto.py" run --dry-run       # the orders it would place now
python3 "${CLAUDE_SKILL_DIR}/auto.py" run                 # rebalance the paper account
python3 "${CLAUDE_SKILL_DIR}/auto.py" desk                # one day-trading desk meeting
python3 "${CLAUDE_SKILL_DIR}/auto.py" tick                # what the schedule calls
python3 "${CLAUDE_SKILL_DIR}/auto.py" status              # print live/REPORT.md
python3 "${CLAUDE_SKILL_DIR}/auto.py" resume              # clear the drawdown kill switch
```

Standard-library Python 3.8+. `pdftotext` (poppler) is needed for House PTRs.
The `anthropic` package and an API key are optional, for the Claude desk.

## How it decides

1. **Data.** Daily bars from Yahoo Finance (Alpaca market data as fallback)
   for ~90 ETFs, large caps and coins, plus every stock a copied trader bought.
2. **Every strategy runs day by day** from 2017 on the same rules it uses
   live: decide at a close, fill at the next close, pay costs (10 bps a side
   for stocks, 40 bps for crypto). No look-ahead; copy-trades use the
   **disclosure** date, never the trade date.
3. **The allocator** scores each strategy on its own trailing 6- and 12-month
   Sharpe ratio. The best 4 above 0.25 get capital in proportion, max 40%
   each, re-decided weekly. Nothing qualifies: cash. Forward-only sources
   (ARK, Dataroma) get a 5% probation slice until they have 3 months of record.
   The allocator itself is backtested walk-forward and reported.
4. **Risk limits in code:** long only, no leverage, max 20% in one asset, max
   30% in crypto, a 25% drawdown kill switch that sells everything and halts,
   and a 5% daily-loss brake that stops new buying.
5. **The broker:** the built-in paper account (default; any currency, EUR
   3,000 split 2,250 long-term + 750 desk; raising the amounts later deposits the difference, never counted as profit), or Alpaca paper with
   `"broker": "alpaca"` and `ALPACA_API_KEY`/`ALPACA_SECRET_KEY`. Live money
   needs `"alpaca": {"live": true}` **and**
   `TRADER_AUTO_LIVE=I-UNDERSTAND-THIS-IS-REAL-MONEY`. Never set those for the
   user; it is their decision alone.

## The day-trading desk

From the DESK Guide: six seats meet every 30 minutes in market hours.
Scanner (top 30 most-active, volume vs the 10-day average adjusted for time of
day, no stocks under $5, no leveraged ETFs, at most 3 picks), News Checker
(HARD / SOFT / RUMOR / no catalyst), Entry/Exit (limit at most 1% above the
price, stop, target at least 2x the risk), Risk (fails stops over 5%, reward
under 2x, same-sector picks, rumors, the last 30 minutes), Skeptic (defaults
to WAIT), Desk Lead (`TRADES:` + JSON). With `ANTHROPIC_API_KEY` set, the
seats are Claude (`DESK_MODEL`, default `claude-opus-5-5`, web search for the
News Checker and the Skeptic); without it they are fixed rules on Yahoo
headlines. Either way code enforces the money rules: 0.5% of the account at
risk per trade, 10% max per position, never a symbol already held, bracket
exits, flat 20 minutes before the close. `TELEGRAM_BOT_TOKEN` and
`TELEGRAM_CHAT_ID` post fills to a Telegram group.

## Running it on a schedule

`.github/workflows/autotrade.yml` runs `auto.py tick` every 30 minutes on
weekdays (13:05 to 20:35 UTC) and commits `trader-auto/live/` back to the
repo, so the results page updates itself. Optional repository secrets:
`ANTHROPIC_API_KEY`, `DESK_MODEL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
`ALPACA_API_KEY`, `ALPACA_SECRET_KEY`, `SEC_USER_AGENT`. On a public repo the
results and logs are public.

## Reading the results

`trader-auto/live/REPORT.md`: total value, return vs SPY over the same days,
holdings, today's trades, the allocator's split and why, the desk's record
(win rate, expectancy, worst losing streak) and the leaderboard of every
strategy. `DESK.md` has each desk meeting seat by seat. When the user asks how
the demo is doing, read REPORT.md and answer with the total, the return vs
SPY, and what changed since last time.

The bar before real money (from the DESK Guide): 50+ trades over a month or
more, positive expectancy, and beating SPY over the same period. Say plainly
when it is not met. Backtests are hypothetical; disclosures arrive days to
weeks after the trade; most traders lose money.

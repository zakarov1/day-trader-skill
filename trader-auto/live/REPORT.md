# trader-auto results

Updated 2026-12-22 15:45 New York time. Broker: **paper**. Paper money, not financial advice. Live value every 30 minutes: [LIVE.md](LIVE.md).

**Total: €1,003.35 from €1,000.00 (+0.33%)**: long-term strategies €753.50 + day-trading desk €249.85.

## The account (long-term strategies)

| | |
|---|---|
| Started | €750.00 on 2026-12-21 |
| Value now | **€753.50** |
| Return | **+0.47%** |
| S&P 500 (SPY) over the same days | -0.38% |
| Peak | €753.50 |
| Days running | 2 |

Risk mode today: **normal**

![account](account.svg)

## Holdings

| symbol | value (USD) | weight |
|---|---:|---:|
| GOOG | 48.25 | 6.0% |
| PG | 48.03 | 6.0% |
| KO | 48.02 | 6.0% |
| MSFT | 45.77 | 5.7% |
| MA | 41.45 | 5.1% |
| V | 41.28 | 5.1% |
| NVDA | 36.69 | 4.5% |
| AAPL | 28.35 | 3.5% |
| TSM | 25.62 | 3.2% |
| AVGO | 25.61 | 3.2% |
| COST | 25.44 | 3.2% |
| AMZN | 25.39 | 3.1% |
| BRK-B | 25.33 | 3.1% |
| JPM | 25.14 | 3.1% |
| BAC | 24.77 | 3.1% |
| MU | 21.28 | 2.6% |
| PANW | 15.31 | 1.9% |
| PLD | 12.83 | 1.6% |
| PFE | 10.82 | 1.3% |
| META | 10.75 | 1.3% |
| OKTA | 10.72 | 1.3% |
| TSLA | 10.60 | 1.3% |
| TXN | 10.55 | 1.3% |
| INTC | 5.60 | 0.7% |
| cash | 182.95 | 22.7% |

## Trades this run (29)

| side | symbol | USD | price |
|---|---|---:|---:|
| sell | ATEC | 15.76 | 7.886055 |
| sell | BORR | 27.50 | 4.927535 |
| sell | COHR | 14.91 | 248.35576 |
| sell | FLG | 17.44 | 9.245375 |
| sell | LLY | 10.84 | 1321.249045 |
| sell | MAIA | 14.30 | 1.03948 |
| sell | MTDR | 15.46 | 44.727625 |
| sell | PROK | 14.40 | 1.189405 |
| sell | SIF | 17.99 | 31.874055 |
| sell | SPTX | 16.26 | 21.70914 |
| sell | TFIN | 11.35 | 49.545215 |
| sell | TLSI | 13.51 | 1.999 |
| sell | TMC | 16.32 | 2.05897 |
| sell | TSM | 10.89 | 346.916455 |
| sell | VDTA | 18.03 | 3.988005 |
| sell | ZVIA | 12.28 | 1.01949 |
| buy | AAPL | 12.29 | 341.71077 |
| buy | AMZN | 25.42 | 272.966415 |
| buy | AVGO | 9.74 | 389.13447 |
| buy | GOOG | 48.30 | 286.16301 |
| buy | INTC | 5.61 | 56.898435 |
| buy | KO | 12.08 | 93.336645 |
| buy | MA | 16.09 | 669.97482 |
| buy | MSFT | 17.18 | 459.139455 |
| buy | MU | 10.91 | 774.301957 |
| buy | NVDA | 21.47 | 134.997465 |
| buy | PANW | 15.32 | 493.12644 |
| buy | PG | 6.80 | 174.056985 |
| buy | V | 15.94 | 438.93936 |

## Day-trading desk (six seats, from the DESK Guide)

Sleeve started at €250.00, now **€249.85**. Rounds held: 4 (last: 2026-12-22 15:45, mode flatten).

No closed trades yet. Most rounds should end with no trade.

Real-money bar (50+ trades, positive expectancy, beats SPY): **not met**.

Full meeting transcripts: [DESK.md](DESK.md).

## Where the money goes (allocator)

Each strategy is scored on its own last 6 and 12 months (Sharpe ratio, after costs). The best 4 above 0.25 get capital in proportion to their score, max 40% each. Re-decided every week.

| strategy | share | score | holds |
|---|---:|---:|---|
| copy_congress | 36% | 0.87 | MSFT 13%, TSM 9%, NVDA 9%, AVGO 9%, PG 7%, KO 7% |
| low_volatility | 29% | 0.70 | BRK-B 12%, KO 12%, PG 12%, COST 12%, V 12%, JPM 12% |
| copy_13f_funds | 18% | 0.44 | GOOG 20%, AMZN 17%, META 10%, MA 9%, V 9%, NVDA 8% |
| rsi2_reversion | 18% | 0.44 | cash |

## Backtest since 2019-01-02 (walk-forward, after costs)

The allocator itself, run day by day on past data only: CAGR **+12.3%**, Sharpe **0.93**, max drawdown **-18.9%**, last 12 months **+6.8%**.

![backtest](backtest.svg)

| strategy | type | CAGR | Sharpe | max DD | last 12m | score now | share |
|---|---|---:|---:|---:|---:|---:|---:|
| copy_13f_funds | copy | +27.0% | 1.29 | -20.8% | +5.7% | 0.44 | 18% |
| copy_congress | copy | +23.1% | 1.19 | -22.5% | +25.1% | 0.87 | 36% |
| donchian_breakout | rules | +8.7% | 1.01 | -14.7% | -1.8% | -0.91 | 0% |
| low_volatility | rules | +15.2% | 0.99 | -26.6% | +6.6% | 0.70 | 29% |
| benchmark_spy | rules | +16.2% | 0.87 | -33.7% | +9.7% | 0.39 | 0% |
| stock_momentum | rules | +25.3% | 0.85 | -45.8% | +38.4% | -0.33 | 0% |
| tsmom_12m | rules | +6.3% | 0.81 | -18.5% | +4.2% | -0.01 | 0% |
| risk_parity | rules | +6.1% | 0.81 | -18.0% | +1.8% | -0.24 | 0% |
| crypto_trend | rules | +19.0% | 0.70 | -47.9% | -33.2% | -1.46 | 0% |
| sector_rotation | rules | +10.9% | 0.70 | -22.1% | +13.7% | 0.08 | 0% |
| trend_sma | rules | +5.3% | 0.68 | -13.8% | -1.7% | -0.91 | 0% |
| copy_insiders | copy | +10.1% | 0.53 | -23.3% | -3.6% | -0.25 | 0% |
| dual_momentum | rules | +7.9% | 0.51 | -33.7% | -0.0% | -0.35 | 0% |
| rsi2_reversion | rules | +3.5% | 0.40 | -10.2% | +8.9% | 0.44 | 18% |
| copy_pelosi | copy | +3.9% | 0.31 | -25.2% | -5.6% | -0.08 | 0% |
| copy_activists | copy | +1.2% | 0.16 | -32.3% | +1.8% | 0.19 | 0% |
| copy_insider_clusters | copy | -5.8% | -0.18 | -28.8% | -15.9% | -0.64 | 0% |

Copy-trading sources this run (events found): activists_13d 24, ark 0, congress_house 16077, congress_senate 3116, funds_13f 254, insiders 10000, superinvestors 0.

## What each strategy does

- **benchmark_spy**: Buy and hold the S&P 500 (SPY). The bar everything else must beat.
- **copy_13f_funds**: Consensus of the latest 13F holdings of 17 famous funds (Buffett, Ackman, Burry, Tepper, Druckenmiller...), from each filing date.
- **copy_activists**: New 5%+ activist stakes (Schedule 13D) by Icahn, Elliott, Starboard, Trian, ValueAct and others, held 180 days.
- **copy_congress**: Stocks members of Congress disclosed buying (House + Senate PTRs), held 90 days after disclosure or until they disclose a sale.
- **copy_insider_clusters**: Stocks where 2+ different insiders bought in the last 60 days (cluster buying).
- **copy_insiders**: Open-market insider purchases of $100k+ (SEC Form 4), held 90 days after the filing.
- **copy_pelosi**: Nancy Pelosi's disclosed stock buys, held 180 days or until a disclosed sale.
- **crypto_trend**: Crypto trend: hold coins whose 20-day average is above the 100-day, inverse-volatility weighted, 40% vol target.
- **donchian_breakout**: Turtle-style breakout: enter on a new 55-day high, exit on a 20-day low, sized by inverse volatility. ETFs, mega caps and crypto.
- **dual_momentum**: Dual momentum: hold whichever of US stocks (SPY) or international (EFA) has the higher 12-month return, if it beats T-bills; else bonds (IEF).
- **low_volatility**: Defensive equities: the 8 least volatile large caps, equal weight.
- **risk_parity**: All-weather style: stocks, long bonds, mid bonds, gold and commodities, each sized to contribute equal volatility.
- **rsi2_reversion**: Short-term mean reversion: buy index and sector ETFs above their 200-day average after RSI(2) drops under 10; sell when price closes above the 5-day average or after 10 days.
- **sector_rotation**: Sector rotation: the 3 US sector ETFs with the best 3-month return, only while SPY is above its 200-day average; else short bonds.
- **stock_momentum**: Stock momentum: the 5 large caps with the best 6-month return (skipping the last month), only while SPY is above its 200-day average.
- **trend_sma**: Multi-asset trend: hold ETFs and crypto trading above their 200-day average with the 50-day above the 200-day, sized by inverse volatility.
- **tsmom_12m**: Time-series momentum: hold every asset whose 12-month return is positive, inverse-volatility weighted, 10% vol target.

Backtests are hypothetical. Copy-trading uses disclosure dates, which arrive days to weeks after the original trade. Past results do not predict future results.

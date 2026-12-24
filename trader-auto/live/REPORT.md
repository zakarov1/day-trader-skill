# trader-auto results

Updated 2026-12-24 12:30 New York time. Broker: **paper**. Paper money, not financial advice. Live value every 30 minutes: [LIVE.md](LIVE.md).

**Total: €3,013.01 from €3,000.00 (+0.43%)**: long-term strategies €2,259.47 + day-trading desk €753.54.

## The account (long-term strategies)

| | |
|---|---|
| Started | €2,250.00 on 2026-12-21 |
| Value now | **€2,259.47** |
| Return | **+0.42%** |
| S&P 500 (SPY) over the same days | +1.13% |
| Peak | €2,259.47 |
| Days running | 3 |

Risk mode today: **normal**

![account](account.svg)

## Holdings

| symbol | value (USD) | weight |
|---|---:|---:|
| PG | 176.56 | 7.3% |
| MA | 164.50 | 6.8% |
| V | 163.87 | 6.8% |
| KO | 161.69 | 6.7% |
| NVDA | 130.83 | 5.4% |
| MSFT | 117.51 | 4.9% |
| COST | 117.06 | 4.8% |
| JPM | 117.06 | 4.8% |
| BRK-B | 117.06 | 4.8% |
| BAC | 117.06 | 4.8% |
| GOOG | 109.11 | 4.5% |
| AMZN | 95.33 | 3.9% |
| AAPL | 93.79 | 3.9% |
| AVGO | 59.50 | 2.5% |
| META | 56.58 | 2.3% |
| PANW | 50.45 | 2.1% |
| PLD | 50.45 | 2.1% |
| TSM | 44.63 | 1.8% |
| PFE | 44.62 | 1.8% |
| OKTA | 44.62 | 1.8% |
| TSLA | 44.62 | 1.8% |
| TXN | 44.62 | 1.8% |
| HD | 44.61 | 1.8% |
| LLY | 44.61 | 1.8% |
| MU | 21.11 | 0.9% |
| INTC | 21.02 | 0.9% |
| AXP | 18.54 | 0.8% |
| UBER | 17.15 | 0.7% |
| cash | 131.81 | 5.4% |

## Trades this run (27)

| side | symbol | USD | price |
|---|---|---:|---:|
| buy | AAPL | 65.24 | 344.942385 |
| buy | AMZN | 69.97 | 273.446655 |
| buy | AVGO | 33.21 | 399.9999 |
| buy | AXP | 18.56 | 306.688267 |
| buy | BAC | 91.92 | 47.428702 |
| buy | BRK-B | 91.67 | 587.743725 |
| buy | COST | 91.61 | 1052.035755 |
| buy | GOOG | 60.55 | 288.329093 |
| buy | HD | 44.65 | 333.116475 |
| buy | INTC | 15.38 | 57.46872 |
| buy | JPM | 91.66 | 311.925885 |
| buy | KO | 113.39 | 94.08702 |
| buy | LLY | 44.65 | 1346.277803 |
| buy | MA | 122.32 | 683.80173 |
| buy | META | 45.82 | 736.117875 |
| buy | MSFT | 71.36 | 463.726747 |
| buy | NVDA | 92.29 | 142.141035 |
| buy | OKTA | 33.74 | 230.290087 |
| buy | PANW | 34.97 | 499.814782 |
| buy | PFE | 33.63 | 26.750368 |
| buy | PG | 128.13 | 175.977945 |
| buy | PLD | 37.33 | 133.12653 |
| buy | TSLA | 33.99 | 394.692248 |
| buy | TSM | 18.84 | 349.824825 |
| buy | TXN | 33.99 | 294.912382 |
| buy | UBER | 17.17 | 61.575772 |
| buy | V | 121.94 | 447.12345 |

## Day-trading desk (six seats, from the DESK Guide)

Sleeve started at €750.00, now **€753.54**. Rounds held: 7 (last: 2026-12-24 12:30, mode flatten).

Closed trades **2**, win rate **50%**, average win $7.56, average loss $3.43, expectancy **$2.07** a trade, worst losing streak 1, total P&L $4.13.

Real-money bar (50+ trades, positive expectancy, beats SPY): **not met**.

| closed | P&L USD | R | exit | when |
|---|---:|---:|---|---|
| ANT | +7.56 | +2.35 | carried overnight, closed at the open | 2026-12-24 12:30 |
| MP | -3.43 | -1.02 | stop | 2026-12-23 10:35 |

Full meeting transcripts: [DESK.md](DESK.md).

## Where the money goes (allocator)

Each strategy is scored on its own last 6 and 12 months (Sharpe ratio, after costs). The best 4 above 0.25 get capital in proportion to their score, max 40% each. Re-decided every week.

| strategy | share | score | holds |
|---|---:|---:|---|
| low_volatility | 33% | 0.90 | BRK-B 12%, KO 12%, PG 12%, COST 12%, V 12%, JPM 12% |
| copy_congress | 29% | 0.78 | NVDA 11%, MSFT 11%, PG 7%, AVGO 7%, AAPL 7%, PLD 6% |
| copy_13f_funds | 19% | 0.52 | GOOG 20%, AMZN 17%, META 10%, MA 9%, V 9%, NVDA 8% |
| rsi2_reversion | 13% | 0.36 | cash |
| copy_ark | 5% | new | cash |

## Backtest since 2019-01-02 (walk-forward, after costs)

The allocator itself, run day by day on past data only: CAGR **+14.1%**, Sharpe **0.94**, max drawdown **-22.5%**, last 12 months **+5.1%**.

![backtest](backtest.svg)

| strategy | type | CAGR | Sharpe | max DD | last 12m | score now | share |
|---|---|---:|---:|---:|---:|---:|---:|
| copy_13f_funds | copy | +26.8% | 1.29 | -21.0% | +4.9% | 0.52 | 19% |
| copy_congress | copy | +19.6% | 1.06 | -21.9% | +22.6% | 0.78 | 29% |
| donchian_breakout | rules | +8.7% | 1.02 | -14.7% | -2.6% | -0.99 | 0% |
| low_volatility | rules | +15.3% | 1.00 | -26.6% | +8.5% | 0.90 | 33% |
| benchmark_spy | rules | +16.2% | 0.87 | -33.7% | +8.4% | 0.37 | 0% |
| stock_momentum | rules | +25.2% | 0.85 | -45.8% | +31.3% | -0.49 | 0% |
| tsmom_12m | rules | +6.3% | 0.82 | -18.5% | +3.7% | -0.04 | 0% |
| risk_parity | rules | +6.1% | 0.81 | -18.0% | +1.3% | -0.35 | 0% |
| crypto_trend | rules | +18.9% | 0.70 | -47.9% | -33.2% | -1.46 | 0% |
| sector_rotation | rules | +10.9% | 0.70 | -22.1% | +10.8% | -0.02 | 0% |
| copy_insiders | copy | +27.6% | 0.69 | -31.0% | +28.4% | -0.20 | 0% |
| trend_sma | rules | +5.4% | 0.69 | -13.8% | -1.8% | -0.88 | 0% |
| dual_momentum | rules | +8.0% | 0.52 | -33.7% | +0.2% | -0.28 | 0% |
| rsi2_reversion | rules | +3.5% | 0.41 | -10.2% | +6.7% | 0.36 | 13% |
| copy_pelosi | copy | +3.9% | 0.31 | -25.2% | -6.0% | -0.15 | 0% |
| copy_activists | copy | +1.2% | 0.16 | -32.3% | +1.1% | 0.15 | 0% |
| copy_ark | copy | +0.0% | 0.00 | +0.0% | +0.0% | - | 5% |
| copy_insider_clusters | copy | -22.2% | -1.12 | -48.3% | -40.3% | -2.34 | 0% |

Copy-trading sources this run (events found): activists_13d 24, ark 2, congress_house 19139, congress_senate 3148, funds_13f 254, insiders 10000, superinvestors 0.

No price data for: PXD.

## What each strategy does

- **benchmark_spy**: Buy and hold the S&P 500 (SPY). The bar everything else must beat.
- **copy_13f_funds**: Consensus of the latest 13F holdings of 17 famous funds (Buffett, Ackman, Burry, Tepper, Druckenmiller...), from each filing date.
- **copy_activists**: New 5%+ activist stakes (Schedule 13D) by Icahn, Elliott, Starboard, Trian, ValueAct and others, held 180 days.
- **copy_ark**: What Cathie Wood's ARK ETFs added in the last 30 days (from their daily holdings files).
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

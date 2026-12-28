# trader-auto results

Updated 2026-12-28 14:36 New York time. Broker: **paper**. Paper money, not financial advice. Live value every 30 minutes: [LIVE.md](LIVE.md).

**Total: €3,039.98 from €3,000.00 (+1.33%)**: long-term strategies €2,266.65 + day-trading desk €773.34.

## The account (long-term strategies)

| | |
|---|---|
| Started | €2,250.00 on 2026-12-21 |
| Value now | **€2,266.65** |
| Return | **+0.74%** |
| S&P 500 (SPY) over the same days | +1.02% |
| Peak | €2,266.65 |
| Days running | 4 |

Risk mode today: **normal**

![account](account.svg)

## Holdings

| symbol | value (USD) | weight |
|---|---:|---:|
| PG | 176.58 | 7.3% |
| MA | 164.72 | 6.8% |
| V | 164.11 | 6.8% |
| KO | 163.47 | 6.8% |
| NVDA | 130.03 | 5.4% |
| MSFT | 117.85 | 4.9% |
| BRK-B | 117.69 | 4.9% |
| COST | 117.61 | 4.9% |
| JPM | 116.95 | 4.8% |
| BAC | 116.51 | 4.8% |
| GOOG | 108.50 | 4.5% |
| AMZN | 95.65 | 4.0% |
| AAPL | 93.71 | 3.9% |
| TSM | 69.42 | 2.9% |
| AVGO | 59.74 | 2.5% |
| META | 56.13 | 2.3% |
| PLD | 50.56 | 2.1% |
| PANW | 50.53 | 2.1% |
| OKTA | 44.86 | 1.9% |
| LLY | 44.76 | 1.8% |
| PFE | 44.67 | 1.8% |
| TXN | 44.57 | 1.8% |
| HD | 44.47 | 1.8% |
| TSLA | 43.47 | 1.8% |
| MU | 32.82 | 1.4% |
| KLAR | 24.93 | 1.0% |
| INTC | 21.19 | 0.9% |
| AXP | 18.58 | 0.8% |
| UBER | 17.02 | 0.7% |
| cash | 69.25 | 2.9% |

## Trades this run (3)

| side | symbol | USD | price |
|---|---|---:|---:|
| buy | KLAR | 24.95 | 14.742367 |
| buy | MU | 12.38 | 744.372 |
| buy | TSM | 25.23 | 346.523175 |

## Day-trading desk (six seats, from the DESK Guide)

Sleeve started at €750.00, now **€773.34**. Rounds held: 19 (last: 2026-12-28 14:36, mode rules).

Closed trades **6**, win rate **50%**, average win $11.99, average loss $4.99, expectancy **$3.50** a trade, worst losing streak 1, total P&L $21.00.

Real-money bar (50+ trades, positive expectancy, beats SPY): **not met**.

| open | invested USD | entry | stop | target | why |
|---|---:|---:|---:|---:|---|
| MP | 321.62 | 42.55 | 41.25 | 45.34 | SOFT news, volume 2.6x |

| closed | P&L USD | R | exit | when |
|---|---:|---:|---|---|
| USAR | +20.34 | +2.16 | target | 2026-12-28 14:36 |
| MSTR | -7.30 | -1.45 | carried overnight, closed at the open | 2026-12-28 09:36 |
| USAR | +8.08 | +0.87 | carried overnight, closed at the open | 2026-12-28 09:36 |
| MP | -4.25 | -0.40 | carried overnight, closed at the open | 2026-12-28 09:36 |
| ANT | +7.56 | +2.35 | carried overnight, closed at the open | 2026-12-24 12:30 |
| MP | -3.43 | -1.02 | stop | 2026-12-23 10:35 |

Full meeting transcripts: [DESK.md](DESK.md).

## Where the money goes (allocator)

Each strategy is scored on its own last 6 and 12 months (Sharpe ratio, after costs). The best 4 above 0.25 get capital in proportion to their score, max 40% each. Re-decided every week.

| strategy | share | score | holds |
|---|---:|---:|---|
| low_volatility | 40% | 0.89 | BRK-B 12%, KO 12%, PG 12%, COST 12%, V 12%, JPM 12% |
| copy_congress | 33% | 0.73 | NVDA 11%, MSFT 11%, PG 7%, AVGO 7%, AAPL 7%, PLD 6% |
| copy_13f_funds | 23% | 0.51 | GOOG 20%, AMZN 17%, META 10%, MA 9%, V 9%, NVDA 8% |
| copy_ark | 5% | new | TSM 20%, KLAR 20% |

## Backtest since 2019-01-02 (walk-forward, after costs)

The allocator itself, run day by day on past data only: CAGR **+15.5%**, Sharpe **0.87**, max drawdown **-27.3%**, last 12 months **+5.5%**.

![backtest](backtest.svg)

| strategy | type | CAGR | Sharpe | max DD | last 12m | score now | share |
|---|---|---:|---:|---:|---:|---:|---:|
| copy_13f_funds | copy | +27.1% | 1.30 | -21.0% | +4.9% | 0.51 | 23% |
| copy_congress | copy | +19.8% | 1.07 | -21.9% | +22.6% | 0.73 | 33% |
| donchian_breakout | rules | +8.7% | 1.02 | -14.7% | -2.9% | -1.02 | 0% |
| low_volatility | rules | +15.5% | 1.00 | -26.6% | +9.6% | 0.89 | 40% |
| benchmark_spy | rules | +16.3% | 0.88 | -33.7% | +8.8% | 0.47 | 0% |
| stock_momentum | rules | +25.2% | 0.85 | -45.8% | +31.0% | -0.40 | 0% |
| tsmom_12m | rules | +6.4% | 0.82 | -18.5% | +3.8% | -0.00 | 0% |
| risk_parity | rules | +6.1% | 0.81 | -18.0% | +0.9% | -0.36 | 0% |
| copy_insiders | copy | +30.5% | 0.74 | -30.8% | +30.8% | -0.18 | 0% |
| crypto_trend | rules | +18.9% | 0.70 | -47.9% | -33.2% | -1.46 | 0% |
| sector_rotation | rules | +10.9% | 0.70 | -22.1% | +10.4% | 0.07 | 0% |
| trend_sma | rules | +5.5% | 0.69 | -13.8% | -1.5% | -0.76 | 0% |
| dual_momentum | rules | +8.1% | 0.52 | -33.7% | +0.4% | -0.17 | 0% |
| rsi2_reversion | rules | +3.4% | 0.40 | -10.2% | +6.6% | 0.36 | 0% |
| copy_pelosi | copy | +3.7% | 0.30 | -25.2% | -7.2% | -0.20 | 0% |
| copy_activists | copy | +1.2% | 0.16 | -32.3% | +2.2% | 0.22 | 0% |
| copy_ark | copy | +0.0% | 0.00 | +0.0% | +0.0% | - | 5% |
| copy_insider_clusters | copy | -21.3% | -1.05 | -47.5% | -40.3% | -2.31 | 0% |

Copy-trading sources this run (events found): activists_13d 24, ark 2, congress_house 19140, congress_senate 3163, funds_13f 254, insiders 10000, superinvestors 0.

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

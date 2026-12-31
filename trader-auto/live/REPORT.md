# trader-auto results

Updated 2026-12-31 14:35 New York time. Broker: **paper**. Paper money, not financial advice. Live value every 30 minutes: [LIVE.md](LIVE.md).

**Total: €2,958.55 from €3,000.00 (-1.38%)**: long-term strategies €2,236.25 + day-trading desk €722.30.

## The account (long-term strategies)

| | |
|---|---|
| Started | €2,250.00 on 2026-12-21 |
| Value now | **€2,236.25** |
| Return | **-0.61%** |
| S&P 500 (SPY) over the same days | -1.44% |
| Peak | €2,266.65 |
| Days running | 7 |

Risk mode today: **normal**

![account](account.svg)

## Holdings

| symbol | value (USD) | weight |
|---|---:|---:|
| PG | 239.60 | 10.1% |
| KO | 224.71 | 9.5% |
| COST | 176.59 | 7.5% |
| BAC | 175.81 | 7.4% |
| BRK-B | 175.64 | 7.4% |
| JPM | 175.32 | 7.4% |
| MA | 174.09 | 7.4% |
| V | 141.36 | 6.0% |
| NVDA | 106.74 | 4.5% |
| MSFT | 99.51 | 4.2% |
| TSM | 67.53 | 2.9% |
| PLD | 66.75 | 2.8% |
| AAPL | 66.39 | 2.8% |
| AVGO | 66.12 | 2.8% |
| PFE | 60.11 | 2.5% |
| LLY | 59.94 | 2.5% |
| TSLA | 59.67 | 2.5% |
| HD | 59.04 | 2.5% |
| PANW | 55.69 | 2.4% |
| OKTA | 48.36 | 2.0% |
| TXN | 42.58 | 1.8% |
| KLAR | 23.95 | 1.0% |
| cash | 0.00 | 0.0% |

## Trades this run (0)

None.

## Day-trading desk (six seats, from the DESK Guide)

Sleeve started at €750.00, now **€722.30**. Rounds held: 57 (last: 2026-12-31 14:35, mode rules).

Closed trades **18**, win rate **33%**, average win $7.72, average loss $6.67, expectancy **$-1.87** a trade, worst losing streak 8, total P&L $-33.75.

Real-money bar (50+ trades, positive expectancy, beats SPY): **not met**.

| open | invested USD | entry | stop | target | why |
|---|---:|---:|---:|---:|---|
| FCX | 315.59 | 57.05 | 55.39 | 60.60 | SOFT news, volume 13.1x |

| closed | P&L USD | R | exit | when |
|---|---:|---:|---|---|
| MSTR | -6.01 | -1.03 | stop | 2026-12-31 11:06 |
| IONQ | +3.77 | +0.96 | end-of-day flatten | 2026-12-30 15:35 |
| BB | +4.90 | +0.54 | end-of-day flatten | 2026-12-30 15:35 |
| S | +1.69 | +0.21 | end-of-day flatten | 2026-12-30 15:35 |
| IONQ | -10.27 | -1.02 | stop | 2026-12-29 11:36 |
| USAR | -10.14 | -1.02 | stop | 2026-12-29 11:36 |
| RGTI | -4.53 | -1.02 | stop | 2026-12-29 11:06 |
| RGTI | -10.47 | -1.02 | stop | 2026-12-29 10:36 |
| IREN | -5.37 | -1.02 | stop | 2026-12-29 10:05 |
| IONQ | -10.30 | -1.02 | stop | 2026-12-29 10:05 |
| USAR | -3.91 | -0.37 | end-of-day flatten | 2026-12-28 15:36 |
| MP | -4.11 | -0.39 | end-of-day flatten | 2026-12-28 15:36 |
| USAR | +20.34 | +2.16 | target | 2026-12-28 14:36 |
| MSTR | -7.30 | -1.45 | carried overnight, closed at the open | 2026-12-28 09:36 |
| USAR | +8.08 | +0.87 | carried overnight, closed at the open | 2026-12-28 09:36 |

Full meeting transcripts: [DESK.md](DESK.md).

## Where the money goes (allocator)

Each strategy is scored on its own last 6 and 12 months (Sharpe ratio, after costs). The best 4 above 0.25 get capital in proportion to their score, max 40% each. Re-decided every week.

| strategy | share | score | holds |
|---|---:|---:|---|
| low_volatility | 45% | 0.85 | BRK-B 12%, KO 12%, PG 12%, COST 12%, V 12%, JPM 12% |
| copy_congress | 31% | 0.59 | NVDA 11%, MSFT 11%, PG 7%, AVGO 7%, AAPL 7%, PLD 6% |
| rsi2_reversion | 19% | 0.36 | cash |
| copy_ark | 5% | new | TSM 20%, KLAR 20% |

## Backtest since 2019-01-02 (walk-forward, after costs)

The allocator itself, run day by day on past data only: CAGR **+16.7%**, Sharpe **0.93**, max drawdown **-24.3%**, last 12 months **+8.5%**.

![backtest](backtest.svg)

| strategy | type | CAGR | Sharpe | max DD | last 12m | score now | share |
|---|---|---:|---:|---:|---:|---:|---:|
| copy_13f_funds | copy | +26.1% | 1.26 | -21.0% | +2.3% | 0.16 | 0% |
| copy_congress | copy | +19.5% | 1.06 | -21.9% | +21.3% | 0.59 | 31% |
| donchian_breakout | rules | +8.5% | 1.00 | -14.7% | -3.4% | -1.16 | 0% |
| low_volatility | rules | +15.3% | 1.00 | -26.6% | +8.4% | 0.85 | 45% |
| benchmark_spy | rules | +16.1% | 0.87 | -33.7% | +7.2% | 0.21 | 0% |
| stock_momentum | rules | +25.2% | 0.85 | -45.8% | +28.9% | -0.45 | 0% |
| tsmom_12m | rules | +6.3% | 0.81 | -18.5% | +3.0% | -0.13 | 0% |
| risk_parity | rules | +5.9% | 0.79 | -18.0% | -0.0% | -0.54 | 0% |
| crypto_trend | rules | +18.9% | 0.70 | -47.9% | -33.2% | -1.46 | 0% |
| sector_rotation | rules | +10.9% | 0.70 | -22.1% | +10.2% | -0.06 | 0% |
| trend_sma | rules | +5.4% | 0.69 | -13.8% | -2.2% | -0.86 | 0% |
| dual_momentum | rules | +8.0% | 0.52 | -33.7% | -0.7% | -0.42 | 0% |
| rsi2_reversion | rules | +3.4% | 0.40 | -10.2% | +6.6% | 0.36 | 19% |
| copy_pelosi | copy | +3.6% | 0.29 | -25.2% | -7.5% | -0.28 | 0% |
| copy_activists | copy | +1.2% | 0.16 | -32.3% | +3.0% | 0.27 | 0% |
| copy_insiders | copy | -1.9% | 0.04 | -31.5% | -21.6% | -1.53 | 0% |
| copy_insider_clusters | copy | -22.3% | -1.05 | -48.9% | -34.4% | -2.22 | 0% |
| copy_ark | copy | -56.3% | -19.41 | -1.0% | -1.0% | - | 5% |

Copy-trading sources this run (events found): activists_13d 24, ark 3, congress_house 19141, congress_senate 3163, funds_13f 254, insiders 10000, superinvestors 0.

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

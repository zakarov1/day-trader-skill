# trader-auto results

Updated 2026-12-21 12:33 New York time. Broker: **paper**. Paper money, not financial advice.

**Total: €999.40 from €1,000.00 (-0.06%)**: long-term strategies €749.39 + day-trading desk €250.01.

## The account (long-term strategies)

| | |
|---|---|
| Started | €750.00 on 2026-12-21 |
| Value now | **€749.39** |
| Return | **-0.08%** |
| Peak | €750.00 |
| Days running | 1 |

Risk mode today: **normal**

## Holdings

| symbol | value (USD) | weight |
|---|---:|---:|
| PG | 41.01 | 5.1% |
| TSM | 37.43 | 4.7% |
| KO | 35.67 | 4.4% |
| MSFT | 28.79 | 3.6% |
| BORR | 27.15 | 3.4% |
| BAC | 24.97 | 3.1% |
| JPM | 24.97 | 3.1% |
| V | 24.97 | 3.1% |
| BRK-B | 24.97 | 3.1% |
| COST | 24.97 | 3.1% |
| MA | 24.97 | 3.1% |
| FLG | 17.72 | 2.2% |
| COHR | 17.03 | 2.1% |
| TMC | 16.61 | 2.1% |
| VDTA | 16.18 | 2.0% |
| AAPL | 16.04 | 2.0% |
| AVGO | 16.04 | 2.0% |
| NVDA | 16.04 | 2.0% |
| ATEC | 15.80 | 2.0% |
| SPTX | 15.58 | 1.9% |
| TLSI | 15.18 | 1.9% |
| MTDR | 15.10 | 1.9% |
| MAIA | 14.45 | 1.8% |
| PROK | 13.92 | 1.7% |
| PLD | 12.79 | 1.6% |
| SIF | 12.18 | 1.5% |
| ZVIA | 11.68 | 1.5% |
| TFIN | 11.58 | 1.4% |
| LLY | 10.69 | 1.3% |
| META | 10.69 | 1.3% |
| MU | 10.69 | 1.3% |
| OKTA | 10.69 | 1.3% |
| PFE | 10.69 | 1.3% |
| TSLA | 10.69 | 1.3% |
| TXN | 10.69 | 1.3% |
| cash | 152.98 | 19.1% |

## Trades this run (35)

| side | symbol | USD | price |
|---|---|---:|---:|
| buy | AAPL | 16.06 | 341.01042 |
| buy | ATEC | 15.81 | 7.908952 |
| buy | AVGO | 16.06 | 392.89635 |
| buy | BAC | 25.00 | 46.958467 |
| buy | BORR | 27.18 | 4.867432 |
| buy | BRK-B | 25.00 | 576.14793 |
| buy | COHR | 17.05 | 283.891875 |
| buy | COST | 25.00 | 1028.989237 |
| buy | FLG | 17.74 | 9.399697 |
| buy | JPM | 25.00 | 305.662755 |
| buy | KO | 35.70 | 92.596275 |
| buy | LLY | 10.70 | 1304.380864 |
| buy | MA | 25.00 | 659.344507 |
| buy | MAIA | 14.46 | 1.050525 |
| buy | META | 10.70 | 728.48406 |
| buy | MSFT | 28.82 | 462.105937 |
| buy | MTDR | 15.11 | 43.696837 |
| buy | MU | 10.70 | 797.47854 |
| buy | NVDA | 16.06 | 142.116022 |
| buy | OKTA | 10.70 | 225.59274 |
| buy | PFE | 10.70 | 25.962975 |
| buy | PG | 41.05 | 173.136525 |
| buy | PLD | 12.80 | 129.434685 |
| buy | PROK | 13.94 | 1.150575 |
| buy | SIF | 12.19 | 21.59079 |
| buy | SPTX | 15.59 | 20.800395 |
| buy | TFIN | 11.59 | 50.575275 |
| buy | TLSI | 15.19 | 2.246122 |
| buy | TMC | 16.62 | 2.096048 |
| buy | TSLA | 10.70 | 395.860832 |
| buy | TSM | 37.46 | 355.907865 |
| buy | TXN | 10.70 | 295.88787 |
| buy | V | 25.00 | 432.331057 |
| buy | VDTA | 16.20 | 3.58179 |
| buy | ZVIA | 11.69 | 0.970085 |

## Day-trading desk (six seats, from the DESK Guide)

Sleeve started at €250.00, now **€250.01**. Rounds held: 1 (last: 2026-12-21 12:33, mode rules).

No closed trades yet. Most rounds should end with no trade.

Real-money bar (50+ trades, positive expectancy, beats SPY): **not met**.

Full meeting transcripts: [DESK.md](DESK.md).

## Where the money goes (allocator)

Each strategy is scored on its own last 6 and 12 months (Sharpe ratio, after costs). The best 4 above 0.25 get capital in proportion to their score, max 40% each. Re-decided every week.

| strategy | share | score | holds |
|---|---:|---:|---|
| copy_insiders | 29% | 0.89 | BORR 11%, FLG 8%, COHR 7%, TMC 7%, VDTA 7%, TSM 7% |
| copy_congress | 27% | 0.82 | MSFT 13%, TSM 10%, PG 7%, NVDA 7%, AVGO 7%, AAPL 7% |
| low_volatility | 25% | 0.76 | BRK-B 12%, KO 12%, PG 12%, COST 12%, V 12%, JPM 12% |
| rsi2_reversion | 19% | 0.57 | cash |

## Backtest since 2019-01-02 (walk-forward, after costs)

The allocator itself, run day by day on past data only: CAGR **+11.6%**, Sharpe **0.90**, max drawdown **-19.8%**, last 12 months **+9.1%**.

![backtest](backtest.svg)

| strategy | type | CAGR | Sharpe | max DD | last 12m | score now | share |
|---|---|---:|---:|---:|---:|---:|---:|
| copy_congress | copy | +21.7% | 1.15 | -22.7% | +28.2% | 0.82 | 27% |
| donchian_breakout | rules | +8.6% | 1.01 | -14.7% | -1.7% | -1.03 | 0% |
| low_volatility | rules | +15.2% | 0.99 | -26.6% | +6.1% | 0.76 | 25% |
| copy_insiders | copy | +22.5% | 0.93 | -27.1% | +13.9% | 0.89 | 29% |
| benchmark_spy | rules | +16.1% | 0.87 | -33.7% | +9.9% | 0.28 | 0% |
| stock_momentum | rules | +25.3% | 0.85 | -45.8% | +44.1% | -0.42 | 0% |
| risk_parity | rules | +6.2% | 0.82 | -18.0% | +2.5% | -0.16 | 0% |
| tsmom_12m | rules | +6.3% | 0.81 | -18.5% | +4.5% | -0.05 | 0% |
| crypto_trend | rules | +19.0% | 0.70 | -47.9% | -33.2% | -1.46 | 0% |
| sector_rotation | rules | +10.9% | 0.70 | -22.1% | +15.3% | -0.05 | 0% |
| trend_sma | rules | +5.4% | 0.68 | -13.8% | -1.2% | -0.94 | 0% |
| copy_insider_clusters | copy | +12.7% | 0.59 | -22.2% | +8.7% | 0.43 | 0% |
| dual_momentum | rules | +7.8% | 0.50 | -33.7% | -0.3% | -0.51 | 0% |
| rsi2_reversion | rules | +3.5% | 0.41 | -10.2% | +10.2% | 0.57 | 19% |
| copy_pelosi | copy | +3.9% | 0.31 | -25.2% | -5.3% | -0.11 | 0% |

Copy-trading sources this run (events found): activists_13d 0, ark 0, congress_house 16012, congress_senate 2884, funds_13f 0, insiders 10000, superinvestors 0.

## What each strategy does

- **benchmark_spy**: Buy and hold the S&P 500 (SPY). The bar everything else must beat.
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

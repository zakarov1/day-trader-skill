# Bitcoin demo account

Paper money, separate from the stock demo. Trades only bitcoin, every 30 minutes, day and night, weekends included. No borrowing: at most 100% in bitcoin.

**€2,990.74** at 2027-01-01 21:00 UTC (started with €3,000.00 on 2027-01-01 15:37 UTC: **-0.31%**, -€9.26).
Just holding bitcoin from the same moment: **€2,992.28** (-0.26%).

Now: 33% in bitcoin at $48,789. Trend says 0%, news: none.


## Manual buy (your choice, outside the rule)

Bought 0.021428 BTC at $49,146 on 2027-01-01 18:00 UTC for €1,000.00 (fee €2.00). Worth €990.74 now: **-0.93%**. Held apart until the trend turns fully up or the 25% stop hits.

![bitcoin demo](btc.svg)

## Trades

| time | side | BTC | price | value |
|---|---|---:|---:|---:|
| 2027-01-01 18:00 UTC | buy | 0.021428 | $49,146 | €1,000.00 |

## News the bot used (last rounds that saw a signal)

- No good or bad bitcoin headline in the last 12 hours of any round yet.

Latest headlines checked:

- Strategy's Real Risk: Even 1.5x Bitcoin Swings Since 2024 (Trefis, 28h ago)
- BC-Most Active Stocks (Associated Press, 30h ago)
- The Zacks Analyst Blog Highlights IBIT, FBTC,BTC and MSBT (Zacks, 38h ago)
- Bitcoin ETFs to Buy on the Dip as 2027 Price Forecasts Stretch to $150,000 (Zacks, 54h ago)
- BlackRock Canada Announces Final December Cash Distributions for iShares ETFs (CanadianMarkets.news, 64h ago)
- The World’s Biggest Bitcoin ETF Has Given Up All Its Gains. Is It Time to Buy, or Is the Quantum Risk Too Great? (Motley Fool, 73h ago)

## Backtest since 2019-01-02 (daily closes; trend + 25% stop, fees included; the news rule is NOT in it)

| | per year | total | worst drop | swings (vol) | last 12 months |
|---|---:|---:|---:|---:|---:|
| this bot | +30.5% | +742% | -58.6% | 39% | -7.4% |
| just holding bitcoin | +37.4% | +1169% | -76.6% | 61% | -45.0% |

Rules: trend from the 20/50/200-day averages; bad news halves the position, good news adds 25 points only in an uptrend; 25% below the peak it sells everything and waits for the trend to turn up again. Not financial advice.

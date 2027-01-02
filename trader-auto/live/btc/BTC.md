# Bitcoin demo account

Paper money, separate from the stock demo. Trades only bitcoin, every 30 minutes, day and night, weekends included. No borrowing: at most 100% in bitcoin.

**€2,958.00** at 2027-01-02 13:30 UTC (started with €3,000.00 on 2027-01-01 15:37 UTC: **-1.40%**, -€42.00).
Just holding bitcoin from the same moment: **€2,888.93** (-3.70%).

Now: 32% in bitcoin at $47,069. Trend says 0%, news: none.


## Manual buy (your choice, outside the rule)

Bought 0.021428 BTC at $49,146 on 2027-01-01 18:00 UTC for €1,000.00 (fee €2.00). Worth €956.53 now: **-4.35%**. Held apart until the trend turns fully up or the 25% stop hits.

![bitcoin demo](btc.svg)

## Trades

| time | side | BTC | price | value |
|---|---|---:|---:|---:|
| 2027-01-01 18:00 UTC | buy | 0.021428 | $49,146 | €1,000.00 |

## News the bot used (last rounds that saw a signal)

- No good or bad bitcoin headline in the last 12 hours of any round yet.

Latest headlines checked:

- Crypto Market Today, Jan. 1: Bitcoin Starts 2027 in the Red After a Brutal Year. Can Crypto Stage a Comeback? (Motley Fool, 15h ago)
- Strategy's Real Risk: Even 1.5x Bitcoin Swings Since 2024 (Trefis, 45h ago)
- BC-Most Active Stocks (Associated Press, 46h ago)
- The Zacks Analyst Blog Highlights IBIT, FBTC,BTC and MSBT (Zacks, 55h ago)
- Bitcoin ETFs to Buy on the Dip as 2027 Price Forecasts Stretch to $150,000 (Zacks, 71h ago)
- BlackRock Canada Announces Final December Cash Distributions for iShares ETFs (CanadianMarkets.news, 80h ago)

## Backtest since 2019-01-02 (daily closes; trend + 25% stop, fees included; the news rule is NOT in it)

| | per year | total | worst drop | swings (vol) | last 12 months |
|---|---:|---:|---:|---:|---:|
| this bot | +30.5% | +742% | -58.6% | 39% | -7.4% |
| just holding bitcoin | +36.7% | +1125% | -76.6% | 61% | -47.7% |

Rules: trend from the 20/50/200-day averages; bad news halves the position, good news adds 25 points only in an uptrend; 25% below the peak it sells everything and waits for the trend to turn up again. Not financial advice.

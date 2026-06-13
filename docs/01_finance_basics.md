# Finance Basics for Programmers

You know how to code. Think of the market like a distributed system — millions of agents
sending buy/sell messages. Price is just the last agreed-upon value between a buyer and seller.

---

## What is the S&P 500?

The **S&P 500** is an index — a number that tracks the combined value of 500 large US companies
(Apple, Microsoft, Amazon, etc.). You can't buy "the index" directly. Instead you buy:

- **SPY** — the most traded ETF tracking the S&P 500. ~$500 per share (2024).
- **VOO** — similar, lower fees, less liquid.
- **ES** — futures contract, requires more capital and knowledge (skip for now).

**We will trade SPY throughout this project.** It's liquid (easy to enter/exit), cheap to trade,
and directly mirrors the S&P 500.

---

## Price, Volume, and OHLCV

Every candle (bar) of price data contains:

| Field | Meaning |
|-------|---------|
| **Open** | Price when the period started |
| **High** | Highest price during the period |
| **Low** | Lowest price during the period |
| **Close** | Price when the period ended |
| **Volume** | Number of shares traded |

A **daily candle** covers one trading day (9:30 AM – 4:00 PM ET).

---

## Returns vs. Price

Raw price is misleading — a $10 move on a $50 stock is very different from a $10 move on $500.
Always think in **percentage returns**:

```
daily_return = (today_close - yesterday_close) / yesterday_close
```

In pandas:
```python
df['return'] = df['Close'].pct_change()
```

---

## Long vs. Short

- **Long (buy):** You own shares. You profit when price goes up.
- **Short (sell short):** You borrow shares and sell them, hoping to buy back cheaper. You profit
  when price goes down. Short-selling is risky and complex — **we will only go long in this project.**

---

## Bull vs. Bear Market

- **Bull market:** Prices trending up over months/years.
- **Bear market:** Prices trending down ≥20% from a recent high.

The S&P 500 has returned ~10% per year on average historically, but with large swings in between.
The 2020 COVID crash dropped 34% in 33 days, then recovered fully in 5 months.

---

## Key Numbers to Know (SPY, as of mid-2024)

| Metric | Approximate value |
|--------|------------------|
| Price | ~$530 |
| Average daily volume | ~70 million shares |
| Annual volatility | ~15-20% |
| Historical annual return | ~10% (before inflation) |
| Biggest single-day drop | -11.98% (Oct 19, 1987) |

---

## Next Step

Open `notebooks/01_explore_data.ipynb` to download and visualise SPY data hands-on.
Then read [Market Mechanics](02_market_mechanics.md).

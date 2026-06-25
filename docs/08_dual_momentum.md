# 08 — Dual Momentum: Relative + Absolute Momentum Combined

## What you will learn

By the end of this document you will be able to:

1. Explain the difference between *relative* momentum and *absolute* momentum
2. Describe Gary Antonacci's Dual Momentum strategy step by step
3. Understand why a 12-month lookback is used and what the academic research says
4. Identify the two failure modes of momentum strategies
5. Compare Dual Momentum's historical profile against Buy & Hold and RegimeSwitcher
6. Read and reason about the implementation files in this project

---

## 1. What is momentum?

In physics, momentum = mass × velocity.  An object keeps moving in its current
direction unless a force acts on it.

In finance, **price momentum** is the empirical observation that assets which
have risen over the past 6–12 months tend to continue rising, and assets that
have fallen tend to continue falling — at least over the next 1–12 months.

This is one of the most replicated findings in all of empirical finance.

> "The premier market anomaly is momentum." — Fama & French (2008)
> (The same Fama who created the Efficient Market Hypothesis said this.)

---

## 2. Two types of momentum

### 2.1 Relative momentum (cross-sectional)

Compare a group of assets against each other.  Buy the ones that have gone up
the most; avoid or short the ones that have gone up the least.

**Example:**
- SPY (US equities) returned +18 % over the last 12 months
- EFA (international equities) returned +9 %
- AGG (bonds) returned +4 %

Relative momentum says: **buy SPY** — it is the strongest.

Relative momentum tells you *which* asset to buy, not *whether* to buy at all.

---

### 2.2 Absolute momentum (time-series)

Compare an asset against its own past, or against a risk-free rate.

**Example:**
- SPY returned −5 % over the last 12 months
- T-bills returned +5 %

Absolute momentum says: **do not buy SPY** — its return is negative.
Even if SPY is the "least bad" asset, it is still losing money.

Absolute momentum tells you *whether* to be in risky assets at all.

---

## 3. Gary Antonacci's Dual Momentum

Gary Antonacci is an independent researcher who spent decades studying momentum.
His 2012 paper *"Optimal Momentum: A Global Cross Asset Approach"* and his
2014 book *"Dual Momentum Investing"* introduced the combination:

> **Dual Momentum = Relative Momentum + Absolute Momentum**

The insight: neither signal alone is as powerful as both together.

- Relative momentum alone: rotates into the best asset even during bear markets
  → catches falling knives
- Absolute momentum alone: exits when YOUR asset is down but may have exited
  into a worse one
- **Both together**: first pick the best risky asset, then verify it is actually
  going up before committing

---

## 4. The strategy step by step

Evaluated **once per month** (end of month):

```
Step 1 — Relative momentum (pick the best risky asset)
  Compute 12-month return of SPY (US equities)
  Compute 12-month return of EFA (international equities)
  Winner = whichever has the higher return

Step 2 — Absolute momentum (verify the winner is actually going up)
  If Winner's 12-month return > T-bill rate (or > 0 %):
      → BUY the Winner
  Else:
      → BUY AGG (aggregate bonds) or go to cash
```

That is the entire strategy.  No indicators.  No daily signals.  One decision
per month, two asset comparisons.

### Worked example — January 2009

- SPY 12-month return:  −38 %  (GFC crash)
- EFA 12-month return:  −44 %  (worse)
- Relative winner: SPY

- SPY absolute return: −38 %  (negative — market is in freefall)
- T-bill rate: ~0.5 %

- −38 % < 0.5 % → **go to AGG (bonds)**

Result: the strategy sat in bonds through most of the GFC.  Bonds rallied as
the Fed cut rates, so the strategy made a small positive return while SPY fell
37 %.

---

## 5. Why 12 months?

The lookback period is the most important parameter.  Antonacci (and the
academic literature) uses **12 months minus the most recent month** (i.e., the
return from month −12 to month −1, skipping last month).

**Why 12 months?**

Jegadeesh & Titman (1993) — the first systematic study of momentum — showed
that sorting stocks by prior 3–12 month returns and buying winners generates
significant positive returns over the next 3–12 months.  12 months is near the
peak of this effect.

**Why skip last month?**

At very short horizons (days to weeks) return patterns *reverse* — a strong day
tends to be followed by a weak day.  This "short-term reversal" (Lo & MacKinlay,
1990) means the last 20 trading days can flip the signal.  Skipping the most
recent month removes this noise.

**The full lookback table** (from the academic literature):

| Lookback | Signal quality | Note |
|---|---|---|
| 1–4 weeks | Reversal (negative) | Short-term mean reversion |
| 1–3 months | Weak positive | Early momentum |
| 6–12 months | Strong positive | **Sweet spot** |
| > 18 months | Weak / reversal | Value effect begins to dominate |

---

## 6. The asset universe

Antonacci uses a deliberately simple three-asset universe:

| Symbol | Asset class | Why included |
|---|---|---|
| SPY | US equities (S&P 500) | Domestic growth |
| EFA | International equities (MSCI World ex-US) | Global diversification |
| AGG | US aggregate bonds | Safe haven / absolute momentum refuge |

**Why so few assets?**

Adding more assets risks data mining (pathological curve-fitting).  Antonacci's
research shows that a broader universe does not consistently improve Sharpe
ratio once you control for data-mining bias.

**The safe haven choice matters:**

When absolute momentum is negative, you move into the "safe haven."
- **AGG (bonds)**: earns income while you wait; can still lose value if rates rise
- **BIL (T-bills)**: essentially cash; zero risk but zero return
- **SHY (short-term bonds)**: compromise

Antonacci uses bonds because historically they are negatively correlated with
equities during crashes — they go *up* when stocks go *down* (flight to safety).
In a high-rate environment this breaks down.

---

## 7. Historical performance

Antonacci's backtested results (1974–2012, from his paper):

| Strategy | Ann. return | Max drawdown | Sharpe |
|---|---|---|---|
| Dual Momentum | ~17 % | −21 % | 0.87 |
| S&P 500 Buy&Hold | ~10 % | −51 % | 0.45 |
| 60/40 Portfolio | ~9 % | −32 % | 0.52 |

**Key observations:**
- Returns higher than buy-and-hold (rotates into best asset during bull markets)
- Drawdown dramatically lower (absolute momentum exits to bonds in crashes)
- Sharpe nearly double buy-and-hold

**Real-world caveats:**
- Backtests are always optimistic (survivorship bias, no slippage for large accounts)
- Post-2012 live results have been weaker as momentum strategies became crowded
- High-rate environments hurt the safe-haven (AGG fell sharply in 2022 while stocks also fell)

---

## 8. Why momentum exists (the debate)

There are two competing explanations:

### 8.1 Behavioural (under-reaction + over-reaction)

- **Under-reaction to news**: investors are slow to update their beliefs.
  When a company beats earnings, the stock drifts up for months as the market
  gradually digests the news.  This creates the momentum pattern.
- **Over-reaction / herding**: later, other investors pile in chasing returns
  (FOMO), pushing the price too high.  This eventually reverses (value effect).

### 8.2 Risk-based (compensation for bearing risk)

Some researchers (Fama & French themselves) argue that momentum may be
compensation for some underlying risk that has not been identified yet.  If
you hold the "winning" asset class, maybe you are bearing a hidden risk that
will materialise eventually.

**The honest answer:** nobody knows for certain.  What is agreed is that
momentum has been profitable across:
- Geographies (US, Europe, Asia, emerging markets)
- Asset classes (equities, bonds, commodities, currencies)
- Time periods (Geczy & Samonov found it back to 1801)

The fact that it exists in bond markets (not just stocks) and in 200-year-old
data makes the "pure behavioural" explanation incomplete.

---

## 9. The two failure modes

### 9.1 Momentum crash

The most dangerous risk.  Happens at major market turning points when the prior
"loser" assets suddenly reverse and "winner" assets collapse.

**March 2009 example:**
- The strategy was in bonds (correct — stocks had been falling for 18 months)
- In March 2009, stocks bottomed and reversed violently (S&P +26 % in 6 weeks)
- Bonds fell as rates rose
- Momentum strategies missed the entire first leg of the recovery
- When the strategy finally switched back to stocks (months later), they had
  already recovered significantly

Momentum crashes are brief but severe.  They make the strategy look "dumb"
at exactly the moment when everyone is relieved the crash is over.

### 9.2 Whipsaw in volatile flat markets

When the market oscillates around 0 % return over 12 months, the absolute
momentum signal can flip every month: in → out → in → out.

**2011 example:**
- US market was volatile but roughly flat for the year
- The strategy switched between equities and bonds several times
- Each switch was correct at the time but reversed quickly
- Transaction costs and small losses on each trade added up

---

## 10. Dual Momentum vs the strategies you already have

| Characteristic | RegimeSwitcher | Dual Momentum |
|---|---|---|
| Signal frequency | Daily | Monthly |
| Number of trades/year | 2–18 | 1–4 |
| Crash detection speed | Fast (3-bar EMA200 cross) | Slow (12-month lookback) |
| Bull market capture | Poor (ADX usually < 18) | High (100 % in equities when up) |
| Safe haven | Cash (0 %) | AGG bonds (earns income) |
| Asset classes | SPY only | SPY + EFA + AGG |
| Complexity | High (5 sub-strategies, regime detection) | Low (one rule, once/month) |
| Main weakness | Misses slow bull markets | Misses first 1-3 months of recovery |

**The key difference:** Dual Momentum is 100 % invested (in equities OR bonds)
at all times — it never holds cash.  It rotates between risky assets and safe
assets.  RegimeSwitcher exits to cash and stays there.

---

## 11. The math in detail

### 11.1 Return calculation

```
lookback_return(symbol, today) = 
    (price[today - 1 month] - price[today - 12 months]) / price[today - 12 months]

# Skip last month by using [today - 1 month], not [today]
```

In practice with daily data you approximate:
```python
close_21d_ago   = row["Close"]           # 1 month back ≈ 21 trading days
close_252d_ago  = row["_close_252d"]     # 12 months back ≈ 252 trading days
momentum_12m    = (close_21d_ago / close_252d_ago) - 1
```

### 11.2 Relative momentum comparison

```python
spy_mom  = compute_12m_return("SPY",  today)
efa_mom  = compute_12m_return("EFA",  today)
winner   = "SPY" if spy_mom > efa_mom else "EFA"
```

### 11.3 Absolute momentum filter

```python
tbill_rate  = 0.0   # simplification; in Antonacci's paper: 90-day T-bill rate
if mom_12m[winner] > tbill_rate:
    signal = BUY(winner)
else:
    signal = BUY("AGG")   # safe haven
```

### 11.4 Why only once per month?

Daily signals would massively increase trading costs and would be overwhelmed
by short-term noise.  The 12-month signal is designed for monthly evaluation.
Checking it daily adds no predictive value — the 12-month number barely changes
day-to-day — but triggers unnecessary trades.

---

## 12. Academic foundations (reading list)

| Paper | Why important |
|---|---|
| Jegadeesh & Titman (1993) "Returns to Buying Winners and Selling Losers" | First systematic momentum study; established the 3–12 month sweet spot |
| Carhart (1997) "On Persistence in Mutual Fund Performance" | Added momentum as a 4th factor to the Fama-French 3-factor model (WML = Winners Minus Losers) |
| Fama & French (2008) "Dissecting Anomalies" | The fathers of efficient markets acknowledge momentum is "the premier anomaly" |
| Antonacci (2012) "Optimal Momentum: A Global Cross Asset Approach" | Original Dual Momentum paper; 40-year backtest across asset classes |
| Asness, Moskowitz & Pedersen (2013) "Value and Momentum Everywhere" | Momentum in 8 asset classes and 4 countries simultaneously |
| Geczy & Samonov (2013) "212 Years of Price Momentum" | Momentum back to 1801 across multiple markets |
| Barroso & Santa-Clara (2015) "Momentum Has Its Moments" | Quantifies the crash risk; proposes vol-scaling as mitigation |

---

## 13. Questions to test yourself

1. SPY 12-month return: +6 %.  EFA 12-month return: +11 %.  T-bill rate: 5 %.
   What does Dual Momentum say to buy?

2. Why does Dual Momentum skip the most recent month when computing the
   12-month lookback return?

3. In March 2009 the market turned around violently.  Explain step by step
   what Dual Momentum would have done and why it missed the recovery.

4. The 2022 bear market was unusual: both stocks AND bonds fell sharply.
   Why is this the worst possible environment for Dual Momentum?

5. The RegimeSwitcher uses daily signals and can detect a crash in 3 bars.
   Why would it NOT make sense to run Dual Momentum on daily signals too?

6. A friend says "I ran Dual Momentum on a 3-month lookback instead of 12
   months and got better backtests."  What should you be suspicious of?

---

## 14. How the code works (reading guide)

After reading this document, open these files in order:

### Step 1 — `src/data/fetcher.py`
The strategy needs three symbols: SPY, EFA, AGG.  The fetcher downloads each
and the engine merges them.  Check how multi-symbol data is handled.

### Step 2 — `src/strategies/dual_momentum.py`
The strategy class.  Key fields:
- `_current_position`: which symbol we currently hold (SPY, EFA, AGG, or None)
- `_month`: tracks when to re-evaluate (monthly cadence)

Key method: `generate_signal()` runs steps 1–3 from section 4 above.

### Step 3 — `scripts/dual_momentum_test.py`
Tests the strategy across all six scenarios and compares it to RegimeSwitcher
and Buy & Hold.  Pay attention to:
- Scenarios where Dual Momentum excels vs where RegimeSwitcher is better
- How the safe-haven (AGG) performs in each crash scenario
- The 2022 scenario where both safe havens failed simultaneously

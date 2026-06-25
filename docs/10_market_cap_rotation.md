# 10 — Market-Cap Rotation & Dual Momentum

## What you will learn

By the end of this document you will be able to:

1. Explain the "best company on earth" strategy and why market cap is used as the signal
2. Name the #1 market-cap stock in each major era since 2000 and what caused each transition
3. Describe Gary Antonacci's Dual Momentum and how it differs from Market-Cap Rotation
4. Identify the three failure modes unique to single-stock concentration
5. Explain survivorship bias and why it always makes stock-picker backtests look better
6. Read the implementation code for both strategies in this project

---

## 1. The core concept: own the best company in the world

Every strategy built so far in this project trades one instrument: SPY (the
S&P 500 ETF — 500 companies at once).  What if instead of diversifying across
500 companies, you held a single conviction:

> **"At any given moment, the world's most valuable company is probably the
> highest-quality, most scrutinised, most widely-held business on the planet.
> Own it.  Switch when a better one takes its place."**

This is the **Market-Cap Rotation** strategy:

1. Define a universe of historically large-cap candidates
2. At the end of each month, rank them by market capitalisation
3. Hold 100 % in #1
4. Switch to the new #1 if the ranking changes

No technical indicators.  No trend filters.  No diversification.  One
conviction, fully concentrated.

---

## 2. What is market capitalisation?

```
market_cap = shares_outstanding × current_price
```

**Shares outstanding:** the total number of shares that exist.  Includes all
shares held by investors, employees (stock options), and the company itself
(treasury stock is usually excluded).

**Why market cap matters:**

- It represents the *market's collective estimate* of a company's total value
- A $3 trillion company (Apple in 2024) means investors collectively believe
  Apple is worth $3 trillion in future discounted cash flows
- Market cap is not revenue, not profit — it is *expected future value*

**Example calculation (2024):**
```
Apple shares outstanding:  ~15.4 billion
Apple stock price (peak):  ~$237
Apple market cap:           15.4B × $237 ≈ $3.65 trillion
```

---

## 3. Historical #1 market-cap stocks: the era of eras

| Period | #1 Company | Peak market cap | What powered it |
|---|---|---|---|
| 1999–2000 | Microsoft | ~$620B | Windows/Office monopoly; dot-com peak |
| 2000–2001 | General Electric | ~$500B | Conglomerate empire under Jack Welch |
| 2001–2005 | Microsoft / GE | alternating | Post-dot-com tech crash; GE financials |
| 2005–2007 | ExxonMobil | ~$525B | Oil demand surge; peak energy decade |
| 2007–2008 | ExxonMobil | ~$525B | Oil at $147/barrel (July 2008) |
| 2009–2011 | ExxonMobil | ~$407B | Oil recovery; post-GFC commodity boom |
| 2011–2019 | Apple | $1T+ | iPhone: fastest product revenue ramp in history |
| 2019–2021 | Apple / Microsoft | alternating | Azure cloud vs iPhone ecosystem |
| 2021–2023 | Apple | ~$3T | Services flywheel + record margins |
| 2023–2024 | Microsoft / NVIDIA / Apple | 3-way | Azure AI + ChatGPT + GPU monopoly |

**The pattern:** each #1 reflects the dominant technology of its era.

- GE era: the conglomerate-industrial era (gas turbines, aircraft engines, TV)
- Exxon era: the fossil fuel era (peak oil demand narrative)
- Apple era: the consumer smartphone era
- Microsoft/NVIDIA era: the enterprise AI era

Owning the #1 forced you into the winning theme of each decade.

---

## 4. The GE cautionary tale — the danger of concentration

General Electric was the world's largest company by market cap in the early
2000s.  The strategy would have held GE.

Then:
- CEO Jack Welch retired in 2001, revealing the "earnings smoothing" culture
- GE Capital (a hidden finance subsidiary) was more leveraged than any bank
- GFC (2008): GE Capital nearly failed; government bailout required
- Subsequent CEOs couldn't fix the core businesses
- GE stock: $55 (2000) → $5 (2018) → split into 3 separate companies

**The lesson:** by the time GE lost the #1 market-cap position, the stock had
already fallen significantly.  The strategy exits *when* it's no longer #1,
not *before* the fall.  Concentration means there is no cushion.

**This illustrates the fundamental risk:** quality today ≠ quality tomorrow.
Market cap tells you who WON.  It cannot predict who will WIN.

---

## 5. Why the strategy can still work despite this risk

Despite the GE example, the strategy has structural advantages:

1. **Institutional ownership floor:** the world's largest company is held by
   every major pension fund, sovereign wealth fund, and index fund.  Selling
   pressure is slow and telegraphed; the stock rarely collapses overnight.

2. **Momentum persistence:** research shows the best-performing asset over the
   past 12 months tends to continue outperforming.  Market cap growth IS
   momentum — Apple grew from $300B to $3T over 12 years of consistent gains.

3. **Forced quality upgrade:** when a new #1 emerges (NVIDIA in 2023), it has
   already demonstrated extraordinary earnings growth to reach #1.  The switch
   happens into a proven winner.

4. **Low transaction costs:** the strategy makes 0–4 trades per year.  ETFs
   rebalance daily across 500 stocks.  This strategy only switches when #1 changes.

---

## 6. Survivorship bias — the most important warning

**Definition:** survivorship bias is when your analysis only includes companies
that survived (still exist today), excluding those that failed or became tiny.

If you backtest "top 10 market cap companies" using today's list (Apple, MSFT,
NVDA, etc.), you automatically exclude:
- General Electric (was #1, now $100B — an 80% decline from peak)
- Exxon (was #1, now mid-tier, fell as oil demand peaked)
- Nokia (was worth $303B in 2000, now <$20B)
- AOL Time Warner (briefly worth $350B, now effectively gone)

A backtest using today's large-cap list would show MUCH better results than
one using the actual historical #1 stocks, because you are looking at companies
that happened to STAY large.

**This project's implementation** uses a universe that includes GE and XOM
(historical #1 stocks, now much smaller) to partially correct for this.  It
is still not a perfect correction — true survivorship-bias-free backtesting
requires data on ALL listed companies, including delisted ones.

---

## 7. Dual Momentum: the research-backed aggressive alternative

While Market-Cap Rotation concentrates in one stock, **Dual Momentum** (Gary
Antonacci, 2012) concentrates in one *asset class* but uses a systematic
filter to avoid holding a falling market.

### 7.1 The two signals

**Relative momentum:** compare 12-month returns of SPY (US equities) and EFA
(international equities).  Hold whichever is higher.

**Absolute momentum:** check if the winner's 12-month return is positive.
If both are negative → go to AGG (bonds) as a safe haven.

### 7.2 The full algorithm (monthly, end-of-month)

```
Step 1:  Compute 12-month return for SPY and EFA (skip last month to
         avoid short-term reversal)

Step 2:  Pick the winner (relative momentum):
         winner = "SPY" if SPY_return > EFA_return else "EFA"

Step 3:  Check absolute momentum:
         if winner_return > tbill_rate (or simply > 0%):
             BUY the winner
         else:
             BUY AGG (aggregate bonds — the safe haven)
```

### 7.3 Why AGG as safe haven?

During equity crashes, bonds historically go UP because:
- Investors flee to safety (flight-to-quality)
- Central banks cut rates → existing bonds rise in value
- Negative correlation: in 2008, AGG returned +7% while SPY fell 38%

**The 2022 exception:** the Fed raised rates aggressively to fight inflation.
Rising rates HURT existing bonds (inverse relationship: rates up → bond prices
down).  In 2022, both SPY (−18%) AND AGG (−13%) fell simultaneously.  Dual
Momentum's safe haven failed in its worst-case scenario.

### 7.4 Historical performance (Antonacci's paper, 1974–2012)

| Strategy | Annual return | Max drawdown | Sharpe ratio |
|---|---|---|---|
| Dual Momentum | ~17% | −21% | 0.87 |
| S&P 500 | ~10% | −51% | 0.45 |
| 60/40 Portfolio | ~9% | −32% | 0.52 |

These are backtest results — real-world performance after the 2012 paper was
published has been lower (strategies get crowded once published).

---

## 8. Comparing the three aggressive approaches

| | Market-Cap Rotation | Dual Momentum | AdaptiveMomentum |
|---|---|---|---|
| **Universe** | 12 large-cap stocks | SPY + EFA + AGG | SPY only |
| **Allocation** | 100% in 1 stock | 100% in 1 asset class | Vol-scaled (50–95%) |
| **Crash protection** | None (stays in equities) | Absolute momentum → AGG | Three-layer exit system |
| **Safe haven** | None | AGG bonds | Cash (0%) |
| **2022 risk** | Falls with best stock | Both equity AND bonds fell | Exits on EMA200 break |
| **Bull market capture** | Very high (if in right stock) | High (~90% of equity returns) | High (~95% exposure in calm markets) |
| **Concentration** | Single stock (highest risk) | Single asset class | SPY (500 stocks) |
| **Trades per year** | 0–4 | 1–4 | 2–18 |
| **Academic backing** | Minimal | Extensive (40+ years, 50+ papers) | Strong (3 separate literatures) |
| **Main weakness** | Single-stock blow-up, GE scenario | Missed 2009 recovery, 2022 bonds fail | Enters at tops; misses recovery |

---

## 9. The maths: why concentration can win long-run despite higher risk

Consider two outcomes over 10 years:

**Diversified (SPY):** +152% in bull (2013–2019), −38% in crash (GFC), net compound

**Concentrated (best-stock rotation):** +300% in bull, −50% in crash, net compound

```python
# Even with bigger crashes, higher peaks can dominate
diversified  = 1.152 * (1 - 0.38) = 0.714   → −29% over combined periods
concentrated = 3.00  * (1 - 0.50) = 1.50    → +50% over combined periods
```

This is why some professional investors (Berkshire Hathaway, Renaissance
Technologies) run highly concentrated portfolios — when you are right about
which company will dominate an era, concentration multiplies the return.

When you are wrong (GE, Nortel, Enron), concentration destroys capital.

**For a beginner:** the asymmetric downside risk of single-stock concentration
is dangerous without deep research into the individual company.  The Market-Cap
Rotation strategy mitigates this somewhat by only holding the #1 — the company
least likely to fail suddenly — but does not eliminate it.

---

## 10. Self-test questions

1. Apple's shares outstanding fell from 26B (2012) to 15B (2024) due to buybacks.
   If Apple's stock price doubled during this period, how much did market cap
   change?  Show the calculation.

2. In 2008, oil hit $147/barrel and ExxonMobil was the world's #1 company by
   market cap.  Walk through what Market-Cap Rotation does:
   - What does it hold in January 2008?
   - When would it have switched away from XOM?
   - What would it switch INTO?

3. Dual Momentum says "go to AGG" when both SPY and EFA have negative 12-month
   returns.  In 2022, AGG also fell 13%.  What return does Dual Momentum get in
   this scenario?  Is it better or worse than buy-and-hold SPY?

4. You are backtesting Market-Cap Rotation using only 5 companies: AAPL, MSFT,
   GOOGL, AMZN, META.  All of these companies survived and are currently large.
   Name two companies that were in the top 10 by market cap circa 2000–2010 that
   are NOT on this list.  How does excluding them affect your backtest results?

5. Market-Cap Rotation made 0 switches in 2013–2019 (Apple stayed #1 the whole
   time).  What is the transaction cost overhead for that 7-year period?
   Compare to SPY (which rebalances ~50 holdings/year as companies enter/leave).

6. You want to add crash protection to Market-Cap Rotation.  Describe one rule
   you would add, which historical scenario it would have helped, and what it
   would have cost you in the 2013–2019 bull run.

---

## 11. Code reading guide

### Step 1 — `src/data/fetcher.py` → `fetch_multi_ohlcv()` and `fetch_shares()`

`fetch_multi_ohlcv` downloads OHLCV for a list of symbols and returns a dict
`{symbol: DataFrame}`.  `fetch_shares` fetches current shares outstanding from
Yahoo Finance (used as a constant approximation for historical market cap).

### Step 2 — `src/backtest/multi_asset_engine.py` → `run_multi_asset_backtest()`

A new engine designed for multi-asset rotation strategies.  Unlike the single-
asset engine (which manages stop-losses and ATR sizing), this one:
- Tracks which symbol you are holding
- Applies that symbol's daily return to the portfolio
- Switches on monthly signals (next-bar open for realistic fills)
- Computes equity curve, max drawdown, trade log

### Step 3 — `src/strategies/dual_momentum.py` → `DualMomentum`

Implements the monthly signal.  Key method: `select_holding()` returns one of
`"SPY"`, `"EFA"`, or `"AGG"` each month.  The multi-asset engine converts this
into portfolio returns.

### Step 4 — `src/strategies/market_cap_rotation.py` → `MarketCapRotation`

Computes proxy market cap as `close × constant_shares` for each stock in the
universe.  Returns the #1 symbol each month.  The `shares` dict is loaded once
at construction from `fetch_shares()`.

### Step 5 — `scripts/market_cap_rotation_test.py`

Tests both strategies across all six scenarios and compares to:
- SPY Buy & Hold
- AdaptiveMomentum (best single-stock strategy)

Key things to read from the output:
- Which stock was actually #1 in each scenario period?
- Which scenarios did Market-Cap Rotation survive well vs poorly?
- How does Dual Momentum's AGG safe haven perform in 2022 specifically?

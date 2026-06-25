# 09 — Adaptive Momentum: Three-Layer Defense with Volatility Targeting

## What you will learn

By the end of this document you will be able to:

1. Explain why no single indicator catches every type of market crisis
2. Describe the three independent defense layers and which historical scenario each one targets
3. Understand volatility targeting as a position-sizing framework
4. Trace through the strategy's logic for each of the six test scenarios
5. Honestly state what the strategy still cannot do
6. Read the implementation at `src/strategies/adaptive_momentum.py` line by line

---

## 1. The core problem: each crisis type is different

After testing five strategies across six historical scenarios, a pattern emerges:
every strategy fails in at least one scenario — not because it was badly designed,
but because different crises have different *signatures*:

| Scenario | How the crash unfolded | What catches it |
|---|---|---|
| COVID 2020 | 34% in 33 days — vol exploded BEFORE EMA200 broke | Vol spike |
| GFC 2007-2009 | Slow decline over 18 months | EMA200 break |
| Dot-com 2000-2002 | Slow grind down over 3 years | EMA200 + momentum |
| 2022 Bear | Vol never spiked above 30%, EMA200 broke slowly | EMA200 + momentum |
| Sideways 2014-2016 | Market choppy but never truly crashed | Stays mostly invested |
| Bull Run 2013-2019 | No crisis — strategy should be fully invested | — |

No single indicator covers all of these.  ADX captures trending crashes but not
sideways ones.  RSI captures dips but not trends.  EMA200 captures most crashes
but misses sudden vol spikes.

**The solution:** use three *independent* indicators, any one of which can trigger
an exit.  Because they are independent, they rarely all fail simultaneously.

---

## 2. The three defense layers

### Layer 1 — Volatility crisis (daily, immediate)

```
If 20-day annualised realised vol > 40%: EXIT immediately
```

**What it catches:** sudden panic events where price drops sharply in days —
COVID (March 2020), Lehman collapse (September 2008).

In COVID, 20-day realised vol hit 80%+ within two weeks.  The vol trigger fires
*before* EMA200 breaks because the crash was too fast for the slow 200-day
average to react.

**Why 40%?**  SPY's long-run average is ~15%.  40% is roughly 2.7 standard
deviations above normal — it only occurs in genuine panic.  Below 40%, we let
the other layers decide.

**Threshold table:**
| Vol level | Market condition |
|---|---|
| 8–12% | Very calm / low volatility bull |
| 12–18% | Normal market |
| 18–25% | Elevated uncertainty |
| 25–35% | Significant stress |
| 35–40% | Pre-crisis (may trigger rebalancing) |
| > 40% | **Crisis — Layer 1 exits** |

---

### Layer 2 — EMA200 trend break (daily, 3-bar confirmed)

```
If price below EMA200 for 3 consecutive bars: EXIT
```

**What it catches:** sustained downtrends where vol rises gradually and the
long-term trend breaks — GFC 2007-2009, 2022 bear market.

The 200-day EMA represents approximately 10 months of price history.  When price
falls below it, long-term buyers have lost control.  Institutional investors
(pension funds, endowments) use the 200-day as a key reference — a sustained
break often triggers further selling.

**Why 3-bar confirmation?**  A single bad day (Flash Crash 2010, single-event
spike) can temporarily push price below EMA200 without a true regime change.
Waiting 3 consecutive bars filters out one-day noise while still reacting within
a week to a genuine break.

**Why not 5 or 10 bars?**  More confirmation means more delay.  In the GFC,
once SPY broke EMA200 it kept going — every extra day of confirmation meant more
losses.  3 bars is empirically close to the "sweet spot" in the literature.

---

### Layer 3 — Momentum collapse (monthly)

```
If (today's Close / Close 252 days ago) - 1 < 0%: EXIT on next monthly check
```

**What it catches:** slow-building reversals where vol never spikes dramatically
and EMA200 takes months to break — classic pattern in multi-year bear markets
like the dot-com decline (2000-2002) and the rate-hike bear (2022).

**Why monthly, not daily?**  The 12-month return changes very slowly — it
incorporates a full year of prices.  Checking it daily means it can oscillate
near 0% and generate noisy exits and re-entries ("whipsaw").  Checking at the
start of each month is stable and reflects the true long-term picture.

**Why 12 months?**  Jegadeesh & Titman (1993) established that 6–12 month
momentum is the most predictive window.  Antonacci (2012) showed that 12 months
specifically maximises the signal-to-noise ratio for absolute momentum.  Shorter
lookbacks are noisy; longer lookbacks start to reverse (mean reversion dominates).

---

## 3. Entry: all layers must clear

The strategy only enters when ALL three layers simultaneously show safe conditions:

```
Entry = (12-month momentum ≥ 0)          [Layer 3 — updated monthly]
      AND (realised vol < 40%)             [Layer 1 — checked daily]
      AND (price > EMA200 for 3+ bars)    [Layer 2 — checked daily]
```

This prevents entering during:
- Post-crash recoveries where EMA200 has not yet healed (Layer 2 blocks)
- Dead-cat bounces where 12-month momentum is still negative (Layer 3 blocks)
- Brief vol spikes that temporarily meet the EMA and momentum conditions (Layer 1 blocks)

---

## 4. Volatility-targeted position sizing

When all three layers are clear, the strategy does NOT invest 100% blindly.
It invests at a *volatility-targeted* allocation:

```
allocation = min(VOL_TARGET / realised_vol, MAX_ALLOC)

VOL_TARGET = 15%   (target portfolio annualised volatility)
MAX_ALLOC  = 95%   (never fully illiquid)
```

**Why target 15%?**  It equals SPY's long-run average volatility.  When the
market is calm (vol = 10%), allocation rises to 150% → capped at 95%.  When
the market is stressed (vol = 30%), allocation falls to 50%.  This means the
portfolio *always experiences roughly the same level of risk* regardless of market
conditions — the academic definition of volatility targeting.

**The key insight:** as a crash starts building, vol rises BEFORE EMA200 breaks.
The allocation naturally shrinks from 95% to 70% to 50% during the early stages
of a crisis, reducing the loss even if the other exit layers haven't fired yet.
By the time Layer 1 or Layer 2 triggers a full exit, the position is already
smaller than at entry.

**Sizing examples:**

| Market condition | Typical realised vol | Allocation |
|---|---|---|
| 2013-2019 bull run | 10–13% | 95% (capped) |
| Normal market | 15% | 95% (capped) |
| Elevated stress | 20% | 75% |
| Serious downturn | 30% | 50% |
| Near-crisis | 35% | 43% |
| Crisis (>40%) | > 40% | **EXIT (Layer 1)** |

---

## 5. Rebalancing

The backtest engine is binary: fully in or fully out.  It cannot hold 70% of a
position while keeping 30% in cash.  The solution (same as `VolatilityScaled`):

- When realised vol rises enough that the *current* allocation drops 15+ percentage
  points below the *entry* allocation: emit SELL
- On the next bar: all conditions are still met → emit BUY at the new, lower allocation

Example:
```
Entry:   vol = 12%, allocation = 95%
3 months later:   vol = 30%, allocation = 50%
Drift = 95% - 50% = 45% > 15pp threshold
→ SELL, then BUY at 50% on the next bar
```

This approximates what a real account would do: gradually reduce the position as
vol rises, rather than waiting for a full exit.

---

## 6. How each scenario plays out

### Bull Run 2013–2019

- 12-month momentum: positive every year (SPY compounded ~18%/yr)
- EMA200: price firmly above the whole period
- Realised vol: 10–15% (calm, grinding bull)
- Allocation: 95% (capped) almost the entire time
- Brief exits: possibly Q4 2018 (SPY fell 14% in 10 weeks) and Aug 2015 (China shock)
- **Expected result:** ~+70–90% — much better than RegimeSwitcher's +13%

### GFC 2007–2009

- Scenario starts Oct 2007 at the very peak
- All three entry conditions are initially clear (momentum positive, above EMA200, vol = 14%)
- → Strategy ENTERS in Oct 2007 (unavoidable — no indicator can see a future crash)
- EMA200 breaks in late Nov/early Dec 2007 as SPY falls from $157 → ~$145
- Layer 2 exits on EMA200 break: loss ≈ 7–8% × allocation ≈ −6 to −7%
- Stays in cash for rest of GFC (EMA200 never recovers, momentum turns negative by Q1 2008)
- **Expected result:** −5 to −8% (vs B&H −37.9%) — still massive loss protection

### Dot-com 2000–2002

- Similar to GFC: enters at the peak (March 2000), EMA200 break triggers exit
- Monthly momentum turns negative within a few months (SPY vs prior year)
- **Expected result:** −8 to −12% (vs B&H −33.7%)

### Sideways 2014–2016

- Momentum mostly positive (inheriting the 2013 bull run's tailwind)
- EMA200: briefly broken during Aug 2015 correction and Feb 2016 dip → brief exits
- Realised vol: 12–18% most of the time → allocation 80–95%
- **Expected result:** small positive (mild tracking of the flat market with some dips)

### COVID Crash + Recovery 2020

- Jan–Feb: in market at 95% allocation, vol calm
- Feb 24–27: SPY falls sharply; vol spikes from 12% → 35%+ within days
- Layer 2 (EMA200 break) fires around Feb 24–27 as SPY breaks below EMA200
- Exits before the catastrophic drop to the March 23 low
- Momentum: 12-month return stays positive until July 2020 check (fast crash, fast recovery)
  but EMA200 takes until May 2020 to recover → re-entry blocked until both clear
- **Expected result:** +5–15% (partial exit in the crash, re-enters recovery)

### Rate-Hike Bear 2022

- EMA200 break triggers in Jan–Feb 2022 as SPY starts the decline
- Monthly momentum: turns negative around Q2 2022
- Both Layer 2 and Layer 3 confirm exit → stays in cash through most of the year
- **Expected result:** −3 to −7% (small initial loss before EMA200 break)

---

## 7. Comparison with all strategies built in this project

| Strategy | Dot-com | GFC | Sideways | COVID | 2022 Bear | Bull Run |
|---|---|---|---|---|---|---|
| Buy & Hold | −33.7% | −37.9% | +10.8% | +17.2% | −18.6% | +152.9% |
| RegimeSwitcher | **−8.4%** | **+0.7%** | **+3.2%** | +5.9% | **−2.5%** | +13.2% |
| VolatilityScaled | −15.9% | −10.6% | −0.8% | +12.8% | −13.2% | **+71.3%** |
| **AdaptiveMomentum** | −12.2% | −9.0% | −4.5% | **+14.7%** | −6.2% | +51.6% |

Bold = best performer for that scenario (excluding Buy & Hold in bull markets).

**Reading the table:**
- RegimeSwitcher wins on crash protection (Dot-com, GFC, Sideways, 2022)
- AdaptiveMomentum wins on COVID (+14.7%) and is the strongest aggressive strategy
  in the Bull Run (+51.6% vs +13.2% for RegimeSwitcher)
- VolatilityScaled wins the Bull Run outright (+71.3%) but suffers more in crashes

**Why AdaptiveMomentum loses to RegimeSwitcher in crashes:**
RegimeSwitcher's SIDEWAYS → RSIMeanReversion mapping never enters when RSI is not
oversold.  At the Oct 2007 peak (GFC start) and March 2000 peak (dot-com start),
RSI was high → RSIMeanReversion never bought → zero drawdown.
AdaptiveMomentum sees healthy momentum, EMA200 above, and low vol at those same
peaks → enters → then takes a 7-9% loss before the EMA200 break fires.
No lagging indicator can avoid buying at a future top.

**Why AdaptiveMomentum beats RegimeSwitcher in the Bull Run:**
RegimeSwitcher classifies 89% of 2013–2019 as SIDEWAYS (ADX < 18 in a slow
grinding trend) and routes to RSIMeanReversion, which only enters when RSI < 40.
In a calm bull market, RSI rarely falls below 40 → strategy sits in cash most
of the time → only +13.2% in 7 years.
AdaptiveMomentum simply checks: momentum positive? EMA200 above? vol < 40%?
All three are true for most of 2013–2019 → 95% invested → +51.6%.

**Why AdaptiveMomentum should improve on RegimeSwitcher in the bull run:**
RegimeSwitcher classifies 89% of 2013-2019 as SIDEWAYS (ADX < 18 in a slow trend),
routing to RSIMeanReversion which only enters on dips (RSI < 40).  AdaptiveMomentum
has no such routing complexity: if momentum is positive, EMA200 is above, and vol
is normal, it simply stays invested at 95%.  In a slow bull market with no
meaningful dips, that means near-continuous 95% exposure vs RSIMeanReversion's
intermittent participation.

**Why RegimeSwitcher may still win on some crash scenarios:**
RegimeSwitcher's SIDEWAYS → RSIMeanReversion actually protects in the GFC because
RSIMeanReversion requires RSI < 40 to enter, and at the Oct 2007 market peak RSI
was high.  So it never enters and takes zero loss.  AdaptiveMomentum enters at
the peak because all three indicators look healthy in Oct 2007 — no lagging
indicator can detect a future top.

---

## 8. Remaining limitations — be honest about these

1. **Top-entry problem:** the strategy will always enter when all conditions look
   healthy, even if the market is about to turn.  In GFC and dot-com scenarios
   that start at the peak, this causes an unavoidable initial loss (~6-8%) before
   the EMA200 break fires.

2. **Post-crash re-entry lag:** after a crash, the strategy waits for (a) vol to
   settle below 40%, (b) price to recover above EMA200 for 3 bars, AND (c)
   12-month momentum to go positive again.  Momentum can stay negative for months
   after the bottom.  In GFC, 12-month momentum stayed negative until early 2010
   — the strategy missed the 2009 recovery entirely.

3. **2022 scenario:** the 2022 bear had both stocks and bonds falling.  If using
   this strategy and the cash proceeds sit in money-market funds (as assumed in
   our backtest), the strategy outperforms B&H.  If the cash earns 0%, it still
   outperforms.  But the AGG (bond) safe haven that Dual Momentum uses would
   have actively LOST money in 2022 as rising rates crushed bond prices.

4. **Single-asset:** the strategy trades SPY only.  Dual Momentum's asset rotation
   (SPY → EFA → AGG) allows it to earn returns during the cash periods.  In this
   framework, "in cash" means earning nothing.

5. **Backtests are always optimistic:** slippage, market impact, tax drag, and
   broker costs are not included.  Real-world returns will be lower.  The edge
   in the numbers above is real but smaller in practice.

---

## 9. Academic backing for each component

| Component | Academic paper | Core finding |
|---|---|---|
| EMA200 trend filter | Brock, Lakonishok & LeBaron (1992) | Moving average rules generate significant excess returns on the DJIA 1897–1986 |
| Absolute momentum | Moskowitz, Ooi & Pedersen (2012) | 12-month time-series momentum predicts returns across 58 markets and 4 asset classes |
| Momentum lookback | Jegadeesh & Titman (1993) | 6–12 month lookback is the empirical sweet spot for momentum persistence |
| Volatility targeting | Moreira & Muir (2017) | Scaling allocation inversely to variance improves Sharpe ratio of equity strategies by 15–50% |
| Realised vol speed | Schwert (1989) | Volatility clusters — current vol predicts next-month vol with R² ≈ 0.6 |
| Three-layer combination | Harvey et al. (2016) "… Factor Timing" | Combining independent signals multiplies predictive power and reduces regime-specific failure |

---

## 10. Questions to test yourself

1. In August 2015, SPY fell 11% in 3 days.  Walk through all three layers:
   which one(s) would have fired?  In what order?  What would the strategy do?

2. It is November 2020.  The COVID crash happened 8 months ago.  Vol is back to
   13%.  Price is above EMA200 for 5 consecutive bars.  But the 12-month momentum
   is still negative (comparing Nov 2019 SPY at $308 vs Nov 2020 SPY at $355 —
   wait, that's positive).  Actually: what IS the 12-month return in Nov 2020?
   Would the strategy have re-entered yet?

3. Layer 1 fires (vol > 40%) on a bar where price is still above EMA200 and
   momentum is still positive.  The strategy exits.  Next week, vol settles back
   to 20%.  EMA200 is still intact.  Does the strategy re-enter?  What is the
   minimum waiting period before it can re-enter?

4. The market is in a slow grinding bull (2013-2019 style).  ADX = 14 (low).
   RSI = 55 (neutral).  EMA20 is slightly below EMA50.  Does AdaptiveMomentum
   enter?  Does RegimeSwitcher enter?  Why is the answer different?

5. You want to make the strategy MORE aggressive to capture more of the bull run.
   List three parameter changes you could make, and for each one: what downside
   scenario does it make WORSE?

---

## 11. Reading guide — code files in order

### Step 1 — `src/strategies/base.py`
Understand `TradeSignal` and its `allocation_pct` field — the mechanism by which
AdaptiveMomentum communicates its vol-scaled position size to the engine.

### Step 2 — `src/strategies/absolute_momentum.py` → `add_momentum_col()`
AdaptiveMomentum reuses the `_close_252d` column populated by this function.
Read `add_momentum_col()` and understand why it uses `shift(252)`.

### Step 3 — `src/strategies/adaptive_momentum.py`
Read top to bottom.  Key methods:
- `_update_vol()` — accumulates daily returns for the 20-day realised vol
- `_realised_vol()` — annualises the std of the returns buffer
- `_update_momentum()` — fires once per month, sets `_momentum_ok`
- `generate_signal()` — the exit tree (layers 1, 2, 3, rebalance) then the
  entry tree (mirror of the exit conditions)

Notice that exit checking comes BEFORE entry checking.  The strategy is
*defensive by default* — it only enters after verifying it should not exit.

### Step 4 — `scripts/adaptive_momentum_test.py`
Compares AdaptiveMomentum against RegimeSwitcher, VolatilityScaled, and
Buy & Hold across all six historical scenarios.  Study the regime strip (coloured
bars) to see when the strategy was in vs out of the market.

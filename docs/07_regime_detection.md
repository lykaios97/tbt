# 07 — Market Regime Detection & Adaptive Strategy Switching

## What you will learn

By the end of this document you will be able to:

1. Explain what a "market regime" is and why it matters for strategy selection
2. Read the four regimes from a chart using EMAs, ADX, and volatility
3. Understand why a single strategy cannot win in every regime
4. Describe two academic approaches to regime detection (rule-based and statistical)
5. Explain the main risk of regime-switching (lag and whipsaw)
6. Read and reason about the `RegimeDetector` and `RegimeSwitcher` code in this project

---

## 1. The core problem: markets behave differently at different times

Every strategy you have built so far is designed around one type of market behaviour:

| Strategy | Designed for |
|---|---|
| TrendWithProtection | Smooth, rising trends |
| RSIMeanReversion | Choppy, range-bound markets |
| EMA200Regime | Any market — exits to cash in bear regimes |
| AbsoluteMomentum | Long cycles — monthly rebalancing |
| VolatilityScaled | Markets where volatility predicts future volatility |
| CoreSatellite | Blended — core holds, satellite trades dips |

None of them performs well in all six scenarios you tested.  That is not a bug
— it is a fundamental truth about financial markets:

> **The market switches between structurally different states called *regimes*.**
> A strategy tuned for one regime will underperform (or lose money) in another.

Regime-switching is the idea that instead of picking one strategy and hoping
the market cooperates, you *detect* which regime you are in and *route* to the
strategy that historically does best there.

---

## 2. The four main regimes

### 2.1 Bull / Trending Up

**What it looks like:**
- Price is above the 200-day EMA (EMA200)
- EMA20 is above EMA50 (shorter average above longer = uptrend)
- ADX > 25 (trend has momentum behind it)
- Realised volatility is moderate and stable

**What works:** Trend-following strategies, high allocation.  Buying dips
toward the EMA20 in an established uptrend.

**What fails:** Mean-reversion strategies (RSI buy-the-dip) still fire but
the "dips" are shallow and short; opportunity cost is low.

**Historical example:** 2013–2019 bull run.  SPY compounded at ~18 % per year
with only brief corrections below 15 %.

---

### 2.2 Sideways / Ranging

**What it looks like:**
- ADX < 20 (no strong trend in either direction)
- EMA20 and EMA50 are close together and flat
- Price oscillates between a support level and a resistance level
- Bollinger Bands are narrow (low volatility, low directional movement)

**What works:** Mean-reversion.  Buy when RSI dips below 40, sell when RSI
climbs above 60.  The market keeps returning to the middle.

**What fails:** Trend-following.  It buys breakouts that immediately reverse,
generating repeated small losses ("death by a thousand cuts").

**Historical example:** 2014–2016.  SPY went sideways for almost 2 years,
with a 12 % correction in August 2015 and another in early 2016.

---

### 2.3 Bear / Trending Down

**What it looks like:**
- Price is below the EMA200
- EMA20 is below EMA50
- ADX > 25 (strong downtrend)
- Realised volatility is elevated

**What works:** Cash is king.  Exit all positions and wait.  The few
strategies that work (short-selling, inverse ETFs) are outside the scope of
this project.

**What fails:** Everything that buys dips.  In a bear market, every "dip" is
followed by a deeper one.

**Historical examples:** Dot-com 2000–2002, GFC 2007–2009, rate-hike 2022.

---

### 2.4 High Volatility / Crisis

**What it looks like:**
- Sudden, large daily moves in both directions (> 2–3 % per day)
- 20-day realised vol > 25 % annualised (vs. SPY's normal ~15 %)
- The VIX index (fear gauge) spikes above 30
- Price can be above OR below EMA200 — the regime is about *speed* not direction

**What works:** Dramatically reduced allocation.  The strategy should survive,
not profit.  CoreSatellite (70 % core, conservative satellite) is designed for
this.

**What fails:** Any strategy with a large, undiversified position.  Even if
the direction is right, the volatility creates enormous drawdowns.

**Historical examples:** March 2020 COVID crash (SPY fell 34 % in 33 days),
September 2008 Lehman collapse (SPY fell 9 % in a single day).

---

## 3. How to measure each regime: the signals

### 3.1 EMA alignment — direction

```
EMA20 > EMA50 > EMA200   →  bullish alignment  (all short- > long-term)
EMA20 < EMA50 < EMA200   →  bearish alignment
otherwise                →  mixed / transitioning
```

The EMA200 is the most important single line.  Institutional investors (hedge
funds, pension funds) watch the 200-day moving average closely.  A sustained
break below it often signals a regime change.

---

### 3.2 ADX — trend strength

The **Average Directional Index** was developed by J. Welles Wilder in his
1978 book *New Concepts in Technical Trading Systems*.

**Key insight:** ADX measures *whether* a trend exists, not which direction
it is going.  ADX = 40 means a strong trend — it could be strongly up or
strongly down.

| ADX value | Interpretation |
|---|---|
| < 20 | No clear trend — ranging / sideways market |
| 20–25 | Weak trend forming |
| 25–40 | Strong, established trend |
| > 40 | Very strong trend (or panic — crash can register 50+) |

**How it is calculated** (you do not need to memorise this, the code does it):

1. Compute the True Range (TR) = max(High − Low, |High − PrevClose|, |Low − PrevClose|)
2. Compute directional movement: +DM (up-day move) and −DM (down-day move)
3. Smooth both over 14 bars: ADX_14 = EMA of |+DI − −DI| / (+DI + −DI) × 100

---

### 3.3 Realised volatility — speed of movement

```
realised_vol = std(daily_returns_20d) × sqrt(252)
```

Annualised 20-day realised volatility.  SPY's long-run average is around
15 %.  Above 25 % signals elevated stress; above 40 % signals crisis.

This is the same number used by `VolatilityScaled` to set its allocation.

---

### 3.4 RSI level — where we are in the cycle

- RSI consistently above 50 → buyers in control → bullish
- RSI consistently below 50 → sellers in control → bearish
- RSI oscillating between 40 and 60 → neither side winning → sideways

---

## 4. Putting it together: a decision tree

```
                   ┌──────────────────────────────────────┐
                   │   Is 20-day realised vol > 25 %?     │
                   └──────────────┬───────────────────────┘
                         YES      │        NO
                          ↓       │         ↓
          ┌─────────────────┐     │   ┌──────────────────────────┐
          │ HIGH-VOL regime │     │   │ Is price > EMA200        │
          │ → CoreSatellite │     │   │ for 3+ consecutive bars? │
          │  (70% core pos) │     │   └─────────┬────────────────┘
          └─────────────────┘     │        YES  │      NO
                                  │          ↓  │       ↓
                                  │   ┌──────────────┐  ┌─────────────┐
                                  │   │ EMA20 > EMA50│  │ BEAR regime │
                                  │   │  AND ADX≥18? │  │ → AbsMom    │
                                  │   └──────┬───────┘  │  (cash)     │
                                  │     YES  │    NO     └─────────────┘
                                  │       ↓  │     ↓
                                  │     BULL  SIDEWAYS
                                  │  →VolScaled →RSIMean
                                  │             Reversion
                                  └──────────────────────
```

**Known limitation — slow bull markets:**
The BULL condition requires BOTH EMA20 > EMA50 AND ADX ≥ 18.  In slow, grinding
bull markets (e.g., 2013–2019) the market drifts upward without explosive
directional moves, so ADX rarely reaches 18.  This means the 2013–2019 bull run
spent ~89 % of its time classified as SIDEWAYS → RSIMeanReversion.

The result: RegimeSwitcher returned +13 % over 7 years vs +153 % for Buy & Hold.
The primary goal (loss minimisation) was still met — no crash ever exceeded 2.5 %
drawdown — but upside capture was very poor.

**What was tried to fix it** (and why it was reverted):

| BULL signal tried | BullRun | Sideways | GFC | 2022Bear |
|---|---|---|---|---|
| EMA20 > EMA50 AND ADX ≥ 18 (current) | +13 % | **+3 %** | **+1 %** | **−3 %** |
| EMA50 > EMA200 (golden cross) | +44 % | −6 % | −3 % | −6 % |
| EMA20 > EMA50 AND ADX ≥ 18 / VolScaled for SIDEWAYS | +45 % | −6 % | −3 % | −6 % |

The golden-cross approach boosted the BullRun to +44 % but the 2014–2016 sideways
period inherited the golden cross from the 2013 bull run (EMA50 stayed above EMA200
for 74 % of 2014–2016).  That misclassified it as BULL → VolatilityScaled, which
lost −6 % in a flat market.  No simple indicator cleanly separated the two scenarios.

**Conclusion:** EMA+ADX with RSIMeanReversion for SIDEWAYS gives the best loss
protection across all six tested scenarios.  It sacrifices upside in sustained slow
bulls.  For a beginner whose primary goal is capital preservation, this is the right
trade-off.

---

## 5. Academic foundations

### 5.1 Hidden Markov Models (Hamilton, 1989)

James Hamilton's landmark paper *"A New Approach to the Economic Analysis of
Nonstationary Time Series"* showed that US GDP growth switches between two
hidden states (expansion and recession) following a Markov process.  The same
mathematics was applied to equity returns: the market has unobserved states
(regimes) and you can estimate the probability of being in each state from the
data you can observe.

**Practical takeaway:** You never know with certainty which regime you are in.
You only have a probability.  Rule-based detection (what we implement) is a
simpler but more transparent version of the same idea.

### 5.2 Ang & Bekaert (2002) — "International Asset Allocation with Regime Shifts"

Showed that portfolios optimised *within* a single regime outperformed static
global allocations, confirming that regime-aware investing adds real value.

### 5.3 Lo & Hasanhodzic (2009) — "The Heretics of Finance"

Documented how professional technical traders implicitly detect regimes using
indicator combinations almost identical to the rule-based approach above.

### 5.4 Moreira & Muir (2017) — "Volatility-Managed Portfolios"

The academic basis for `VolatilityScaled`.  Showed that simply scaling
allocations down when realised volatility is high (which overlaps with the
high-vol regime) significantly improves Sharpe ratio.

---

## 6. The main risk: lag and whipsaw

Every indicator is a *smoothed* look at the past.  The EMA200 is a 200-bar
rolling average; the ADX uses 14 bars of smoothed directional movement.
This means:

1. **You always detect the regime slightly too late.**  By the time ADX > 25
   confirms a new downtrend, the first 5–10 % of the move is already behind you.

2. **At turning points, the signal can flip back and forth** ("whipsaw"):
   - Price briefly crosses below EMA200 → bear signal → switch to cash
   - Price bounces back above EMA200 next week → bull signal → re-enter
   - Market crashes the week after → bear signal again
   - Each flip costs you slippage and potentially enters at a worse price

**Mitigation techniques used in this project:**
- Require EMA200 cross to hold for 5 consecutive bars before acting (confirmation window)
- Use ADX threshold (> 25) to confirm a real trend, not noise
- Use volatility floor: only switch if vol changes by more than a threshold

---

## 7. How the code works (reading guide)

After reading this document, open these files in order:

### Step 1 — `src/indicators/technical.py` → `add_adx()`

ADX is computed from High, Low, and Close.  The function adds three new
columns: `ADX`, `DI_plus`, `DI_minus`.

### Step 2 — `src/indicators/regime.py` → `RegimeDetector`

A class that receives a row of indicator data and returns a `Regime` enum
value: `BULL`, `SIDEWAYS`, `BEAR`, or `HIGH_VOL`.

Read the `detect()` method and trace through the decision tree in section 4
above.  Compare the thresholds used (`ADX_TREND_THRESHOLD = 18`) against the
ranges in section 3.2.  Note that 18 is intentionally lower than Wilder's
classic 25 — the threshold was tuned down to catch slow bull markets where ADX
rarely exceeds 25 despite a sustained uptrend.

### Step 3 — `src/strategies/regime_switcher.py` → `RegimeSwitcher`

A strategy that holds one instance of each sub-strategy.  On each bar it:
1. Calls `RegimeDetector.detect(row)` to get the current regime
2. Looks up the mapped strategy for that regime
3. Forwards `generate_signal(row, position_open)` to the active sub-strategy
4. When the regime changes, closes the current position cleanly (SELL)

### Step 4 — `scripts/regime_test.py`

Runs `RegimeSwitcher` across all six scenarios and compares it to:
- Buy & Hold
- The best individual strategy in each scenario

---

## 8. Questions to test yourself

1. In a sideways market, why does a trend-following strategy lose money even
   if it never takes a large single loss?

2. ADX = 35, price is below EMA200.  What regime is this and what should the
   bot do?

3. Why does the regime switcher close the current position when the regime
   changes, rather than just holding and waiting?

4. The bot detected a BULL regime and entered at 80 % allocation.  Three days
   later ADX drops to 18.  Should it switch immediately?  What could go wrong?

5. Look at the COVID crash (Feb–March 2020).  What regime sequence did the
   market go through?  In what order would the detector have fired?

---

## 9. Further reading

| Title | Author | Year | Why read it |
|---|---|---|---|
| *New Concepts in Technical Trading Systems* | J. Welles Wilder | 1978 | Original ADX derivation |
| "A New Approach to the Economic Analysis of Nonstationary Time Series" | James Hamilton | 1989 | Foundation of regime-switching models |
| "International Asset Allocation with Regime Shifts" | Ang & Bekaert | 2002 | Practical portfolio application |
| "Volatility-Managed Portfolios" | Moreira & Muir | 2017 | Vol-scaling as regime detection |
| *Advances in Financial Machine Learning* Ch. 2 | Marcos López de Prado | 2018 | Modern ML-based regime labelling |
| "Two Centuries of Trend Following" | Lempérière et al. | 2014 | Why trend-following works across regimes |

# Study Plan & Reading List
### S&P 500 Automated Trading — Zero to Working Strategy

---

## How to Use This Document

Work through the phases in order. Each phase has three parts:

- **Read** — theory and concepts
- **Do** — hands-on code and notebooks
- **Check** — questions you should be able to answer before moving on

Do not skip the checkpoint questions. If you can't answer them, re-read the material.
The questions are not tests — they are the minimum understanding needed for the next phase to make sense.

Estimated time: 6 weeks at roughly 1 hour per day.

---

## Phase 1 — Finance Foundations
**Week 1 | Goal: Understand what you're trading and why prices move**

### Read

| File | What you'll learn |
|------|------------------|
| [docs/01_finance_basics.md](01_finance_basics.md) | What SPY is, OHLCV data format, returns vs raw price |
| [docs/02_market_mechanics.md](02_market_mechanics.md) | Order types, bid/ask spread, trading hours, broker basics |

### Do

1. Run `python scripts/fetch_data.py` to download real SPY price history.
2. Open `notebooks/01_explore_data.ipynb` and run every cell.
3. **Extend it yourself:** change the ticker from `"SPY"` to `"QQQ"` (tech-heavy Nasdaq ETF) and `"GLD"` (gold). Compare the daily return distributions. Which is more volatile? Which had bigger drawdowns in 2020?

### Check — answer these before moving to Phase 2

- What is the difference between price and return? Why does it matter for comparing two assets?
- What does "price is below the 200-day EMA" tell you about the market regime?
- In the return distribution histogram, why is the distribution not perfectly symmetric? What does the left tail represent?

---

## Phase 2 — Risk Management
**Week 2 | Goal: Internalise the 1% rule — this is the most important phase**

### Read

| File | What you'll learn |
|------|------------------|
| [docs/03_risk_management.md](03_risk_management.md) | Stop-losses, position sizing, R/R ratio, drawdown, the Kelly criterion |

Read this document twice, slowly.

### Do

1. Open `notebooks/02_risk_sizing.ipynb` and run all cells.
2. In the losing-streak simulation, change `risk_pct` to `0.20` (20% per trade). Count how many trades it takes to lose 50% of the account.
3. In the win-rate vs R/R chart, find the exact win rate at which a strategy with R/R = 1.5 breaks even.
4. Read `src/risk/manager.py` line by line.
5. **Trace manually on paper:** account = $5,000, SPY entry = $530, stop = $524. How many shares does `position_size()` return? What is the total position cost as a % of account?

### Check

- A trade has entry $530, stop $524, target $542. What is the R/R ratio? Does it meet our minimum?
- After 3 consecutive 1% losses on a $10,000 account, what is the account value? What is the drawdown from peak?
- Why does `AccountState.can_trade()` halt trading at 10% drawdown instead of just letting the strategy keep running?

---

## Phase 3 — Technical Indicators
**Week 3 | Goal: Build visual intuition for each indicator before trusting them in code**

### Read

| File | What you'll learn |
|------|------------------|
| [docs/04_technical_indicators.md](04_technical_indicators.md) | Moving averages, RSI, MACD, Bollinger Bands, ATR, volume |

### Do

1. Read `src/indicators/technical.py`. Focus on `add_rsi()` and `add_atr()`.
2. Trace the RSI formula manually for 5 bars of made-up data (write out gain/loss averages step by step). Check that your result matches what pandas produces.
3. Open `notebooks/03_indicators.ipynb` and run all cells.
4. **In the crossover chart:** find a Golden Cross (green triangle) that *failed* — where price dropped after the signal. Note the date and what was happening in the market at the time.
5. **In the ATR chart:** find the COVID crash (Feb–Mar 2020). What happened to ATR? If your stop was `2 × ATR` during that period, how much wider was it than during a calm market?
6. **Modify a cell:** plot RSI with period=14 vs period=7 on the same axis. Which reacts faster to price moves? Which produces more false signals?

### Check

- ATR = $8, entry = $530. Where is your stop? With a $10,000 account and 1% risk, how many shares can you buy?
- RSI is 72. Should you buy? What does it tell you vs what it does NOT tell you?
- EMA20 just crossed above EMA50 but price is below EMA200. According to the strategy rules, should you enter? Why?

---

## Phase 4 — Strategy & Backtesting
**Week 4 | Goal: Understand what the strategies actually do and read the results honestly**

### Read

| File | What you'll learn |
|------|------------------|
| [docs/05_strategy_design.md](05_strategy_design.md) | Overfitting, in-sample vs out-of-sample, what good metrics look like |

Pay close attention to the overfitting section — this is where most beginners go wrong.

### Do

**Step 1 — Read the strategy code**

Open `src/strategies/base.py`. Understand the `Signal` enum and `TradeSignal` dataclass — every strategy speaks this language.

Open `src/strategies/trend_with_protection.py` and read `_entry_signal()` carefully.
Trace it manually for this bar:
```
close=535, ema20=534, ema50=530, ema200=510
prev_close=529, prev_ema20=528
RSI=52, ATR=5
```
Does the signal fire? Walk through each condition.

Open `src/strategies/rsi_mean_reversion.py` and do the same for a bar where RSI=38 yesterday and RSI=41 today.

**Step 2 — Read the backtest engine**

Open `src/backtest/engine.py`. Three specific things to understand:

1. Why fills happen on the *next* bar's open (search for `rows[i + 1]`). What problem does this prevent?
2. How the trailing stop activates (search for `trailing_stop_trigger_pct`). Draw a diagram of a trade where the trailing stop fires but the hard stop doesn't.
3. Why cash is tracked separately from position value (the comment block at the top of the function explains a bug that caused 17,000% fake returns when this wasn't done).

**Step 3 — Run and analyse**

Run `python scripts/run_backtest.py`. Open the chart in `data/processed/equity_curves.png`.

Then open `notebooks/04_backtest.ipynb` and run all cells.

Current results for context:

| Strategy | Period | Return | Max Drawdown | SPY return |
|----------|--------|--------|-------------|------------|
| TrendWithProtection | 2010–2019 | +15% | 9.9% | +247% |
| TrendWithProtection | 2020–2024 | −1% | 8.3% | +95% |
| RSIMeanReversion | 2010–2019 | +3.6% | 4.6% | +247% |
| RSIMeanReversion | 2020–2024 | +2.8% | 3.7% | +95% |

The defence goal (low drawdown) is partially met. The profit goal is not — both strategies dramatically underperform buy-and-hold. Understanding *why* is the most important exercise in this phase.

### Check

- What is the expected profit per trade for TrendWithProtection? (Use actual win rate and R/R from backtest results, apply the formula from docs/03.)
- With 64 trades over 10 years, how confident should you be in the 43.8% win rate? What sample size would you need to be confident?
- Why does the engine test `Low <= stop_price` rather than `Close <= stop_price`?

---

## Phase 5 — Modify the Strategy Yourself
**Week 5 | Goal: Learn by changing things and observing what breaks**

Run each experiment independently. Record results in a table before trying the next one.
Only change one variable at a time.

| # | What to change | Where | Question to answer |
|---|---------------|-------|--------------------|
| 1 | RSI range from `(40, 65)` to `(35, 70)` | `trend_with_protection.py` line 21–22 | More trades? Better Sharpe? |
| 2 | ATR stop multiplier from `2.0` to `1.5` | `risk/manager.py` `atr_stop_multiplier` | How does win rate change? |
| 3 | Trailing stop trigger from 3% to 5% | `run_backtest.py` call to `run_backtest()` | How does average winning trade change? |
| 4 | Comment out the `ema20 > ema50 > ema200` check | `trend_with_protection.py _entry_signal()` | What happens to drawdown during 2022? |
| 5 | Change `risk_per_trade` from `0.01` to `0.02` | `risk/manager.py` `RiskConfig` | How much does total return scale? By exactly 2×? Why or why not? |

After all five experiments, write one paragraph (in a comment at the top of `run_backtest.py` or in a notebook) describing what you learned about which parameter matters most.

---

## Phase 5b — Advanced Strategies (optional, do before Phase 6)
**Goal: Understand more sophisticated strategy designs and their trade-offs**

These documents stand alone — you can read them in any order after Phase 4.
Each one covers a single strategy or concept in depth, with code reading guides
pointing to the implementation files.

| File | Strategy | Primary goal |
|---|---|---|
| [docs/07_regime_detection.md](07_regime_detection.md) | RegimeSwitcher — routes to different sub-strategies based on market regime | Minimise losses across all conditions |
| [docs/08_dual_momentum.md](08_dual_momentum.md) | Dual Momentum — monthly rotation between SPY, EFA, and AGG based on 12-month momentum | Maximise return while exiting crashes |
| [docs/09_adaptive_momentum.md](09_adaptive_momentum.md) | AdaptiveMomentum — three independent exit layers (vol crisis, EMA200 break, momentum) with vol-targeted sizing | Best overall balance of crash protection and bull-market participation |

**Key comparison to make:** run both strategies across the same six scenarios
(scripts/regime_test.py and scripts/dual_momentum_test.py) and compare:
- Which performs better in crashes?
- Which captures more of the 2013–2019 bull run?
- Which has fewer trades per year?
- Which is easier to understand and verify?

The right answer depends on whether your priority is loss minimisation
(RegimeSwitcher) or return maximisation (Dual Momentum).

---

## Phase 6 — Paper Trading
**Week 6+ | Goal: Bridge from backtest to real-time simulation**

### Read

| File | What you'll learn |
|------|------------------|
| [docs/06_going_live.md](06_going_live.md) | Brokers, Alpaca API, pre-live checklist, tax basics |

### Do

1. Sign up for a free paper trading account at [alpaca.markets](https://alpaca.markets).
2. Run `python scripts/visualize.py` — this shows today's indicators on the chart.
3. Each morning for two weeks, manually check: does SPY currently meet TrendWithProtection's entry conditions? Write it down (date, conditions met/not met, what you would have done, what actually happened).
4. This manual log is your first step toward a live signal script.

**Milestone:** when you can correctly predict from the chart whether the strategy would have entered or exited on a given day, you are ready to start writing the live trading script.

---

---

# Recommended Reading — Papers & Research

Ordered from most accessible to most technical. Read from the top.

---

## Start Here — Plain English

**1. "The Superinvestors of Graham-and-Doddsville" — Warren Buffett (1984)**
> Columbia Business School address, reprinted in Hermes magazine. Freely available online.

The best 10 pages to read before anything else. Buffett examines a group of investors who all beat the market over decades using the same basic framework. Directly addresses whether markets can be beaten and by what kind of edge. Not academic, but more important than most academic papers.

**2. "Principles for Investing Success" — Vanguard Research (2014)**
> Free PDF at vanguard.com

A professional white paper, not academic. Plain English. Covers the long-run data on returns, costs, diversification, and why most active strategies underperform. Read this before the academic papers — it grounds you in what the evidence actually says about retail investing outcomes, which is the context for everything you're building.

---

## Foundational Papers — Read in Order

**3. "Portfolio Selection" — Harry Markowitz (1952)**
> *Journal of Finance*, Vol. 7, No. 1. 14 pages.

The paper that started quantitative finance. Introduces the idea that a portfolio should be evaluated not just on expected return but on variance (risk), and that diversification mathematically reduces risk without reducing return equally. Requires only high-school math. Nobel Prize 1990.

**4. "Efficient Capital Markets: A Review of Empirical Work" — Eugene Fama (1970)**
> *Journal of Finance*, Vol. 25, No. 2. Available free online.

The Efficient Market Hypothesis in full. Defines the three forms (weak, semi-strong, strong) and reviews all evidence available at the time. This is the central argument your trading strategy is betting against. Understanding it precisely tells you what kind of edge is theoretically possible — and what kind isn't.

**5. "Do Stock Prices Move Too Much to Be Justified by Subsequent Changes in Dividends?" — Robert Shiller (1981)**
> *American Economic Review*, Vol. 71, No. 3.

The first rigorous paper showing markets are *not* perfectly efficient. Stocks are far more volatile than underlying earnings and dividends justify. This excess volatility is the foundation of mean-reversion strategies — prices overshoot and correct. Nobel Prize 2013.

**6. "Stock Market Prices Do Not Follow Random Walks: Evidence from a Simple Specification Test" — Lo & MacKinlay (1988)**
> *Review of Financial Studies*, Vol. 1, No. 1. Available on SSRN.

The technical basis for why indicators might work at all. Shows that short-term price changes are not independent of each other — there is measurable autocorrelation. If prices were a true random walk, no technical strategy could work. This paper shows the random walk assumption is wrong, even if the edge is small.

---

## Strategy-Specific Papers

**7. "Simple Technical Trading Rules and the Stochastic Properties of Stock Returns" — Brock, Lakonishok & LeBaron (1992)**
> *Journal of Finance*, Vol. 47, No. 5.

Tests moving average crossovers and trading range breakouts on the Dow Jones from 1897 to 1986. Directly relevant to TrendWithProtection — this paper is the academic evidence base for EMA crossover strategies. Also a good lesson in methodology: how to test a rule without overfitting to historical data.

**8. "Returns to Buying Winners and Selling Losers: Implications for Stock Market Efficiency" — Jegadeesh & Titman (1993)**
> *Journal of Finance*, Vol. 48, No. 1.

The momentum paper. Stocks that performed well over the past 3–12 months tend to continue outperforming. The academic foundation for trend-following strategies. Critically: the effect is real but concentrated in specific holding periods — understanding *why* it works informs when it will stop working.

**9. "Time Series Momentum" — Moskowitz, Ooi & Pedersen (2012)**
> *Journal of Financial Economics*, Vol. 104, No. 2. Available on SSRN.

Extends momentum to a time-series question: is a *single* asset trending up or down? (As opposed to: which stocks beat others?) This is directly relevant to trading SPY as a standalone instrument. Tests across 58 markets and multiple asset classes. One of the most practically useful papers on this list.

**10. "Optimal Momentum: A Global Cross Asset Approach" — Gary Antonacci (2012)**
> Available free at optimalmomentum.com

The original Dual Momentum paper. Tests relative momentum (best-performing asset)
combined with absolute momentum (filter out assets with negative returns) across
four decades and three asset classes. The system that `docs/08_dual_momentum.md`
and `src/strategies/dual_momentum.py` implement. Read this directly alongside the
implementation — each line of code maps to a paragraph in the paper.

**11. "A Century of Evidence on Trend-Following Investing" — Hurst, Ooi & Pedersen (2017)**
> AQR Capital white paper. Free at aqr.com.

Tests trend-following across 67 markets over 100+ years. Written by practitioners for practitioners — readable without a PhD. Shows the core idea behind TrendWithProtection has worked across a very long history, but also shows when and why it fails (crowding, regime changes, transaction costs). Essential reading before going live.

---

## Risk, Psychology & Behaviour — Read Last, Applies Most

**11. "Prospect Theory: An Analysis of Decision Under Risk" — Kahneman & Tversky (1979)**
> *Econometrica*, Vol. 47, No. 2.

The most important paper on this list for a trader. Proves that humans systematically make irrational decisions under uncertainty in predictable ways: we feel losses roughly twice as strongly as equivalent gains, we take profits too early, and we hold losses too long hoping for recovery. These biases are directly why `risk/manager.py` has hard rules — the human brain cannot be trusted to apply them in the moment. Nobel Prize 2002.

**12. "The Illusion of Validity" — Daniel Kahneman (1973)**
> *Psychological Review*, Vol. 80, No. 4.

Shorter and less famous than Prospect Theory, but directly relevant to reading backtest results. Describes how people develop high confidence in predictions even when their track record doesn't justify it. The mechanism that makes overfitting so psychologically compelling — a strategy that looks great in backtests *feels* like evidence of skill even when it isn't. Essential for interpreting your own Phase 4 results honestly.

---

## Reading Order Summary

```
Start here:
  1. Buffett (1984) — Superinvestors
  2. Vanguard (2014) — Principles

Foundations (read alongside Phases 1-3):
  3. Markowitz (1952) — Portfolio theory
  4. Fama (1970) — Efficient markets
  5. Shiller (1981) — Markets overshoot

Strategy evidence (read during Phase 4):
  6. Lo & MacKinlay (1988) — Prices aren't random walks
  7. Brock et al. (1992) — Moving average evidence
  8. Jegadeesh & Titman (1993) — Momentum
  9. Moskowitz et al. (2012) — Time series momentum
 10. Antonacci (2012) — Dual momentum (read alongside docs/08_dual_momentum.md)
 11. Hurst et al. (2017) — Century of trend-following

Before going live (Phase 6):
 12. Kahneman & Tversky (1979) — Prospect theory
 13. Kahneman (1973) — Illusion of validity
```

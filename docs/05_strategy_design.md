# Strategy Design and Backtesting

## The Danger of Overfitting

The biggest mistake beginners make: tune a strategy until it looks great on historical data,
then deploy it and lose money. This is called **overfitting** or **curve-fitting**.

Rules to avoid it:

1. **Keep it simple.** More parameters = more ways to overfit.
2. **Split your data.** Use 2010–2019 to build the strategy ("in-sample"). Test it on
   2020–2024 without changing anything ("out-of-sample"). If it fails out-of-sample, it's overfit.
3. **Understand every rule.** If you can't explain *why* a rule should work, remove it.
4. **Fewer signals, not more.** Most profitable strategies trade 10–30 times per year, not 300.

---

## Our Baseline Strategy: Trend + Protection

This strategy is designed to catch medium-term uptrends in SPY while protecting capital.

### Entry Conditions (all must be true)

1. SPY close > EMA(200) — we are in a bull regime
2. EMA(20) crosses above EMA(50) — fresh uptrend signal
3. RSI(14) between 50 and 70 — not overbought
4. Volume today > 20-day average volume — signal is confirmed

### Exit Conditions (first one hit)

1. EMA(20) crosses below EMA(50) — trend reversed
2. Stop-loss hit: entry_price − 2×ATR(14)
3. Trailing stop: if price rises 3% above entry, trail stop at −1.5% from peak

### Position Sizing

- Risk exactly 1% of account per trade
- Stop distance = 2×ATR at time of entry
- Shares = (account × 0.01) / (2×ATR)

---

## What Good Backtest Results Look Like

| Metric | Minimum acceptable |
|--------|------------------|
| Annual return | > 8% (beat buy-and-hold treasury bonds) |
| Max drawdown | < 20% |
| Sharpe ratio | > 1.0 |
| Win rate | > 40% (with R/R ≥ 2, this is profitable) |
| Number of trades | > 30 (enough to be statistically meaningful) |

### Sharpe Ratio

```
Sharpe = (strategy_return - risk_free_rate) / std_dev_of_returns
```

A Sharpe > 1 means you're earning more than 1 unit of return per unit of risk. SPY
buy-and-hold has a Sharpe of ~0.5–0.7.

---

## Common Pitfalls

| Pitfall | How to avoid |
|---------|-------------|
| **Look-ahead bias** | Never use future data in calculations |
| **Survivorship bias** | Our data (SPY) isn't affected — it rebalances over time |
| **Transaction costs ignored** | Always include slippage (0.02%) |
| **Optimising on test set** | Only look at out-of-sample results after strategy is finalised |
| **No stop-losses** | Always have a stop |

---

## The Strategy Development Loop

```
1. Form a hypothesis ("breakouts after consolidation work")
2. Define precise rules (no ambiguity)
3. Backtest on in-sample data (2010–2019)
4. Review metrics — are they meaningful? (>30 trades)
5. Test on out-of-sample data (2020–2024) WITHOUT modifying
6. If it passes, paper-trade for 1–3 months
7. If paper trading looks good, deploy with tiny real capital
8. Scale up only after 3+ months of real results
```

---

## Next Step

Run `scripts/run_backtest.py` to see the baseline strategy's results.
Then open `notebooks/04_backtest.ipynb` for an interactive deep-dive.

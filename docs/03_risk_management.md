# Risk Management — The Most Important Chapter

Most traders lose money not because they can't pick direction, but because they bet too
much on losing trades and too little on winning ones. Risk management fixes this.

---

## The 1% Rule

> **Never risk more than 1% of your total account on a single trade.**

Example: Account = $10,000. Max loss per trade = $100.

If you buy SPY at $530 and place a stop-loss at $525 (risk = $5/share), then:

```
shares = max_loss / risk_per_share = $100 / $5 = 20 shares
position_value = 20 × $530 = $10,600
```

You would need margin or to cap at 19 shares. The exact formula is in `src/risk/manager.py`.

---

## Stop-Loss Orders

A **stop-loss** is an order that automatically closes your trade if price moves against you.

Types we use:
- **Fixed stop:** Set at a fixed % below entry (e.g., -1.5% from entry).
- **ATR-based stop:** Uses Average True Range (a volatility measure) to set stop distance.
  In volatile markets, the stop widens automatically so you aren't stopped out by noise.
- **Trailing stop:** Moves up with price, locks in profits.

**We ALWAYS use a stop-loss. No exceptions.**

---

## Risk/Reward Ratio

Before entering any trade, calculate:

```
R/R = potential_profit / potential_loss
```

We only take trades where R/R ≥ 2 (i.e., target profit is at least 2× the stop distance).

Example:
- Entry: $530
- Stop: $525 (risk = $5)
- Target: $540 (reward = $10)
- R/R = 10 / 5 = 2.0 ✓

If your R/R is 2:1 and you win 50% of trades, you are profitable:
```
expectancy = (0.5 × 2R) - (0.5 × 1R) = +0.5R per trade
```

---

## Drawdown

**Drawdown** = how far your account has fallen from its peak.

```
drawdown = (peak_value - current_value) / peak_value
```

Set a **maximum drawdown limit** — if your account drops 10% from peak, stop trading and
review. This is hard-coded in the backtest engine.

---

## The Kelly Criterion (Advanced)

Kelly tells you the optimal fraction of your account to risk per trade:

```
kelly_fraction = (win_rate × avg_win / avg_loss - (1 - win_rate)) / (avg_win / avg_loss)
```

We use **half-Kelly** in practice (multiply by 0.5) because Kelly assumes perfect knowledge
of win rate, which you never have.

---

## Position Sizing Summary

```python
# From src/risk/manager.py
def position_size(account_value, entry_price, stop_price, risk_pct=0.01):
    max_loss = account_value * risk_pct
    risk_per_share = entry_price - stop_price   # for long trades
    shares = int(max_loss / risk_per_share)
    return shares
```

---

## Key Rules Summary

1. Risk ≤ 1% of account per trade.
2. Always set a stop-loss before entering.
3. Only enter if R/R ≥ 2.
4. Stop all trading if drawdown hits 10%.
5. Never add to a losing position ("averaging down").

---

## Next Step

Read [Technical Indicators](04_technical_indicators.md) to learn what signals we'll use to
decide when to enter and exit trades.

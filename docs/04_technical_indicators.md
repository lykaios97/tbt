# Technical Indicators

Technical indicators are mathematical transformations of price/volume data. They don't
predict the future — they describe the current state of price momentum, trend, and volatility.

We compute all of these in `src/indicators/technical.py`.

---

## Moving Averages

A moving average **smooths out noise** in price, revealing the underlying trend.

### Simple Moving Average (SMA)

```
SMA(n) = average of the last n closing prices
```

The **200-day SMA** is the most watched line in the market. Price above it = bullish.
Price below it = bearish.

### Exponential Moving Average (EMA)

Like SMA but recent prices get more weight. Responds faster to price changes.

```python
ema = df['Close'].ewm(span=n, adjust=False).mean()
```

**Crossover signal:**
- EMA(20) crosses above EMA(50) → potential uptrend starting (buy signal)
- EMA(20) crosses below EMA(50) → potential downtrend (exit signal)

---

## RSI — Relative Strength Index

RSI measures how fast price has been moving, scaled 0–100.

```
RSI = 100 - (100 / (1 + RS))
RS = avg_gain_over_n_periods / avg_loss_over_n_periods
```

Standard period: **14 days**.

| RSI level | Interpretation |
|-----------|---------------|
| < 30 | Oversold — price may bounce (potential buy) |
| > 70 | Overbought — price may pull back (potential exit) |
| 50 | Neutral/trend confirmation |

**Important:** RSI in a strong downtrend can stay < 30 for weeks. Never buy just because
RSI is < 30. Use it as one filter among several.

---

## MACD — Moving Average Convergence Divergence

MACD = EMA(12) − EMA(26)

Then a **signal line** = EMA(9) of MACD.

Signals:
- MACD crosses above signal line → bullish momentum
- MACD crosses below signal line → bearish momentum
- **MACD histogram** (MACD − signal) growing → momentum accelerating

---

## Bollinger Bands

Three lines around price:
- **Middle band:** SMA(20)
- **Upper band:** SMA(20) + 2 × std dev
- **Lower band:** SMA(20) − 2 × std dev

Price touches lower band in an uptrend = potential mean-reversion buy.
Price touches upper band = price is extended, potential exit.

---

## ATR — Average True Range

Measures **volatility** — how much price typically moves per day.

```
true_range = max(
    high - low,
    abs(high - prev_close),
    abs(low - prev_close)
)
ATR(14) = EMA(14) of true_range
```

We use ATR to set **dynamic stop-losses**:
```
stop_price = entry_price - (2 × ATR)
```

A 2×ATR stop means price has to move more than twice the typical daily range against you
before you're stopped out — filters out random noise.

---

## Volume

Volume confirms signals. A breakout on **high volume** is more reliable than on low volume.

We use volume as a filter: only take signals when volume is above its 20-day average.

---

## Indicator Combinations We'll Use

Our main strategy (`src/strategies/trend_with_protection.py`) uses:

| Indicator | Role |
|-----------|------|
| EMA(20) / EMA(50) crossover | Entry signal |
| RSI(14) > 50 | Trend confirmation filter |
| ATR(14) × 2 | Stop-loss distance |
| Volume > SMA_volume(20) | Signal quality filter |
| EMA(200) | Market regime filter (only buy when price > EMA200) |

---

## Next Step

Read [Strategy Design](05_strategy_design.md), then run `notebooks/03_indicators.ipynb`
to visualise these on real SPY data.

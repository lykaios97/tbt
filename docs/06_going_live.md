# Going Live — Paper Trading and Real Accounts

## The Three Stages

```
Backtest → Paper Trading → Real Money (tiny) → Scale Up
```

Never skip a stage. Each stage catches different failure modes.

---

## Stage 1: Backtest (done in this project)

What it catches: logical errors, obviously broken strategies.
What it misses: slippage, emotional decisions, API outages, real-world market impact.

---

## Stage 2: Paper Trading

Paper trading = simulating with fake money but using real-time market data.

**Use Alpaca's paper trading account:**

1. Sign up at [alpaca.markets](https://alpaca.markets) (free)
2. Get a paper trading API key (in the dashboard)
3. Run our paper trading script (coming in a future iteration)

Run for at least **1–3 months** before using real money. Why?
- Catches bugs in your live execution code
- Tests your psychology (watching fake losses is still uncomfortable)
- Validates that your broker fills match your backtest assumptions

---

## Stage 3: Real Money (tiny)

Start with an amount you can afford to lose completely — treat it as tuition.

Suggested amounts:
- Minimum: $1,000 (enough to buy 1–2 shares of SPY)
- Comfortable start: $5,000–$10,000

With $5,000 and the 1% rule, max loss per trade = $50. This keeps stakes low while
you build trust in the system.

**Never start with your life savings. Never.**

---

## Alpaca API Integration (Python)

```python
import alpaca_trade_api as tradeapi

# Store keys in .env, never in code
api = tradeapi.REST(
    key_id=os.getenv('ALPACA_API_KEY'),
    secret_key=os.getenv('ALPACA_SECRET_KEY'),
    base_url='https://paper-api.alpaca.markets'  # paper trading URL
)

# Place a buy order
api.submit_order(
    symbol='SPY',
    qty=10,
    side='buy',
    type='limit',
    limit_price=530.00,
    time_in_force='day'
)
```

Install: `pip install alpaca-trade-api`

---

## Pre-Live Checklist

- [ ] Strategy has been backtested on out-of-sample data
- [ ] Paper-traded for at least 1 month
- [ ] Paper trading results roughly match backtest
- [ ] Stop-losses are tested and working
- [ ] Max drawdown circuit-breaker is coded and tested
- [ ] You understand every line of the execution code
- [ ] API keys are in `.env`, not in code
- [ ] You have a "kill switch" to cancel all orders and close positions

---

## Tax Considerations (US)

- Gains from assets held < 1 year are taxed as ordinary income (short-term capital gains).
- Gains from assets held > 1 year get preferential rates (long-term capital gains).
- Our strategy likely generates mostly short-term gains — factor ~20–37% tax into your
  return expectations.
- Keep records. Brokers provide tax forms (1099-B) but keep your own logs too.

*Not tax advice — consult a tax professional.*

---

## When to Stop (Circuit Breakers)

Hard rules to code into your live system:

1. **Daily loss limit:** If account is down >2% today, stop all trading for the day.
2. **Drawdown limit:** If account is down >10% from peak, stop all trading, review strategy.
3. **Consecutive losses:** 5 losses in a row → pause and review before continuing.

These rules keep a bug or bad market from wiping you out.

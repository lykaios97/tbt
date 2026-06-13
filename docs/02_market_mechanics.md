# Market Mechanics

## Order Types

| Order | Behaviour | When to use |
|-------|-----------|-------------|
| **Market order** | Executes immediately at current price | Urgent entry/exit |
| **Limit order** | Executes only at your specified price or better | Precise entries |
| **Stop order** | Becomes a market order when price hits your stop | Stop-losses |
| **Stop-limit** | Becomes a limit order at the stop — may not fill | Use with caution |

**For automated strategies, we use limit orders for entries and stop orders for exits.**

---

## Bid / Ask Spread

At any moment two prices exist:

- **Bid** — the highest price a buyer will pay.
- **Ask** — the lowest price a seller will accept.

The spread is `ask - bid`. For SPY it is typically **$0.01** (1 cent). For small stocks it can be
$0.10+. Every time you trade, you pay half the spread on entry and half on exit.

In backtesting, always account for spread. We add a **slippage** cost of 0.01% per trade.

---

## Trading Hours

| Session | Time (ET) | Notes |
|---------|-----------|-------|
| Pre-market | 4:00 AM – 9:30 AM | Thin, volatile. Avoid. |
| Regular session | 9:30 AM – 4:00 PM | All our trades happen here. |
| After-hours | 4:00 PM – 8:00 PM | Thin, volatile. Avoid. |

**We only trade during regular session hours.** The first and last 30 minutes are the most
volatile — strategies often skip 9:30–10:00 AM.

---

## Slippage and Commissions

Real costs erode paper profits:

- **Commission:** Most retail brokers (IBKR, Schwab, Fidelity) charge $0 for stock trades now.
- **Slippage:** The difference between your expected fill price and actual fill. Budget 0.01–0.05%
  per trade for SPY.

In our backtest engine (`src/backtest/engine.py`) we simulate 0.02% round-trip cost per trade.

---

## Brokers with Automation APIs

When you're ready to go live, these brokers have Python-accessible APIs:

| Broker | API | Notes |
|--------|-----|-------|
| **Alpaca** | REST + WebSocket | Free paper trading, no minimum balance |
| **Interactive Brokers (IBKR)** | `ib_insync` library | Professional-grade, complex |
| **Tradier** | REST | Simple, good for options later |

**Start with Alpaca's paper trading account** — it's free and lets you test a live strategy
without real money. We'll cover this in [Going Live](06_going_live.md).

---

## Next Step

Read [Risk Management](03_risk_management.md) — this is the most important doc in the project.

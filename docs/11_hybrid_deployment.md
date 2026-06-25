# Deploying HybridMomentum in Real Life

This document covers how to take the HybridMomentum strategy from backtest to live
trading. It assumes you have read `docs/06_going_live.md` for the general principles.

---

## What the strategy does in production

Once a month (last trading day), it asks one question:

> *"Is the S&P 500 in a BULL regime right now?"*

- **Yes** (EMA20 > EMA50 and price above EMA200) → hold the #1 market-cap stock
  from the universe (currently AAPL, MSFT, or NVDA depending on the month)
- **No** → hold whichever of SPY, EFA, or AGG has the best 12-month momentum;
  if all three are negative, hold AGG as a bond safe haven

That is one trade per month, sometimes zero. It is fully compatible with manual execution.

---

## Phase 1 — Paper trade (1–3 months)

Run `scripts/market_cap_rotation_test.py` on the last day of each month. Record what
the strategy says to hold, but do not trade real money yet. Goals:

- Verify the signals feel sensible before you trust them with capital
- Build intuition for how often the regime flips and what triggers a switch
- Catch any data quality issues (e.g. yfinance returning a bad adjusted price)

---

## Phase 2 — Brokerage setup

**Recommended brokers:** Interactive Brokers (IBKR) or Fidelity

| Broker | Why |
|---|---|
| Interactive Brokers | Best for automation later (Python API), low margin rates, full stock + ETF access |
| Fidelity | Fractional shares (important for high-price stocks like BRK-B), good for manual trading |
| Schwab / TD Ameritrade | Also good; similar fractional share support |

**Account type: use a tax-advantaged account if possible.**
The strategy rotates monthly, so most gains are short-term (taxed as ordinary income
at up to 37%). A Roth IRA or traditional IRA shelters all of this. In a taxable account,
tax drag can reduce the effective CAGR by 1–3 percentage points.

If using a taxable account:
- Track the wash-sale rule (cannot repurchase a sold security within 30 days at a loss and claim the loss)
- Budget for short-term capital gains each April
- Consider tax-loss harvesting in December

---

## Phase 3 — Monthly execution workflow

On the **last trading day of each month** (about 30 minutes):

1. Run the signal script to get this month's holding
2. Compare to the current holding — if no change, do nothing
3. If a switch is needed:
   - Sell the current position (market order near close, or limit order)
   - Wait for settlement (T+1 for stocks/ETFs in the US since 2024)
   - Buy the new position with the full proceeds
4. Log the trade: date, sold, bought, reason (regime + momentum signal)

Nothing needs to be automated. A calendar reminder on the last business day of each
month is sufficient.

---

## Phase 4 — Annual maintenance

| Task | Frequency | Why |
|---|---|---|
| Re-fetch `shares_outstanding` | Annually | Buybacks change ranking (AAPL retired ~40% of shares since 2013) |
| Review universe membership | Every 2–3 years | Add companies entering the top-cap tier; remove those that have permanently left |
| Verify adjusted price data | Monthly before trade | yfinance occasionally has bad split/dividend adjustments that corrupt 252-day signals |
| Tax record reconciliation | End of year | Brokers provide 1099-B but keep your own trade log |

---

## Capital sizing

| Starting capital | Approach |
|---|---|
| Under $5,000 | Run the DualMomentum leg only (SPY / EFA / AGG) — excellent Sharpe (0.78), simpler, no concentration risk |
| $5,000 – $50,000 | Full HybridMomentum; use fractional shares for BRK-B and high-price stocks |
| Over $50,000 | Full strategy, round lots; consider splitting entry across 2–3 days to reduce market-impact risk |

Do not deploy 100% of net worth on day one. A sensible starting allocation is 20–50%
of investable assets, growing as you build trust in the signals over real market cycles.

---

## Key risks to understand before going live

**Concentration risk**
When the regime is BULL, the portfolio is 100% in one stock. If NVDA or AAPL drops
30–40% in a single month — which is possible — that is your full portfolio. The regime
detector will eventually flip to BEAR/HIGH_VOL and rotate to bonds, but not before
meaningful losses are crystallised.

**Regime lag**
EMA20/EMA50 crossovers look back 20–50 days. In a fast crash (COVID March 2020:
-34% in 33 calendar days), the regime flips to BEAR only after the market has already
fallen significantly. Expect real drawdowns to be slightly larger than the backtest figures.

**The 2022 problem (bond safe haven failure)**
In 2022, the Fed raised rates aggressively. Both equities AND AGG bonds fell simultaneously
(-18% SPY, -13% AGG). DualMomentum's safe-haven assumption broke down. There is no
perfect hedge for simultaneous equity + bond bear markets; accepting a -20% year is part
of the strategy's honest risk profile.

**Data dependency**
yfinance is free but not production-grade. Occasional errors in adjusted prices (bad
split adjustments, wrong dividend data) can flip a momentum signal incorrectly. Before
executing any large trade, cross-check the signal against a second source: the raw
Yahoo Finance website, Google Finance, or Stooq.

**Shares outstanding staleness**
The MCR ranking uses a shares figure fetched once and cached. After a stock split or a
major buyback cycle, the ranking can change without the code knowing. Re-run
`fetch_shares()` at the start of each year.

---

## Automation path (optional, for later)

The monthly cadence makes full automation optional. If you want it:

1. **Signal generation** — the existing Python scripts already do this; schedule them
   with a cron job or GitHub Actions workflow on the last trading day of each month
2. **Order execution** — Interactive Brokers Python API (`ib_insync` library) can
   submit market or limit orders programmatically
3. **Alerting** — send the signal output via email or SMS before auto-executing, so
   you can review and override if something looks wrong
4. **Kill switch** — always have a manual override that cancels all pending orders and
   closes all positions in one command

See `docs/06_going_live.md` for the Alpaca paper-trading API as a lower-friction
starting point before wiring up IBKR.

---

## Backtest performance summary (reference)

All figures from `scripts/longterm_comparison.py` and `scripts/market_cap_rotation_test.py`.

### 63-year simulation (1963–2026, $10,000 initial)

| Strategy | CAGR | Max Drawdown | Sharpe | Final value |
|---|---|---|---|---|
| HybridMomentum | **+11.59%** | -50.1% | 0.63 | **$10,461,061** |
| DualMomentum | +10.41% | **-33.7%** | **0.78** | $5,326,820 |
| Buy & Hold S&P 500 | +8.87% | -55.2% | 0.60 | $2,189,545 |
| MarketCapRotation | +7.87% | -90.6% | 0.42 | $1,217,586 |
| RegimeSwitcher | +0.05% | -22.9% | 0.03 | $10,311 |

### 6-scenario stress test (from `scripts/market_cap_rotation_test.py`)

| Scenario | SPY drawdown | Hybrid return | vs B&H |
|---|---|---|---|
| Dot-com crash (2000–2002) | -33.7% | -15.7% | +18.0% |
| GFC (2007–2009) | -37.9% | **-3.0%** | +34.9% |
| Sideways (2014–2016) | +10.8% | +16.0% | +5.2% |
| COVID crash + recovery (2020) | +17.2% | +39.7% | +22.5% |
| Rate-hike bear (2022) | -18.6% | -20.2% | -1.6% |
| Bull run (2013–2019) | +152.9% | **+206.8%** | +53.9% |

The only scenario where Hybrid underperformed B&H was 2022 (simultaneous equity and
bond crash — a known structural weakness with no clean solution).

---

## Decision tree for a live signal

```
Last trading day of month
│
├─ Fetch daily SPY close prices (last 250+ days)
├─ Compute EMA20, EMA50, EMA200
├─ Compute realised vol (20-day)
│
├─ Is realised vol > 25%? ──YES──► HIGH_VOL → DualMomentum signal
│
├─ Is price above EMA200? ──NO───► BEAR → DualMomentum signal
│
├─ Is EMA20 > EMA50? ──NO────────► SIDEWAYS → DualMomentum signal
│
└─ YES ──────────────────────────► BULL
       │
       ├─ Fetch today's close for: GE XOM MSFT AAPL GOOGL AMZN META NVDA JNJ JPM BRK-B
       ├─ Fetch shares_outstanding (cached, refresh annually)
       ├─ Compute market cap = price × shares
       └─ Hold the symbol with the highest market cap

DualMomentum signal:
├─ Compute 12-month return for SPY and EFA
├─ Pick winner (higher return)
├─ Is winner's 12-month return > 0%?
│   YES → hold the winner (SPY or EFA)
│   NO  → hold AGG (bond safe haven)
```

*Generated by Claude Code — see `src/strategies/hybrid_momentum.py` for implementation.*

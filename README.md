# S&P 500 Automated Trading — Learn & Build

A self-contained project for learning systematic trading from zero finance knowledge.

**Primary goal:** Minimize losses.  **Secondary goal:** Maximize profits.

---

## Learning Roadmap

Work through these in order. Each doc in `docs/` pairs with a notebook in `notebooks/`.

| Step | Doc | Notebook | What you learn |
|------|-----|----------|----------------|
| 1 | [Finance Basics](docs/01_finance_basics.md) | `notebooks/01_explore_data.ipynb` | What S&P500 is, how ETFs work, reading a price chart |
| 2 | [Market Mechanics](docs/02_market_mechanics.md) | — | Orders, bid/ask spread, slippage, broker basics |
| 3 | [Risk Management](docs/03_risk_management.md) | `notebooks/02_risk_sizing.ipynb` | Stop-losses, position sizing, the Kelly criterion |
| 4 | [Technical Indicators](docs/04_technical_indicators.md) | `notebooks/03_indicators.ipynb` | Moving averages, RSI, MACD, Bollinger Bands |
| 5 | [Strategy Design](docs/05_strategy_design.md) | `notebooks/04_backtest.ipynb` | How to design, test, and NOT overfit a strategy |
| 6 | [Going Live](docs/06_going_live.md) | — | Paper trading, broker APIs, checklist before real money |

---

## Project Layout

```
f/
├── docs/           # Learning guides (read these first)
├── notebooks/      # Interactive exploration (run after each doc)
├── src/
│   ├── data/       # Download and cache market data
│   ├── indicators/ # Technical indicator calculations
│   ├── strategies/ # Trading strategy implementations
│   ├── backtest/   # Backtesting engine
│   └── risk/       # Position sizing and stop-loss logic
├── scripts/        # Runnable scripts (fetch data, run backtest, visualise)
└── data/           # Downloaded price data (git-ignored)
```

---

## Quick Start

```bash
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Download S&P500 (SPY ETF) historical data
python scripts/fetch_data.py

# 3. Run a backtest of the baseline strategy
python scripts/run_backtest.py

# 4. Open notebooks for interactive learning
jupyter notebook notebooks/
```

---

## The Strategy Philosophy

This project is built around **defence-first trading**:

1. **Never lose more than 1% of your account on a single trade.**  
   (Position sizing rule — see `src/risk/manager.py`)

2. **Only enter when the setup is clear.**  
   Ambiguous signals = no trade.

3. **Let winners run, cut losers fast.**  
   Trailing stop-losses automate this.

4. **Backtest everything before risking real money.**

---

## Disclaimer

This is an educational project. Nothing here is financial advice. Automated trading carries real risk of loss. Always paper-trade (simulate) before using real money, and never risk money you cannot afford to lose.

"""
Run backtests for both strategies and compare results.

Run: python scripts/run_backtest.py

Output:
  - Console summary (metrics for both strategies + buy-and-hold benchmark)
  - Equity curve chart saved to data/processed/equity_curves.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import matplotlib.pyplot as plt
import pandas as pd

from src.backtest.engine import run_backtest
from src.data.fetcher import fetch_ohlcv, load_cached
from src.indicators.technical import add_all_indicators
from src.strategies.rsi_mean_reversion import RSIMeanReversion
from src.strategies.trend_with_protection import TrendWithProtection

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INITIAL_CAPITAL = 10_000.0
IN_SAMPLE_END = "2019-12-31"
OUT_SAMPLE_START = "2020-01-01"


def load_data():
    df = load_cached("SPY")
    if df is None:
        print("No cached data found. Downloading...")
        df = fetch_ohlcv("SPY", start="2010-01-01", end="2024-12-31")
    return add_all_indicators(df)


def buy_and_hold_equity(df: pd.DataFrame, capital: float) -> pd.Series:
    """Benchmark: buy on first day, hold until last day."""
    shares = capital / df["Close"].iloc[0]
    return df["Close"] * shares


def print_trade_table(trades, label: str):
    if not trades:
        print(f"\n{label}: no trades")
        return
    print(f"\n{label} — trade log:")
    print(f"  {'Date':>12}  {'Entry':>8}  {'Exit':>8}  {'Shares':>6}  {'P&L':>9}  {'Reason'}")
    print(f"  {'-'*12}  {'-'*8}  {'-'*8}  {'-'*6}  {'-'*9}  {'-'*20}")
    for t in trades[-10:]:  # show last 10 trades
        print(f"  {t.entry_date:>12}  {t.entry_price:>8.2f}  {t.exit_price:>8.2f}  {t.shares:>6}  {t.pnl:>+9.2f}  {t.exit_reason}")
    if len(trades) > 10:
        print(f"  ... ({len(trades) - 10} earlier trades)")


def run():
    print("Loading and preparing data...")
    df = load_data()

    # Split: in-sample for development, out-of-sample for honest evaluation
    df_in = df[df.index <= IN_SAMPLE_END]
    df_out = df[df.index >= OUT_SAMPLE_START]

    strategies = {
        "TrendWithProtection": TrendWithProtection(),
        "RSIMeanReversion": RSIMeanReversion(),
    }

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Strategy Comparison — SPY", fontsize=14)

    for col, (name, strategy) in enumerate(strategies.items()):
        for row_idx, (label, data) in enumerate([("In-sample 2010–2019", df_in), ("Out-of-sample 2020–2024", df_out)]):
            result = run_backtest(data, strategy, initial_capital=INITIAL_CAPITAL)
            bah = buy_and_hold_equity(data, INITIAL_CAPITAL)

            print(f"\n{'='*60}")
            print(f"  {name} | {label}")
            print(result.summary())
            print_trade_table(result.trades, name)

            ax = axes[row_idx][col]
            result.equity_curve.plot(ax=ax, label=name, color="steelblue")
            bah.plot(ax=ax, label="Buy & Hold", color="orange", linestyle="--", alpha=0.7)
            ax.set_title(f"{name}\n{label}")
            ax.set_ylabel("Portfolio Value ($)")
            ax.legend(fontsize=8)
            ax.grid(True, alpha=0.3)

            # Reset strategy state between runs
            strategy.__init__(**{
                k: getattr(strategy, k)
                for k in strategy.__init__.__code__.co_varnames[1:strategy.__init__.__code__.co_argcount]
                if hasattr(strategy, k)
            })

    plt.tight_layout()
    out_path = OUTPUT_DIR / "equity_curves.png"
    plt.savefig(out_path, dpi=150)
    print(f"\nChart saved to {out_path}")
    plt.show()


if __name__ == "__main__":
    run()

"""
RSI Mean Reversion — a simpler alternative strategy for comparison.

Idea: after a sharp pullback in an uptrend, price tends to bounce.
We buy the dip and exit quickly.

Entry (all must be true):
  1. Price > EMA(200)   — stay in bull regime
  2. RSI dips below 35  — oversold / sharp pullback
  3. Close > EMA(50)    — still above medium-term trend

Exit:
  1. RSI rises above 60 — momentum restored
  2. Stop-loss: entry - 1.5 × ATR

Note: this trades more frequently than TrendWithProtection but with smaller targets.
Compare the two in scripts/run_backtest.py.
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal


class RSIMeanReversion(BaseStrategy):
    def __init__(self, rsi_oversold: float = 35, rsi_exit: float = 60):
        self.rsi_oversold = rsi_oversold
        self.rsi_exit = rsi_exit

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close = row["Close"]
        ema50 = row.get("EMA_50")
        ema200 = row.get("EMA_200")
        rsi = row.get("RSI")
        atr = row.get("ATR")

        if any(pd.isna(v) for v in [ema50, ema200, rsi, atr]):
            return TradeSignal(Signal.HOLD, "indicators not ready")

        if not position_open:
            return self._entry_signal(close, ema50, ema200, rsi, atr)
        else:
            return self._exit_signal(rsi)

    def _entry_signal(self, close, ema50, ema200, rsi, atr):
        if close < ema200:
            return TradeSignal(Signal.HOLD, "bear regime")
        if close < ema50:
            return TradeSignal(Signal.HOLD, "price below EMA50")
        if rsi > self.rsi_oversold:
            return TradeSignal(Signal.HOLD, f"RSI {rsi:.1f} not oversold")

        stop = close - 1.5 * atr
        target = close + 3 * atr
        return TradeSignal(
            Signal.BUY,
            reason=f"RSI oversold={rsi:.1f}, above EMA50, bull regime",
            stop_price=stop,
            target_price=target,
        )

    def _exit_signal(self, rsi):
        if rsi >= self.rsi_exit:
            return TradeSignal(Signal.SELL, f"RSI recovered to {rsi:.1f}")
        return TradeSignal(Signal.HOLD, "waiting for RSI recovery")

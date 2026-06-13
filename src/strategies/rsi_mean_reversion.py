"""
RSI Mean Reversion — a simpler alternative strategy for comparison.

Idea: after a sharp pullback in an uptrend, price tends to bounce.
We buy the dip and exit quickly.

Entry (all must be true):
  1. Price > EMA(200)   — stay in bull regime
  2. RSI dips below 40  — meaningful pullback (35 was too rare for SPY)
  3. RSI today > RSI yesterday — momentum turning up again

Exit:
  1. RSI rises above 60 — momentum restored
  2. Stop-loss: entry - 1.5 × ATR

Why RSI < 40 not < 30:
  SPY RSI spends almost no time below 35 in bull regimes.
  Using < 40 captures the meaningful dips without waiting for extreme readings.

Note: this trades more frequently than TrendWithProtection but with smaller targets.
Compare the two in scripts/run_backtest.py.
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal


class RSIMeanReversion(BaseStrategy):
    def __init__(self, rsi_oversold: float = 40, rsi_exit: float = 60):
        self.rsi_oversold = rsi_oversold
        self.rsi_exit = rsi_exit
        self._prev_rsi: float | None = None

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close = row["Close"]
        ema200 = row.get("EMA_200")
        rsi = row.get("RSI")
        atr = row.get("ATR")

        if any(pd.isna(v) for v in [ema200, rsi, atr]):
            self._prev_rsi = rsi if not pd.isna(rsi) else self._prev_rsi
            return TradeSignal(Signal.HOLD, "indicators not ready")

        if not position_open:
            signal = self._entry_signal(close, ema200, rsi, atr)
        else:
            signal = self._exit_signal(rsi)

        self._prev_rsi = rsi
        return signal

    def _entry_signal(self, close, ema200, rsi, atr):
        if close < ema200:
            return TradeSignal(Signal.HOLD, "bear regime")

        # RSI must be oversold AND starting to turn up
        if rsi >= self.rsi_oversold:
            return TradeSignal(Signal.HOLD, f"RSI {rsi:.1f} not oversold")

        if self._prev_rsi is None or rsi <= self._prev_rsi:
            return TradeSignal(Signal.HOLD, "RSI not yet turning up")

        stop = close - 1.5 * atr
        target = close + 3 * atr
        return TradeSignal(
            Signal.BUY,
            reason=f"RSI oversold+turning: {self._prev_rsi:.1f} -> {rsi:.1f}",
            stop_price=stop,
            target_price=target,
        )

    def _exit_signal(self, rsi):
        if rsi >= self.rsi_exit:
            return TradeSignal(Signal.SELL, f"RSI recovered to {rsi:.1f}")
        return TradeSignal(Signal.HOLD, "waiting for RSI recovery")

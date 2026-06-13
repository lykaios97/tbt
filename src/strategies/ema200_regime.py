"""
EMA200 Regime Filter — the simplest possible defensive strategy.

Rule: hold SPY when price is above EMA200, go to cash when it falls below.
No active entry timing, no RSI, no crossover — just the regime filter.

This serves as a defensive baseline: it shows how much value the simple
"get out in bear markets" rule adds vs buy-and-hold, before any active
trading is layered on top.

Entry:  price closes above EMA200 (after being below it)
Exit:   price closes below EMA200 for 2 consecutive days
        (2-day confirmation reduces whipsaw around the line)
Stop:   entry - 2*ATR (required by the backtest engine)
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal


class EMA200Regime(BaseStrategy):
    def __init__(self, confirmation_days: int = 2):
        self.confirmation_days = confirmation_days
        self._days_below: int = 0
        self._prev_above: bool = False

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close = row["Close"]
        ema200 = row.get("EMA_200")
        atr = row.get("ATR")

        if pd.isna(ema200) or pd.isna(atr):
            return TradeSignal(Signal.HOLD, "indicators not ready")

        above_ema200 = close > ema200

        if not position_open:
            if above_ema200 and not self._prev_above:
                # Price just crossed back above EMA200 — enter
                stop = close - 2 * atr
                self._days_below = 0
                self._prev_above = above_ema200
                return TradeSignal(
                    Signal.BUY,
                    reason="price crossed above EMA200 (bull regime)",
                    stop_price=stop,
                )
        else:
            if not above_ema200:
                self._days_below += 1
            else:
                self._days_below = 0

            if self._days_below >= self.confirmation_days:
                self._prev_above = above_ema200
                return TradeSignal(Signal.SELL, f"price below EMA200 for {self._days_below} days")

        self._prev_above = above_ema200
        return TradeSignal(Signal.HOLD, "in regime" if position_open else "waiting for regime")

"""
Trend Following with ATR-based Protection — our primary strategy.

Entry (all conditions must be true):
  1. Price > EMA(200)           — bull market regime
  2. EMA(20) just crossed above EMA(50) — fresh uptrend
  3. RSI between 50 and 70      — trending but not overbought
  4. Volume > 20-day avg volume — conviction confirmation

Exit (first condition hit):
  1. EMA(20) crosses below EMA(50)   — trend reversal
  2. Price hits the ATR stop-loss    — handled by backtest engine
  3. Trailing stop once 3% profit reached — handled by backtest engine

See docs/05_strategy_design.md for the full rationale.
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal


class TrendWithProtection(BaseStrategy):
    def __init__(
        self,
        rsi_min: float = 50,
        rsi_max: float = 70,
        volume_filter: bool = True,
    ):
        self.rsi_min = rsi_min
        self.rsi_max = rsi_max
        self.volume_filter = volume_filter
        self._prev_ema20: float | None = None
        self._prev_ema50: float | None = None

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        ema20 = row.get("EMA_20")
        ema50 = row.get("EMA_50")
        ema200 = row.get("EMA_200")
        rsi = row.get("RSI")
        atr = row.get("ATR")
        close = row["Close"]
        volume = row.get("Volume", 0)
        vol_avg = row.get("Volume_SMA_20", 0)

        # Require all indicators to be present (first N bars will be NaN)
        required = [ema20, ema50, ema200, rsi, atr]
        if any(pd.isna(v) for v in required):
            self._update_prev(ema20, ema50)
            return TradeSignal(Signal.HOLD, "indicators not ready")

        if not position_open:
            signal = self._entry_signal(close, ema20, ema50, ema200, rsi, atr, volume, vol_avg)
        else:
            signal = self._exit_signal(ema20, ema50)

        self._update_prev(ema20, ema50)
        return signal

    def _entry_signal(self, close, ema20, ema50, ema200, rsi, atr, volume, vol_avg):
        # Regime filter: only buy in a bull market
        if close < ema200:
            return TradeSignal(Signal.HOLD, "price below EMA200 (bear regime)")

        # Crossover: EMA20 just crossed above EMA50
        crossed_up = (
            self._prev_ema20 is not None
            and self._prev_ema50 is not None
            and self._prev_ema20 <= self._prev_ema50
            and ema20 > ema50
        )
        if not crossed_up:
            return TradeSignal(Signal.HOLD, "no EMA crossover")

        # RSI filter
        if not (self.rsi_min <= rsi <= self.rsi_max):
            return TradeSignal(Signal.HOLD, f"RSI {rsi:.1f} outside [{self.rsi_min}, {self.rsi_max}]")

        # Volume filter
        if self.volume_filter and vol_avg > 0 and volume < vol_avg:
            return TradeSignal(Signal.HOLD, "below-average volume")

        stop = close - 2 * atr
        target = close + 4 * atr  # R/R = 2:1 minimum
        return TradeSignal(
            Signal.BUY,
            reason=f"EMA crossover, RSI={rsi:.1f}, regime=bull",
            stop_price=stop,
            target_price=target,
        )

    def _exit_signal(self, ema20, ema50):
        # EMA20 crossed below EMA50 = trend reversed
        crossed_down = (
            self._prev_ema20 is not None
            and self._prev_ema50 is not None
            and self._prev_ema20 >= self._prev_ema50
            and ema20 < ema50
        )
        if crossed_down:
            return TradeSignal(Signal.SELL, "EMA20 crossed below EMA50")
        return TradeSignal(Signal.HOLD, "holding position")

    def _update_prev(self, ema20, ema50):
        self._prev_ema20 = ema20
        self._prev_ema50 = ema50

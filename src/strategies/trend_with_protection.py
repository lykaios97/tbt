"""
Trend Following with ATR-based Protection — our primary strategy.

Concept: "buy the dip within an uptrend". In a confirmed uptrend, price
regularly pulls back to the EMA20 line and then bounces. We enter on the
bounce and use ATR to size our stop.

Entry (all conditions must be true):
  1. EMA20 > EMA50 > EMA200   — aligned uptrend across all timeframes
  2. Close was <= EMA20 yesterday AND close > EMA20 today
                               — price pulled back to EMA20 and bounced
  3. RSI between 40 and 65    — pulled back but still healthy momentum
  4. ATR available             — volatility known (needed for stop sizing)

Exit (first condition hit):
  1. EMA20 crosses below EMA50  — trend reversal signal
  2. Stop-loss: entry - 2*ATR   — handled by backtest engine
  3. Trailing stop (3% trigger, 1.5% trail) — handled by backtest engine

Why this approach vs crossover-only:
  On daily SPY, EMA20/50 crossovers happen ~3-6 times per decade.
  Pullbacks to EMA20 in an uptrend happen ~10-20 times per year.
  More trades = more statistical validity for backtesting.

See docs/05_strategy_design.md for the full rationale.
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal


class TrendWithProtection(BaseStrategy):
    def __init__(
        self,
        rsi_min: float = 40,
        rsi_max: float = 65,
    ):
        self.rsi_min = rsi_min
        self.rsi_max = rsi_max
        self._prev_close: float | None = None
        self._prev_ema20: float | None = None
        self._prev_ema50: float | None = None

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        ema20 = row.get("EMA_20")
        ema50 = row.get("EMA_50")
        ema200 = row.get("EMA_200")
        rsi = row.get("RSI")
        atr = row.get("ATR")
        close = row["Close"]

        required = [ema20, ema50, ema200, rsi, atr]
        if any(pd.isna(v) for v in required):
            self._update_prev(close, ema20, ema50)
            return TradeSignal(Signal.HOLD, "indicators not ready")

        if not position_open:
            signal = self._entry_signal(close, ema20, ema50, ema200, rsi, atr)
        else:
            signal = self._exit_signal(ema20, ema50)

        self._update_prev(close, ema20, ema50)
        return signal

    def _entry_signal(self, close, ema20, ema50, ema200, rsi, atr):
        # All three EMAs must be in bullish alignment
        if not (ema20 > ema50 > ema200):
            return TradeSignal(Signal.HOLD, "EMAs not aligned bullish")

        # Price must have touched or dipped below EMA20 yesterday and recovered today
        if self._prev_close is None or self._prev_ema20 is None:
            return TradeSignal(Signal.HOLD, "no previous bar")

        touched_ema20 = self._prev_close <= self._prev_ema20 * 1.005  # within 0.5% of EMA20
        bounced = close > ema20
        if not (touched_ema20 and bounced):
            return TradeSignal(Signal.HOLD, "no pullback-bounce off EMA20")

        # RSI confirms healthy momentum, not extended
        if not (self.rsi_min <= rsi <= self.rsi_max):
            return TradeSignal(Signal.HOLD, f"RSI {rsi:.1f} outside [{self.rsi_min}, {self.rsi_max}]")

        stop = close - 2 * atr
        target = close + 4 * atr  # 2:1 risk/reward
        return TradeSignal(
            Signal.BUY,
            reason=f"pullback-bounce off EMA20, RSI={rsi:.1f}, aligned trend",
            stop_price=stop,
            target_price=target,
        )

    def _exit_signal(self, ema20, ema50):
        # Trend reversal: EMA20 crossed below EMA50
        crossed_down = (
            self._prev_ema20 is not None
            and self._prev_ema50 is not None
            and self._prev_ema20 >= self._prev_ema50
            and ema20 < ema50
        )
        if crossed_down:
            return TradeSignal(Signal.SELL, "EMA20 crossed below EMA50")
        return TradeSignal(Signal.HOLD, "holding position")

    def _update_prev(self, close, ema20, ema50):
        self._prev_close = close
        self._prev_ema20 = ema20
        self._prev_ema50 = ema50

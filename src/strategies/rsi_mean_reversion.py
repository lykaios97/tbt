"""
RSI Mean Reversion — a simpler alternative strategy for comparison.
RSI 均值回归——一种更简单的对比备选策略。

Idea: after a sharp pullback in an uptrend, price tends to bounce.
思路：在上升趋势中急剧回调后，价格往往会出现反弹。
We buy the dip and exit quickly.
我们买入回调并快速退出。

Entry (all must be true):
入场条件（所有条件必须同时满足）：
  1. Price > EMA(200)   — stay in bull regime
  1. 价格 > EMA(200)    — 保持在多头趋势中
  2. RSI dips below 40  — meaningful pullback (35 was too rare for SPY)
  2. RSI 跌破 40        — 有意义的回调（35 对 SPY 而言过于罕见）
  3. RSI today > RSI yesterday — momentum turning up again
  3. 今日 RSI > 昨日 RSI     — 动能再次向上转变

Exit:
退场条件：
  1. RSI rises above 60 — momentum restored
  1. RSI 升至 60 以上   — 动能恢复
  2. Stop-loss: entry - 1.5 × ATR
  2. 止损：入场价 - 1.5 × ATR

Why RSI < 40 not < 30:
为何选择 RSI < 40 而非 < 30：
  SPY RSI spends almost no time below 35 in bull regimes.
  在多头趋势中，SPY 的 RSI 几乎不会跌至 35 以下。
  Using < 40 captures the meaningful dips without waiting for extreme readings.
  使用 < 40 可捕捉有意义的回调，而无需等待极端读数。

Note: this trades more frequently than TrendWithProtection but with smaller targets.
注意：此策略比 TrendWithProtection 交易更频繁，但目标价位更小。
Compare the two in scripts/run_backtest.py.
可在 scripts/run_backtest.py 中对两者进行对比。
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
        # RSI 必须处于超卖状态且开始向上转变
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

"""
EMA200 Regime Filter — the simplest possible defensive strategy.
EMA200 趋势过滤器——最简单的防御性策略。

Rule: hold SPY when price is above EMA200, go to cash when it falls below.
规则：当价格高于 EMA200 时持有 SPY，跌破时转为现金。
No active entry timing, no RSI, no crossover — just the regime filter.
无主动入场时机判断，无 RSI，无均线交叉——仅使用趋势过滤器。

This serves as a defensive baseline: it shows how much value the simple
此策略作为防御性基准：它展示了简单的
"get out in bear markets" rule adds vs buy-and-hold, before any active
"熊市撤离"规则相对于买入持有策略的价值，在叠加任何主动
trading is layered on top.
交易逻辑之前的表现对比。

Entry:  price closes above EMA200 (after being below it)
入场：价格收盘高于 EMA200（此前曾低于该线）
Exit:   price closes below EMA200 for 2 consecutive days
退场：价格连续 2 个交易日收盘低于 EMA200
        (2-day confirmation reduces whipsaw around the line)
        （2 日确认机制可减少在均线附近的反复震荡）
Stop:   entry - 2*ATR (required by the backtest engine)
止损：  入场价 - 2×ATR（回测引擎要求）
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
                # 价格刚刚重新突破 EMA200 上方——入场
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

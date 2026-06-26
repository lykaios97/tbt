"""
Trend Following with ATR-based Protection — our primary strategy.
趋势跟踪结合 ATR 保护——本项目的主策略。

Concept: "buy the dip within an uptrend". In a confirmed uptrend, price
概念："在上升趋势中买入回调"。在确认的上升趋势中，价格
regularly pulls back to the EMA20 line and then bounces. We enter on the
会定期回调至 EMA20 线后反弹。我们在
bounce and use ATR to size our stop.
反弹时入场，并用 ATR 来确定止损位。

Entry (all conditions must be true):
入场条件（所有条件必须同时满足）：
  1. EMA20 > EMA50 > EMA200   — aligned uptrend across all timeframes
  1. EMA20 > EMA50 > EMA200   — 多周期均线多头排列
  2. Close was <= EMA20 yesterday AND close > EMA20 today
  2. 昨日收盘价 <= EMA20 且今日收盘价 > EMA20
                               — price pulled back to EMA20 and bounced
                               — 价格回调至 EMA20 后反弹
  3. RSI between 40 and 65    — pulled back but still healthy momentum
  3. RSI 在 40 到 65 之间    — 已回调但动能仍然健康
  4. ATR available             — volatility known (needed for stop sizing)
  4. ATR 可用                  — 波动率已知（止损计算所需）

Exit (first condition hit):
退场条件（满足其一即触发）：
  1. EMA20 crosses below EMA50  — trend reversal signal
  1. EMA20 下穿 EMA50           — 趋势反转信号
  2. Stop-loss: entry - 2*ATR   — handled by backtest engine
  2. 止损：入场价 - 2×ATR       — 由回测引擎处理
  3. Trailing stop (3% trigger, 1.5% trail) — handled by backtest engine
  3. 跟踪止损（3% 触发，1.5% 追踪）       — 由回测引擎处理

Why this approach vs crossover-only:
为何优于纯均线交叉策略：
  On daily SPY, EMA20/50 crossovers happen ~3-6 times per decade.
  在 SPY 日线上，EMA20/50 交叉每十年约发生 3-6 次。
  Pullbacks to EMA20 in an uptrend happen ~10-20 times per year.
  上升趋势中回调至 EMA20 每年约发生 10-20 次。
  More trades = more statistical validity for backtesting.
  更多交易 = 回测结果具有更强的统计意义。

See docs/05_strategy_design.md for the full rationale.
完整设计说明请参阅 docs/05_strategy_design.md。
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
        # 三条均线必须呈多头排列
        if not (ema20 > ema50 > ema200):
            return TradeSignal(Signal.HOLD, "EMAs not aligned bullish")

        # Price must have touched or dipped below EMA20 yesterday and recovered today
        # 昨日价格必须触及或跌破 EMA20，今日必须收复
        if self._prev_close is None or self._prev_ema20 is None:
            return TradeSignal(Signal.HOLD, "no previous bar")

        touched_ema20 = self._prev_close <= self._prev_ema20 * 1.005  # within 0.5% of EMA20
        # 昨日收盘价在 EMA20 的 0.5% 范围内
        bounced = close > ema20
        if not (touched_ema20 and bounced):
            return TradeSignal(Signal.HOLD, "no pullback-bounce off EMA20")

        # RSI confirms healthy momentum, not extended
        # RSI 确认动能健康，未过度延伸
        if not (self.rsi_min <= rsi <= self.rsi_max):
            return TradeSignal(Signal.HOLD, f"RSI {rsi:.1f} outside [{self.rsi_min}, {self.rsi_max}]")

        stop = close - 2 * atr
        target = close + 4 * atr  # 2:1 risk/reward
        # 2:1 风险收益比
        return TradeSignal(
            Signal.BUY,
            reason=f"pullback-bounce off EMA20, RSI={rsi:.1f}, aligned trend",
            stop_price=stop,
            target_price=target,
        )

    def _exit_signal(self, ema20, ema50):
        # Trend reversal: EMA20 crossed below EMA50
        # 趋势反转：EMA20 下穿 EMA50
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

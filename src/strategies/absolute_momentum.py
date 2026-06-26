"""
Absolute Momentum (Time-Series Momentum) — Gary Antonacci (2012).
绝对动量（时间序列动量）——Gary Antonacci（2012年）。

Academic backing: Moskowitz, Ooi & Pedersen (2012); Antonacci (2014).
学术依据：Moskowitz、Ooi 与 Pedersen（2012年）；Antonacci（2014年）。

Core idea: if an asset's own return over the past N months is positive,
核心思路：若某资产在过去 N 个月的自身收益为正，
it tends to keep going up. If negative, it tends to keep falling.
则其往往继续上涨；若为负，则往往继续下跌。
This is called "absolute" or "time-series" momentum — we compare the
这称为"绝对"动量或"时间序列"动量——我们将资产与
asset to its own past, not to other assets.
其自身的历史表现进行比较，而非与其他资产对比。

Rules (checked on the first bar of each month):
规则（每月第一根 K 线时检查）：
  - 12-month SPY return > 0 AND price > EMA200 → invest 80% of account
  - SPY 12 个月收益 > 0 且价格 > EMA200 → 投入账户的 80%
  - Either condition fails → exit to 100% cash
  - 任一条件不满足 → 退出至 100% 现金

Why this balances profit vs loss:
为何该策略能平衡盈亏：
  - In bull markets: almost always invested at 80% → captures most gains
  - 在牛市中：几乎始终以 80% 持仓→ 捕获大部分涨幅
  - In bear markets: 12-month return turns negative → exits to cash
  - 在熊市中：12 个月收益转负 → 退出至现金
  - The lag (12-month lookback) means we miss the first ~10% of each crash,
  - 滞后效应（12 个月回望期）意味着我们会错过每次崩溃的最初约 10%，
    but we avoid the remaining 30-45%. Net win over full cycles.
    但可规避后续的 30-45%。在完整周期内净收益为正。

Historical stats (1974-2024, per Antonacci):
历史统计数据（1974-2024年，来源：Antonacci）：
  Annual return: ~13%   Max drawdown: ~20%   Sharpe: ~0.9
  年化收益：约 13%      最大回撤：约 20%      夏普比率：约 0.9
  vs SPY buy-and-hold:  ~10%              ~55%          ~0.5
  对比 SPY 买入持有：  约 10%             约 55%         约 0.5
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal

ALLOCATION = 0.80          # invest 80% of account when signal is on
# 信号触发时投入账户的 80%
LOOKBACK_DAYS = 252        # 12 months of trading days
# 12 个月的交易日数


class AbsoluteMomentum(BaseStrategy):
    def __init__(self, allocation: float = ALLOCATION, lookback: int = LOOKBACK_DAYS):
        self.allocation = allocation
        self.lookback = lookback
        self._month: int = -1   # track month to only recheck monthly
        # 记录月份，仅每月重新评估一次

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close = row["Close"]
        ema200 = row.get("EMA_200")
        date = row.name if hasattr(row, "name") else None

        if pd.isna(ema200):
            return TradeSignal(Signal.HOLD, "EMA200 not ready")

        # Only re-evaluate on the first bar of each month (reduces trading costs)
        # 仅在每月第一根 K 线时重新评估（降低交易成本）
        current_month = date.month if date is not None else -1
        if current_month == self._month:
            return TradeSignal(Signal.HOLD, "same month — holding current position")
        self._month = current_month

        # 12-month momentum: is SPY higher than it was 252 trading days ago?
        # 12 个月动量：SPY 当前是否高于 252 个交易日前？
        past_close = row.get(f"_close_{self.lookback}d")  # populated by add_momentum_col
        # 由 add_momentum_col 函数填充
        if past_close is None or pd.isna(past_close):
            return TradeSignal(Signal.HOLD, "insufficient history for momentum")

        momentum_positive = close > past_close
        above_ema200 = close > ema200

        if momentum_positive and above_ema200:
            if position_open:
                return TradeSignal(Signal.HOLD, "momentum on — staying invested")
            return TradeSignal(
                Signal.BUY,
                reason=f"12m momentum positive, above EMA200 — invest {self.allocation:.0%}",
                allocation_pct=self.allocation,
            )
        else:
            reason_parts = []
            if not momentum_positive:
                reason_parts.append("12m momentum negative")
            if not above_ema200:
                reason_parts.append("below EMA200")
            reason = " + ".join(reason_parts)
            if position_open:
                return TradeSignal(Signal.SELL, f"exit to cash: {reason}")
            return TradeSignal(Signal.HOLD, f"cash: {reason}")


def add_momentum_col(df: pd.DataFrame, lookback: int = LOOKBACK_DAYS) -> pd.DataFrame:
    """Add a lagged close column so AbsoluteMomentum can check 12m return.
    添加滞后收盘价列，供 AbsoluteMomentum 检查 12 个月收益使用。"""
    df = df.copy()
    df[f"_close_{lookback}d"] = df["Close"].shift(lookback)
    return df

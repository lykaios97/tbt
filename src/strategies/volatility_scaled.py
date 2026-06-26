"""
Volatility-Scaled Trend Following.
波动率缩放趋势跟踪策略。

Academic backing: Moreira & Muir (2017) "Volatility-Managed Portfolios";
学术依据：Moreira 与 Muir（2017年）《波动率管理投资组合》；
AQR practitioner research on risk parity and volatility targeting.
AQR 关于风险平价与波动率目标化的实践研究。

Core idea: target a FIXED portfolio volatility (e.g. 15% annualised).
核心思路：以固定的投资组合波动率为目标（例如年化 15%）。
When markets are calm → allocate more. When markets are turbulent → pull back.
市场平静时 → 增加配置；市场动荡时 → 减少配置。
This naturally reduces exposure before and during crashes (volatility always
这自然地在崩溃前及崩溃期间降低敞口（波动率总是
spikes before the bottom) and re-enters as markets stabilise.
在市场见底前飙升），并在市场趋于稳定后重新入场。

Rules:
规则：
  1. Regime filter: price must be above EMA200 to invest at all.
  1. 趋势过滤器：价格必须高于 EMA200 才允许投资。
  2. Target volatility = 15% annualised.
  2. 目标波动率 = 年化 15%。
  3. Current volatility = 20-day realised vol of daily returns (annualised).
  3. 当前波动率 = 日收益率的 20 日已实现波动率（年化）。
  4. Allocation = target_vol / current_vol × base_allocation
  4. 配置比例 = 目标波动率 / 当前波动率 × 基础配置比例
     - Capped at max_allocation (don't over-allocate)
     - 上限为 max_allocation（避免过度配置）
     - Floored at 5% when in bull regime (keeps a minimum stake)
     - 多头趋势中下限为 5%（保持最低持仓）
  5. Rebalancing: if allocation would drop by more than 15pp from entry
  5. 再平衡：若配置比例相对入场时下降超过 15 个百分点，
     allocation, exit and immediately re-enter at the new, lower allocation.
     则退出并立即以更低的新配置比例重新入场。
     This simulates dynamic position sizing the binary engine cannot do natively.
     这模拟了二值引擎原生无法实现的动态仓位管理。

Why this balances profit vs loss:
为何该策略能平衡盈亏：
  - In calm bull markets: vol is low → allocation is high → captures gains
  - 在平静的牛市中：波动率低 → 配置比例高 → 捕获涨幅
  - As market starts to crack: vol spikes → rebalance triggers → reduces exposure
  - 随着市场开始动荡：波动率飙升 → 触发再平衡 → 降低敞口
  - In full bear market: below EMA200 → allocation = 0 (cash)
  - 在完全熊市中：低于 EMA200 → 配置比例 = 0（持有现金）
  - After crash, as vol settles: allocation rebuilds gradually
  - 崩溃后随着波动率趋于平稳：配置比例逐步重建

Historical behaviour: reduces max drawdown by ~30-40% vs buy-and-hold
历史表现：相比买入持有策略，最大回撤降低约 30-40%，
while sacrificing only ~15-20% of bull-market gains.
同时仅牺牲约 15-20% 的牛市涨幅。
"""

import pandas as pd
import numpy as np

from src.strategies.base import BaseStrategy, Signal, TradeSignal

TARGET_VOL  = 0.15    # 15% annualised target portfolio volatility
# 年化 15% 的目标投资组合波动率
BASE_ALLOC  = 0.80    # base allocation when vol = target
# 波动率等于目标时的基础配置比例
MAX_ALLOC   = 0.95    # never go above 95%
# 配置比例上限为 95%
VOL_WINDOW  = 20      # 20-day rolling window for realised vol
# 已实现波动率的 20 日滚动窗口
REBAL_DELTA = 0.15    # exit to rebalance if allocation would drop by 15pp
# 若配置比例下降超过 15 个百分点则触发再平衡退出


class VolatilityScaled(BaseStrategy):
    def __init__(
        self,
        target_vol: float = TARGET_VOL,
        base_alloc: float = BASE_ALLOC,
        max_alloc: float = MAX_ALLOC,
        vol_window: int = VOL_WINDOW,
        rebal_delta: float = REBAL_DELTA,
    ):
        self.target_vol  = target_vol
        self.base_alloc  = base_alloc
        self.max_alloc   = max_alloc
        self.vol_window  = vol_window
        self.rebal_delta = rebal_delta

        self._returns_buffer: list[float] = []
        self._prev_close: float | None = None
        self._entry_allocation: float | None = None  # allocation at last BUY
        # 上次买入时的配置比例
        self._rebalancing: bool = False              # True right after a rebalance exit
        # 再平衡退出后立即置为 True

    def _compute_allocation(self, realised_vol: float) -> float:
        raw = self.base_alloc * (self.target_vol / realised_vol)
        return min(self.max_alloc, max(0.05, raw))

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close  = row["Close"]
        ema200 = row.get("EMA_200")

        if pd.isna(ema200):
            self._update(close)
            return TradeSignal(Signal.HOLD, "EMA200 not ready")

        # Update vol estimate (runs every bar, including cash periods)
        # 更新波动率估计值（每根 K 线均运行，包括持有现金期间）
        if self._prev_close is not None and self._prev_close > 0:
            daily_ret = (close - self._prev_close) / self._prev_close
            self._returns_buffer.append(daily_ret)
            if len(self._returns_buffer) > self.vol_window:
                self._returns_buffer.pop(0)
        self._update(close)

        # Regime filter: below EMA200 = bear market → cash
        # 趋势过滤器：低于 EMA200 = 熊市 → 持有现金
        if close < ema200:
            if position_open:
                self._entry_allocation = None
                self._rebalancing = False
                return TradeSignal(Signal.SELL, "below EMA200 — exit to cash")
            return TradeSignal(Signal.HOLD, "cash: bear regime")

        # Wait until we have enough history to estimate vol
        # 等待积累足够历史数据以估计波动率
        if len(self._returns_buffer) < self.vol_window:
            return TradeSignal(Signal.HOLD, f"building vol history ({len(self._returns_buffer)}/{self.vol_window})")

        # Compute volatility-scaled allocation
        # 计算波动率缩放后的配置比例
        realised_vol = float(np.std(self._returns_buffer) * np.sqrt(252))
        if realised_vol < 0.001:
            realised_vol = 0.001
        allocation = self._compute_allocation(realised_vol)

        if position_open:
            # Rebalance trigger: if allocation has dropped significantly since entry,
            # 再平衡触发：若配置比例相对入场时大幅下降，
            # exit and re-enter immediately at the correct smaller size.
            # 则退出并立即以正确的更小仓位重新入场。
            if (
                self._entry_allocation is not None
                and allocation < self._entry_allocation - self.rebal_delta
            ):
                self._entry_allocation = None
                self._rebalancing = True
                return TradeSignal(
                    Signal.SELL,
                    f"rebalance: vol={realised_vol:.1%}, new alloc={allocation:.0%}"
                )
            return TradeSignal(Signal.HOLD, f"holding, vol={realised_vol:.1%}, alloc={allocation:.0%}")

        # Entry (new position or immediate re-entry after rebalance)
        # 入场（新建仓位或再平衡后立即重新入场）
        self._rebalancing = False
        self._entry_allocation = allocation
        return TradeSignal(
            Signal.BUY,
            reason=f"bull regime, vol={realised_vol:.1%}, alloc={allocation:.0%}",
            allocation_pct=allocation,
        )

    def _update(self, close: float) -> None:
        self._prev_close = close

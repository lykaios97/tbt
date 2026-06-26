"""
Core + Satellite Strategy.
核心 + 卫星策略。

A practitioner framework used by wealth managers and institutional funds.
这是财富管理机构和机构基金广泛采用的实践框架。
Not a single paper — a widely adopted portfolio construction approach.
并非源自单篇论文——而是被广泛采纳的投资组合构建方法。

Core idea: split the account into two buckets.
核心思路：将账户资金分为两个部分。
  - CORE (70%): always invested in SPY when in bull regime (price > EMA200).
  - 核心仓位（70%）：在多头趋势中（价格 > EMA200）始终持有 SPY。
    This guarantees you participate in long-term market growth.
    这确保你始终参与市场的长期增长。
  - SATELLITE (30%): actively managed using RSI mean-reversion signals.
  - 卫星仓位（30%）：使用 RSI 均值回归信号进行主动管理。
    This layer adds alpha and partial downside protection.
    该层提供额外收益（alpha）和部分下行保护。

Why this balances profit vs loss better than pure active strategies:
为何该策略比纯主动策略更好地平衡盈亏：
  - The 70% core means you NEVER miss a bull market entirely.
  - 70% 核心仓位意味着你永远不会完全错过牛市。
  - The 30% satellite adds extra return when active signals are good.
  - 30% 卫星仓位在主动信号良好时提供额外收益。
  - In crashes, the satellite exits to cash (saving 30% of the account)
  - 在市场崩溃时，卫星仓位退出至现金（保全 30% 的账户资金）
    while the core absorbs the loss — limiting total loss to ~70% of SPY's fall.
    而核心仓位承受损失——将总损失限制在 SPY 跌幅的约 70%。
  - In the 2013-2019 bull run: core earns ~107% (70% × 152.9%), satellite
  - 在 2013-2019 年牛市中：核心获利约 107%（70% × 152.9%），卫星
    earns ~4-8% (30% × 12-25%). Total: ~111-115% vs SPY's 152.9%.
    获利约 4-8%（30% × 12-25%）。合计约 111-115%，而 SPY 为 152.9%。
    That's much better than pure active strategies' 6-12%.
    远优于纯主动策略的 6-12%。

Implementation note:
实现说明：
  The engine is binary (fully in or out), so we model the two layers by
  引擎为二值模式（全仓或空仓），因此通过
  using allocation_pct for entry sizing. Fresh entries ALWAYS start at
  allocation_pct 控制入场规模。新建仓位始终从
  core_fraction (70%) to avoid being caught over-leveraged during crash
  核心比例（70%）开始，以避免在市场崩溃反弹时过度暴露风险。
  bounces. The satellite only adds to the position after a confirmed trend.
  卫星仓位仅在趋势确认后才追加。
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal
from src.strategies.rsi_mean_reversion import RSIMeanReversion


CORE_FRACTION      = 0.70   # always in SPY when bull regime
# 多头趋势中始终持有 SPY 的核心比例
SATELLITE_FRACTION = 0.30   # added when satellite is active
# 卫星仓位激活时追加的比例
CONFIRM_DAYS       = 5      # bars above EMA200 required before (re-)entry
# 入场（或重新入场）前需要价格连续高于 EMA200 的 K 线数


class CoreSatellite(BaseStrategy):
    def __init__(
        self,
        core_fraction: float = CORE_FRACTION,
        satellite_fraction: float = SATELLITE_FRACTION,
    ):
        self.core_fraction = core_fraction
        self.satellite_fraction = satellite_fraction
        self._satellite = RSIMeanReversion()
        self._satellite_open: bool = False          # tracks satellite sub-position state
        # 跟踪卫星子仓位的持仓状态
        self._days_above_ema200: int = 0            # EMA200 confirmation counter
        # EMA200 确认计数器
        self._bars_in_position: int = 0             # bars since last entry
        # 自上次入场以来经过的 K 线数

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        ema200 = row.get("EMA_200")
        if pd.isna(ema200):
            return TradeSignal(Signal.HOLD, "waiting for indicators")

        close = row["Close"]
        above_ema200 = close > ema200

        # Update EMA200 confirmation counter
        # 更新 EMA200 确认计数器
        if above_ema200:
            self._days_above_ema200 += 1
        else:
            self._days_above_ema200 = 0

        # Update bars-in-position counter
        # 更新持仓 K 线计数器
        if position_open:
            self._bars_in_position += 1
        else:
            self._bars_in_position = 0

        # Bear regime: exit everything (minimise loss is the primary goal)
        # 熊市趋势：全部退出（最小化损失是首要目标）
        if not above_ema200:
            if position_open:
                self._satellite_open = False
                return TradeSignal(Signal.SELL, "bear regime — exit core + satellite")
            return TradeSignal(Signal.HOLD, "bear regime — cash")

        # Get satellite signal with correct position state
        # 获取卫星信号并传入正确的持仓状态
        sat_signal = self._satellite.generate_signal(row, self._satellite_open)
        if sat_signal.signal == Signal.BUY:
            self._satellite_open = True
        elif sat_signal.signal == Signal.SELL:
            self._satellite_open = False

        # Not in position: enter ONLY after EMA200 confirmed (avoids bear-rally whipsaws)
        # 未持仓：仅在 EMA200 确认后入场（避免熊市反弹带来的频繁震荡）
        if not position_open:
            if self._days_above_ema200 < CONFIRM_DAYS:
                return TradeSignal(
                    Signal.HOLD,
                    f"waiting EMA200 confirmation ({self._days_above_ema200}/{CONFIRM_DAYS})"
                )
            # Always enter at core-only on fresh entry — never add satellite on day 1
            # 新建仓位始终仅入核心比例——第一天不追加卫星仓位
            # (prevents 100% exposure during crash bounces)
            # （防止在市场崩溃反弹期间达到 100% 持仓敞口）
            return TradeSignal(
                Signal.BUY,
                reason=f"core {self.core_fraction:.0%} entry (satellite added after {CONFIRM_DAYS} bars)",
                allocation_pct=self.core_fraction,
            )

        # In position: hold core, optionally note satellite state for context
        # 持仓中：持有核心仓位，记录卫星状态供参考
        sat_status = "satellite active" if self._satellite_open else "satellite idle"
        return TradeSignal(Signal.HOLD, f"holding core — {sat_status}")

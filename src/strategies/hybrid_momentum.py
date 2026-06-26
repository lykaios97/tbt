"""
Hybrid Momentum Strategy.

Combines two complementary strategies using market regime as the routing signal:

  BULL regime     → MarketCapRotation
    Hold 100% in the world's #1 company by market cap.
    In a confirmed bull market the largest company (AAPL, MSFT, NVDA…)
    compounds faster than the broad index.  Concentration is acceptable
    because the regime detector confirms conditions are safe.

  Any other regime → DualMomentum (SIDEWAYS / BEAR / HIGH_VOL)
    Monthly rotation: hold SPY, EFA, or AGG based on relative + absolute
    momentum.  In crashes, DualMomentum's absolute momentum signal exits
    equities and moves to AGG bonds — which historically rally when stocks
    fall (flight to safety + central bank rate cuts).

Why this combination?
  MarketCapRotation alone is too dangerous in crashes (−64% dot-com,
  −56% GFC).  DualMomentum alone leaves upside on the table in bull markets
  (+83% vs B&H +152% in the 2013-2019 bull run).
  The regime detector acts as the macro filter:
    - When conditions are confirmed safe (BULL): concentrate aggressively.
    - When conditions are uncertain/dangerous: diversify defensively.

Regime is evaluated MONTHLY, sampled from a pre-computed daily series
(built by running RegimeDetector over SPY indicators).  Monthly evaluation
matches the cadence of both sub-strategies and avoids overreacting to
brief intra-month regime fluctuations.

Known weaknesses:
  1. 2022 Bear: DualMomentum routes to AGG bonds, but AGG also fell −13%
     as the Fed raised rates aggressively.  When both equities AND bonds
     fall simultaneously, the strategy has no truly safe asset.
  2. COVID 2020: Spent 98% in DualMomentum (no BULL regime due to high vol
     and below-EMA200 periods).  Missed MarketCapRotation's +58% as AAPL
     soared in the tech-driven recovery.
  3. Regime transition cost: switching between MCR (e.g. AAPL) and
     DualMomentum (e.g. SPY) incurs a one-bar settlement delay.

See docs/10_market_cap_rotation.md for the full strategy comparison table.

混合动量策略。

以市场状态作为路由信号，结合两种互补策略：

  BULL（牛市）状态 → MarketCapRotation
    持有全球市值第一公司 100% 仓位。
    在经确认的牛市中，最大的公司（AAPL、MSFT、NVDA……）复利增长
    快于宽基指数。由于状态检测器确认条件安全，集中持仓是可接受的。

  其他任何状态 → DualMomentum（SIDEWAYS / BEAR / HIGH_VOL）
    月度轮动：根据相对动量 + 绝对动量持有 SPY、EFA 或 AGG。
    在崩盘中，DualMomentum 的绝对动量信号退出股票并转入 AGG 债券——
    历史上股票下跌时债券往往上涨（资金避险 + 央行降息）。

为何选择这种组合？
  单独使用 MarketCapRotation 在崩盘中风险太大（互联网泡沫 -64%，GFC -56%）。
  单独使用 DualMomentum 在牛市中错失上涨机会
  （2013-2019 牛市 +83% vs 买入持有 +152%）。
  状态检测器充当宏观过滤器：
    - 条件确认安全（BULL）时：激进集中持仓。
    - 条件不确定/危险时：防御性分散配置。

状态按月评估，从预先计算的日度序列中采样
（通过对 SPY 指标运行 RegimeDetector 构建）。月度评估
与两个子策略的节奏匹配，避免对月内短暂的状态波动过度反应。

已知弱点：
  1. 2022 年熊市：DualMomentum 路由至 AGG 债券，但随着美联储激进加息
     AGG 也下跌了 -13%。当股票和债券同时下跌时，该策略没有真正安全的资产。
  2. COVID 2020：98% 的时间处于 DualMomentum（由于高波动和价格低于
     EMA200，无 BULL 状态）。错过了 MarketCapRotation +58% 的涨幅，
     因为 AAPL 在科技驱动的复苏中飙升。
  3. 状态切换成本：在 MCR（如 AAPL）和 DualMomentum（如 SPY）之间切换
     需要一根 K 线的结算延迟。

完整的策略对比表请参阅 docs/10_market_cap_rotation.md。
"""

import pandas as pd

from src.backtest.multi_asset_engine import MultiAssetStrategy
from src.indicators.regime import Regime
from src.strategies.dual_momentum import DualMomentum
from src.strategies.market_cap_rotation import MarketCapRotation


class HybridMomentum(MultiAssetStrategy):
    """
    Regime-routed meta-strategy: MCR in BULL, DualMomentum in all other regimes.

    Args:
        shares:        {symbol: shares_outstanding} for MarketCapRotation.
        regime_series: pd.Series with DatetimeIndex → Regime enum values.
                       Built by compute_regime_series() from src.indicators.regime.

    基于状态路由的元策略：BULL 状态使用 MCR，其他所有状态使用 DualMomentum。

    参数：
        shares:        {symbol: 流通股数} 用于 MarketCapRotation。
        regime_series: DatetimeIndex → Regime 枚举值的 pd.Series。
                       由 src.indicators.regime 中的 compute_regime_series() 构建。
    """

    def __init__(self, shares: dict[str, float], regime_series: pd.Series):
        self._mcr     = MarketCapRotation(shares)
        self._dm      = DualMomentum()
        self._regimes = regime_series

    def _regime_at(self, date: pd.Timestamp) -> Regime:
        """Return the regime for the given date, falling back to SIDEWAYS.
        返回给定日期的市场状态，若无数据则回退为 SIDEWAYS。"""
        if date in self._regimes.index:
            return self._regimes[date]
        # Forward-fill: use the most recent prior regime
        # 前向填充：使用最近的历史状态
        prior = self._regimes[self._regimes.index <= date]
        if len(prior):
            return prior.iloc[-1]
        return Regime.SIDEWAYS

    def select_holding(
        self,
        date: pd.Timestamp,
        closes: dict[str, float],
        close_252d: dict[str, float | None],
    ) -> str | None:
        regime = self._regime_at(date)

        if regime == Regime.BULL:
            # Aggressive: concentrate in #1 market-cap company
            # 激进策略：集中持有市值第一的公司
            return self._mcr.select_holding(date, closes, close_252d)
        else:
            # Defensive: rotate between SPY / EFA / AGG via momentum
            # 防御策略：通过动量在 SPY / EFA / AGG 之间轮动
            return self._dm.select_holding(date, closes, close_252d)

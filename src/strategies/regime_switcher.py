"""
Regime-Switching Strategy.

Meta-strategy that detects the current market regime on every bar and routes
signals to whichever sub-strategy historically performs best in that regime:

  BULL     → VolatilityScaled   (EMA50 > EMA200: scale position with vol control)
  SIDEWAYS → RSIMeanReversion   (no golden cross: buy oversold dips in range-bound market)
  BEAR     → AbsoluteMomentum   (monthly momentum check; exits to cash quickly)
  HIGH_VOL → CoreSatellite      (70% defensive core + satellite layer in crisis)

The regime detector now uses EMA50 > EMA200 (golden cross) as the BULL signal.
This fires correctly for sustained bull markets like 2013-2019 where ADX was
chronically low (slow grinding trend) but EMA50 stayed above EMA200 the whole time.
RSIMeanReversion handles SIDEWAYS (no golden cross) — it earns modest positive
returns in range-bound markets by buying dips and selling recoveries.

When the regime changes the strategy closes the current position (returns SELL)
so the new sub-strategy starts with a clean slate, then waits one bar to settle.
Exception: if the new and old regimes share the same strategy class, no restart
or settlement is needed (avoids churn when the regime flips but the logic is the
same, e.g. if future regimes are added that share a class).

See docs/07_regime_detection.md for the full explanation.

状态切换策略。

元策略：每根 K 线检测当前市场状态，并将信号路由至历史上在该状态下表现最佳的子策略：

  BULL（牛市）     → VolatilityScaled（EMA50 > EMA200：以波动率控制缩放仓位）
  SIDEWAYS（横盘） → RSIMeanReversion（无黄金交叉：在区间震荡市场逢低买入超卖回调）
  BEAR（熊市）     → AbsoluteMomentum（月度动量检查；快速退出至现金）
  HIGH_VOL（高波动）→ CoreSatellite（70% 防御性核心仓位 + 危机时的卫星层）

状态检测器现在使用 EMA50 > EMA200（黄金交叉）作为 BULL 信号。
这对于 2013-2019 年那样的持续牛市能正确触发——彼时 ADX 长期偏低
（缓慢磨底趋势），但 EMA50 始终高于 EMA200。
RSIMeanReversion 处理 SIDEWAYS（无黄金交叉）——在区间震荡市场中
通过逢低买入、逢高卖出获取适度正收益。

当状态发生变化时，策略平掉当前仓位（返回 SELL），以便新子策略从零开始，
然后等待一根 K 线完成结算。
例外情况：若新旧状态共用同一策略类，则无需重启或结算
（避免在状态翻转但逻辑相同时产生不必要的换手，例如未来添加的共享同一类的状态）。

完整说明请参阅 docs/07_regime_detection.md。
"""

import pandas as pd

from src.indicators.regime import Regime, RegimeDetector
from src.strategies.absolute_momentum import AbsoluteMomentum, add_momentum_col
from src.strategies.base import BaseStrategy, Signal, TradeSignal
from src.strategies.core_satellite import CoreSatellite
from src.strategies.rsi_mean_reversion import RSIMeanReversion
from src.strategies.volatility_scaled import VolatilityScaled


# Which sub-strategy class handles each regime.
# 各状态对应的子策略类。
REGIME_STRATEGY_MAP: dict[Regime, type[BaseStrategy]] = {
    Regime.BULL:     VolatilityScaled,
    Regime.SIDEWAYS: RSIMeanReversion,
    Regime.BEAR:     AbsoluteMomentum,
    Regime.HIGH_VOL: CoreSatellite,
}


class RegimeSwitcher(BaseStrategy):
    """
    Adaptive meta-strategy that routes to the best sub-strategy per regime.

    Usage:
        Make sure add_momentum_col() has been applied to the dataframe before
        running this strategy, since AbsoluteMomentum needs _close_252d.

    自适应元策略：将信号路由至每种状态下最优的子策略。

    用法：
        在运行此策略之前，确保已对 DataFrame 调用 add_momentum_col()，
        因为 AbsoluteMomentum 需要 _close_252d 列。
    """

    def __init__(self):
        self._detector        = RegimeDetector()
        self._current_regime: Regime | None = None
        self._active:         BaseStrategy | None = None
        self._switching       = False   # True for one bar after a strategy swap
                                        # 策略切换后的一根 K 线内为 True

    # ── Public API ────────────────────────────────────────────────────────────

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        regime = self._detector.detect(row)

        # ── Regime change handling ────────────────────────────────────────────
        # 状态变化处理
        if regime != self._current_regime:
            old_cls = REGIME_STRATEGY_MAP.get(self._current_regime)
            new_cls = REGIME_STRATEGY_MAP[regime]
            old     = self._current_regime.value if self._current_regime else "none"
            self._current_regime = regime

            if new_cls is not old_cls or self._active is None:
                # Different strategy class — swap it out with a fresh instance
                # 不同的策略类——替换为新实例
                self._active    = new_cls()
                self._switching = True

                if position_open:
                    return TradeSignal(
                        Signal.SELL,
                        reason=f"regime change {old} → {regime.value}: closing position",
                    )
            # else: BULL↔SIDEWAYS — same VolatilityScaled instance continues,
            # no position close, no settlement bar needed
            # 否则（BULL↔SIDEWAYS）：同一 VolatilityScaled 实例继续运行，
            # 无需平仓，也无需结算 K 线

        # ── One-bar settlement after a strategy swap ───────────────────────────
        # 策略切换后的单根 K 线结算期
        if self._switching:
            self._switching = False
            return TradeSignal(Signal.HOLD, f"settling into {regime.value} regime")

        # ── Delegate to active sub-strategy ──────────────────────────────────
        # 委托给当前激活的子策略
        signal = self._active.generate_signal(row, position_open)
        signal.reason = f"[{regime.value}] {signal.reason}"
        return signal

    @property
    def current_regime(self) -> Regime | None:
        return self._current_regime

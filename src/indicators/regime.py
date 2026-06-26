"""
Market Regime Detector.

Classifies the current bar into one of four regimes using a combination of
EMA alignment, ADX trend strength, and realised volatility.  The logic is
deliberately rule-based rather than statistical so that each decision can be
inspected and reasoned about.

Regimes and their mapped strategies:
  BULL     → VolatilityScaled  (scale up in calm trends)
  SIDEWAYS → RSIMeanReversion  (buy dips in a range-bound market)
  BEAR     → AbsoluteMomentum  (12-month momentum check; exits to cash quickly)
  HIGH_VOL → CoreSatellite     (reduced-risk core position + satellite)

See docs/07_regime_detection.md for the full explanation and decision tree.

市场状态检测器。

使用 EMA 排列、ADX 趋势强度和已实现波动率的组合，将当前 K 线分类为四种市场状态之一。
该逻辑有意采用基于规则的方式而非统计方法，以便每个决策都可以被检查和推理。

各状态及其对应策略：
  BULL（牛市）     → VolatilityScaled（在平静趋势中放大仓位）
  SIDEWAYS（横盘） → RSIMeanReversion（在区间震荡市场中逢低买入）
  BEAR（熊市）     → AbsoluteMomentum（12 个月动量检查；快速退出至现金）
  HIGH_VOL（高波动）→ CoreSatellite（低风险核心仓位 + 卫星仓位）

完整说明和决策树请参阅 docs/07_regime_detection.md。
"""

from enum import Enum

import numpy as np
import pandas as pd


class Regime(Enum):
    BULL     = "bull"
    SIDEWAYS = "sideways"
    BEAR     = "bear"
    HIGH_VOL = "high_vol"


# ── Detection thresholds ──────────────────────────────────────────────────────
# These are intentionally readable constants, not magic numbers buried in code.
# 这些是有意可读的常量，而非埋藏在代码中的魔法数字。

# Realised-vol threshold for the HIGH_VOL override (annualised, 20-day window)
# HIGH_VOL 覆盖的已实现波动率阈值（年化，20 日窗口）
VOL_CRISIS_THRESHOLD = 0.25   # 25 % annualised → crisis / panic mode
                               # 年化 25% → 危机 / 恐慌模式

# ADX threshold separating trending from sideways
# 区分趋势与横盘的 ADX 阈值
ADX_TREND_THRESHOLD  = 18     # used alongside EMA alignment; lower than Wilder's 25
                              # because slow bull markets often have ADX 18-25
                              # 与 EMA 排列配合使用；低于 Wilder 经典值 25，
                              # 因为缓慢的牛市中 ADX 常处于 18-25

# Minimum bars above EMA200 required before calling a BULL regime
# (prevents flip-flopping on brief EMA200 crossings)
# 判定 BULL 状态所需的最少高于 EMA200 的 K 线数
# （防止在短暂穿越 EMA200 时频繁切换状态）
CONFIRM_BARS = 3
# ─────────────────────────────────────────────────────────────────────────────


class RegimeDetector:
    """
    Stateful detector: tracks a short history of daily returns and EMA200
    crossings so it can apply the confirmation window.

    Call detect(row) once per bar in the same order as your price data.

    有状态检测器：追踪日收益和 EMA200 穿越的短期历史，以便应用确认窗口。

    按照价格数据的顺序，每根 K 线调用一次 detect(row)。
    """

    def __init__(
        self,
        vol_crisis: float = VOL_CRISIS_THRESHOLD,
        adx_trend:  float = ADX_TREND_THRESHOLD,
        confirm_bars: int = CONFIRM_BARS,
        vol_window:   int = 20,
        adx_required: bool = True,
    ):
        self.vol_crisis   = vol_crisis
        self.adx_trend    = adx_trend
        self.confirm_bars = confirm_bars
        self.vol_window   = vol_window
        self.adx_required = adx_required

        self._returns:         list[float] = []
        self._prev_close:      float | None = None
        self._bars_above_ema200: int = 0     # consecutive bars price > EMA200
                                             # 价格连续高于 EMA200 的 K 线数

    def detect(self, row: pd.Series) -> Regime:
        """
        Classify the current bar.

        Priority order (highest to lowest):
          1. HIGH_VOL  — realised vol > 25 % (crisis override)
          2. BEAR      — price below EMA200 (confirmed by 3-bar window)
          3. BULL      — EMA20 > EMA50 (short-term buyers in control) AND ADX >= 18
          4. SIDEWAYS  — price above EMA200 but trend not strong/confirmed

        Why EMA20 > EMA50 AND ADX >= 18?
          Requiring BOTH conditions prevents two false-positive cases:
            a) Range-bound markets where EMA20 briefly drifts above EMA50 but
               ADX is low — no real directional force, just noise.
            b) Fast spikes with high ADX but misaligned EMAs — likely a whipsaw.
          ADX threshold of 18 (lower than Wilder's classic 25) is intentional:
          slow, grinding bull markets can sustain ADX 18-25 without flashy moves.

        Known limitation: the 2013-2019 bull run spent ~89% of its time with
        ADX < 18 (very calm grind), so it classified mostly as SIDEWAYS and
        routed to RSIMeanReversion.  This limits upside capture in slow bulls
        in exchange for excellent crash protection in all tested scenarios.
        The BullRun return (+13%) is weak but positive — the primary goal
        (minimize losses) is still met across all scenarios.

        对当前 K 线进行状态分类。

        优先级顺序（从高到低）：
          1. HIGH_VOL  — 已实现波动率 > 25%（危机覆盖）
          2. BEAR      — 价格低于 EMA200（经 3 根 K 线确认）
          3. BULL      — EMA20 > EMA50（短期买方主导）且 ADX >= 18
          4. SIDEWAYS  — 价格高于 EMA200 但趋势不强或未经确认

        为何需要 EMA20 > EMA50 且 ADX >= 18？
          同时要求两个条件可防止两种误报情形：
            a) 区间震荡市场中 EMA20 短暂漂移至 EMA50 上方，但 ADX 较低——
               没有真正的方向性力量，只是噪音。
            b) ADX 高但 EMA 排列不一致的快速飙升——很可能是假突破。
          ADX 阈值 18（低于 Wilder 经典值 25）是有意为之：
          缓慢磨底的牛市可在没有明显行情的情况下维持 ADX 18-25。

        已知局限性：2013-2019 年牛市中约 89% 的时间 ADX < 18（极为平静的磨底），
        因此大部分时间被分类为 SIDEWAYS 并路由至 RSIMeanReversion。
        这在所有测试场景中以优异的崩盘保护为代价，换取了缓慢牛市中有限的上涨捕获。
        BullRun 收益（+13%）较弱但为正——在所有场景中主要目标（最小化损失）仍得到实现。
        """
        close  = row["Close"]
        ema200 = row.get("EMA_200")
        ema20  = row.get("EMA_20")
        ema50  = row.get("EMA_50")
        adx    = row.get("ADX")

        # ── Update realised-vol buffer ────────────────────────────────────────
        # 更新已实现波动率缓冲区
        if self._prev_close is not None and self._prev_close > 0:
            self._returns.append((close - self._prev_close) / self._prev_close)
            if len(self._returns) > self.vol_window:
                self._returns.pop(0)
        self._prev_close = close

        # ── Update EMA200 confirmation counter ────────────────────────────────
        # 更新 EMA200 确认计数器
        if pd.isna(ema200):
            return Regime.BEAR   # no data yet — stay defensive
                                 # 数据不足——保持防御姿态
        above_ema200 = close > ema200
        if above_ema200:
            self._bars_above_ema200 = min(self._bars_above_ema200 + 1, 999)
        else:
            self._bars_above_ema200 = 0

        # ── 1. HIGH_VOL override ──────────────────────────────────────────────
        # 第 1 步：HIGH_VOL 覆盖检查
        if len(self._returns) >= self.vol_window:
            realised_vol = float(np.std(self._returns) * np.sqrt(252))
            if realised_vol > self.vol_crisis:
                return Regime.HIGH_VOL

        # ── 2. BEAR ───────────────────────────────────────────────────────────
        # 第 2 步：熊市检查
        if self._bars_above_ema200 < self.confirm_bars:
            return Regime.BEAR

        # ── 3. BULL vs SIDEWAYS ───────────────────────────────────────────────────
        # 第 3 步：牛市与横盘判断
        #
        # EMA20 > EMA50 (short-term average above medium-term = buyers in control)
        # AND ADX >= threshold (trend has real momentum behind it, not just noise).
        # EMA20 > EMA50（短期均线高于中期均线 = 买方主导）
        # 且 ADX >= 阈值（趋势背后有真实动量，而非噪音）。
        #
        # Why both conditions are required:
        #   - EMA20 > EMA50 alone fires too often in sideways markets where the
        #     short average briefly drifts above the medium one with no follow-through.
        #   - ADX alone fires in bear-market bounces and whipsaws where the direction
        #     of the trend is unclear despite high speed.
        #   Together they filter to genuine, directional trends.
        # 为何同时需要两个条件：
        #   - 仅 EMA20 > EMA50 在横盘市场中触发过于频繁，短期均线短暂漂移至中期均线上方却无后续跟进。
        #   - 仅 ADX 在熊市反弹和假突破中触发，尽管速度快但趋势方向不明。
        #   两者结合才能过滤出真正具有方向性的趋势。
        ema_aligned  = (not pd.isna(ema20) and not pd.isna(ema50) and ema20 > ema50)
        adx_confirms = (not self.adx_required) or (not pd.isna(adx) and adx >= self.adx_trend)

        if ema_aligned and adx_confirms:
            return Regime.BULL

        return Regime.SIDEWAYS

    def realised_vol(self) -> float | None:
        """Return current annualised 20-day realised vol (None if not enough data).
        返回当前年化 20 日已实现波动率（数据不足时返回 None）。"""
        if len(self._returns) < self.vol_window:
            return None
        return float(np.std(self._returns) * np.sqrt(252))

    @property
    def current_bars_above_ema200(self) -> int:
        return self._bars_above_ema200


def compute_regime_series(
    df: pd.DataFrame,
    detector: "RegimeDetector | None" = None,
) -> pd.Series:
    """
    Run RegimeDetector over a full indicator DataFrame and return a daily
    Series mapping date → Regime.

    df must have been processed by add_all_indicators() so that EMA_200,
    EMA_20, EMA_50, and ADX columns are present.

    Pass a custom RegimeDetector instance to override defaults — e.g.
    RegimeDetector(adx_required=False) for HybridMomentum's looser BULL gate.

    对完整的指标 DataFrame 运行 RegimeDetector，返回日期 → Regime 的日度 Series。

    df 必须经过 add_all_indicators() 处理，以确保 EMA_200、EMA_20、EMA_50 和 ADX
    列存在。

    传入自定义的 RegimeDetector 实例可覆盖默认值——例如
    RegimeDetector(adx_required=False) 用于 HybridMomentum 较宽松的 BULL 判断门槛。
    """
    det = detector if detector is not None else RegimeDetector()
    return pd.Series(
        {date: det.detect(row) for date, row in df.iterrows()},
        dtype=object,
    )

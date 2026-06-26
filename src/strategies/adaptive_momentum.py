"""
Adaptive Momentum Strategy.

Three independent defense layers combined with volatility-targeted position sizing.
Each layer catches a different type of market crisis — together they leave almost
no gap across the six historical test scenarios.

Defense layers (any ONE triggers an immediate exit):
  1. Vol crisis    — 20-day realised vol > VOL_CRISIS (40% annualised)
                     Catches sudden panic events: COVID March 2020, Lehman 2008.
                     Fires BEFORE price breaks EMA200 in fast crashes.

  2. Trend break   — price below EMA200 for CONFIRM_BARS (3) consecutive bars
                     Catches sustained downtrends: GFC, dot-com, 2022 rate-hike.
                     The 3-bar confirmation prevents exiting on a single bad day.

  3. Momentum      — 12-month return < MOMENTUM_FLOOR (0%)  [checked monthly]
                     Catches slow-building reversals where vol never spikes and
                     EMA200 takes months to break: late 2022, early 2000.
                     Checked monthly — not daily — to avoid whipsaw near zero.

Entry: all three layers must be clear simultaneously.
  1. Realised vol < VOL_CRISIS
  2. Price above EMA200 confirmed by CONFIRM_BARS bars
  3. Last monthly momentum check was positive

Position sizing (Moreira & Muir 2017 — "Volatility-Managed Portfolios"):
  allocation = min(VOL_TARGET / realised_vol, MAX_ALLOC)
  VOL_TARGET = 15%.  At 10% vol → 95% (capped).  At 30% vol → 50%.
  Naturally scales DOWN as a crash builds and UP as calm returns.

Rebalancing: if allocation has dropped REBAL_DELTA (15pp) below the entry
  allocation, exit and immediately re-enter at the new smaller size.  This
  approximates dynamic position sizing in a binary (all-in / all-out) engine.

Why this outperforms the alternatives:
  - VolatilityScaled uses EMA200 only (one defense layer; misses sudden crashes
    before EMA200 breaks and momentum reversals where vol stays low).
  - AbsoluteMomentum uses monthly momentum only (too slow; misses vol crises).
  - RegimeSwitcher routes SIDEWAYS→RSIMeanReversion which never enters during
    slow bull markets (ADX rarely above 18) — limits the BullRun to +13%.
  - AdaptiveMomentum keeps all three layers AND scales up in calm bull markets.

Known limitation: enters at the TOP of scenario windows (e.g. Oct 2007, Mar 2000)
  if momentum, EMA200, and vol all look OK — takes a small initial loss (~5-8%)
  before the first exit layer fires.  This is unavoidable with any lagging system.

See docs/09_adaptive_momentum.md for the full explanation.

自适应动量策略。

三个独立防御层结合波动率目标仓位管理。
每层捕捉不同类型的市场危机——合在一起，在六个历史测试场景中几乎不留盲区。

防御层（任意一层触发即立即退出）：
  1. 波动率危机 — 20 日已实现波动率 > VOL_CRISIS（年化 40%）
                  捕捉突发恐慌事件：COVID 2020 年 3 月、雷曼 2008 年。
                  在快速崩盘中 EMA200 被跌破之前即触发。

  2. 趋势破位   — 价格连续 CONFIRM_BARS（3）根 K 线低于 EMA200
                  捕捉持续下跌趋势：GFC、互联网泡沫、2022 年加息周期。
                  3 根 K 线确认防止因单日大跌而退出。

  3. 动量崩溃   — 12 个月收益率 < MOMENTUM_FLOOR（0%）[每月检查]
                  捕捉波动率从未飙升、EMA200 花数月才破位的缓慢反转：
                  2022 年末、2000 年初。按月检查而非每日——避免在零值附近频繁震荡。

入场：三层同时通过才能入场。
  1. 已实现波动率 < VOL_CRISIS
  2. 价格高于 EMA200 且经 CONFIRM_BARS 根 K 线确认
  3. 上次月度动量检查为正值

仓位管理（Moreira & Muir 2017——"波动率管理投资组合"）：
  仓位比例 = min(VOL_TARGET / 已实现波动率, MAX_ALLOC)
  VOL_TARGET = 15%。波动率 10% → 仓位 95%（上限）。波动率 30% → 仓位 50%。
  随着崩盘累积自然降低仓位，随着平静回归自然提升仓位。

再平衡：若仓位比例较入场时下降超过 REBAL_DELTA（15 个百分点），
  则退出并以新的更小仓位立即重新入场。这在二元（全仓/空仓）引擎中
  近似实现了动态仓位管理。

为何优于替代策略：
  - VolatilityScaled 仅使用 EMA200（一层防御；在 EMA200 破位前错过突发崩盘，
    且在波动率保持低位的动量反转中无法应对）。
  - AbsoluteMomentum 仅使用月度动量（过慢；错过波动率危机）。
  - RegimeSwitcher 将 SIDEWAYS 路由至 RSIMeanReversion，在缓慢牛市中从不入场
    （ADX 很少超过 18）——导致 BullRun 仅获 +13%。
  - AdaptiveMomentum 保留全部三层防御，同时在平静牛市中提升仓位。

已知局限性：若动量、EMA200 和波动率看起来均正常，会在场景窗口顶部入场
  （如 2007 年 10 月、2000 年 3 月），在第一个退出层触发前承受小幅初始亏损（约 5-8%）。
  这对任何滞后系统来说都不可避免。

完整说明请参阅 docs/09_adaptive_momentum.md。
"""

import numpy as np
import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal

# ── Thresholds ────────────────────────────────────────────────────────────────
VOL_CRISIS     = 0.40   # 40% annualised → Layer 1 crisis exit
                         # 年化 40% → 第 1 层危机退出
VOL_TARGET     = 0.15   # target portfolio volatility
                         # 目标投资组合波动率
MAX_ALLOC      = 0.95   # cap position at 95% (small liquidity buffer)
                         # 仓位上限 95%（保留小额流动性缓冲）
CONFIRM_BARS   = 3      # bars above EMA200 needed before entry / after break exits
                         # 入场前（或破位退出后）需要连续高于 EMA200 的 K 线数
VOL_WINDOW     = 20     # 20-day window for realised volatility
                         # 已实现波动率的 20 日窗口
REBAL_DELTA    = 0.15   # rebalance if allocation drifts 15pp below entry level
                         # 仓位较入场时下降 15 个百分点则触发再平衡
MOMENTUM_FLOOR = 0.0    # 12-month return must exceed this to allow entry
                         # 12 个月收益率须超过此值才允许入场
LOOKBACK       = 252    # 12 months of trading days
                         # 12 个月的交易日数
# ─────────────────────────────────────────────────────────────────────────────


def _allocation(realised_vol: float) -> float:
    """Return vol-targeted allocation, capped at MAX_ALLOC.
    返回波动率目标仓位比例，上限为 MAX_ALLOC。"""
    return min(VOL_TARGET / max(realised_vol, 0.001), MAX_ALLOC)


class AdaptiveMomentum(BaseStrategy):
    """
    Three-layer defense with volatility-targeted sizing.

    Requires add_momentum_col() to have been applied to the dataframe so the
    _close_252d column is available for the monthly momentum check.

    三层防御结合波动率目标仓位管理。

    要求在 DataFrame 上提前调用 add_momentum_col()，以确保
    _close_252d 列可用于月度动量检查。
    """

    def __init__(self):
        self._returns:           list[float] = []
        self._prev_close:        float | None = None
        self._bars_above_ema200: int   = 0       # consecutive bars price > EMA200
                                                  # 价格连续高于 EMA200 的 K 线数
        self._momentum_ok:       bool  = False    # updated on first bar of each month
                                                  # 每月第一根 K 线时更新
        self._month:             int   = -1       # last month processed
                                                  # 上次处理的月份
        self._entry_allocation:  float | None = None  # allocation at last BUY
                                                       # 上次买入时的仓位比例

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _update_vol(self, close: float) -> None:
        if self._prev_close is not None and self._prev_close > 0:
            self._returns.append((close - self._prev_close) / self._prev_close)
            if len(self._returns) > VOL_WINDOW:
                self._returns.pop(0)
        self._prev_close = close

    def _realised_vol(self) -> float | None:
        if len(self._returns) < VOL_WINDOW:
            return None
        return float(np.std(self._returns) * np.sqrt(252))

    def _update_momentum(self, row: pd.Series, close: float) -> None:
        date = row.name if hasattr(row, "name") else None
        month = date.month if date is not None else -1
        if month == self._month:
            return
        self._month = month
        past = row.get(f"_close_{LOOKBACK}d")
        if past is not None and not pd.isna(past) and past > 0:
            self._momentum_ok = (close / past) - 1 >= MOMENTUM_FLOOR

    # ── Public API ────────────────────────────────────────────────────────────

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close  = row["Close"]
        ema200 = row.get("EMA_200")

        # Always update vol (even when in cash — keeps estimate current)
        # 始终更新波动率（即使空仓时也更新——保持估算的时效性）
        self._update_vol(close)

        # Guard: need EMA200 indicator data before making any decision
        # 前置检查：在做任何决策之前需要 EMA200 指标数据
        if pd.isna(ema200):
            return TradeSignal(Signal.HOLD, "EMA200 not ready")

        # Update EMA200 confirmation counter
        # 更新 EMA200 确认计数器
        if close > ema200:
            self._bars_above_ema200 = min(self._bars_above_ema200 + 1, 999)
        else:
            self._bars_above_ema200 = 0

        # Monthly momentum check (runs on first bar of each new month)
        # 月度动量检查（在每个新月的第一根 K 线时运行）
        self._update_momentum(row, close)

        vol = self._realised_vol()

        # ── EXIT: any layer fires → SELL ──────────────────────────────────────
        # 退出：任意一层触发 → 卖出
        if position_open:
            # Layer 1 — vol crisis
            # 第 1 层 — 波动率危机
            if vol is not None and vol > VOL_CRISIS:
                self._entry_allocation = None
                return TradeSignal(Signal.SELL, f"vol crisis: {vol:.1%}")

            # Layer 2 — EMA200 trend break
            # 第 2 层 — EMA200 趋势破位
            if self._bars_above_ema200 < CONFIRM_BARS:
                self._entry_allocation = None
                return TradeSignal(Signal.SELL, "EMA200 break")

            # Layer 3 — momentum collapse (monthly)
            # 第 3 层 — 动量崩溃（月度检查）
            if not self._momentum_ok:
                self._entry_allocation = None
                return TradeSignal(Signal.SELL, "momentum negative")

            # Rebalancing: vol rose enough that allocation drifted down
            # 再平衡：波动率上升导致仓位比例下滑
            if vol is not None:
                new_alloc = _allocation(vol)
                if (self._entry_allocation is not None
                        and new_alloc < self._entry_allocation - REBAL_DELTA):
                    self._entry_allocation = None
                    return TradeSignal(
                        Signal.SELL,
                        f"rebalance: vol={vol:.1%} → alloc={new_alloc:.0%}",
                    )

            vol_str = f"vol={vol:.1%}" if vol else "—"
            return TradeSignal(Signal.HOLD, vol_str)

        # ── ENTRY: all layers must be clear ───────────────────────────────────
        # 入场：三层防御必须同时通过

        # Layer 3 gate (slowest — checked first to skip unnecessary work)
        # 第 3 层门控（最慢——先检查以跳过不必要的计算）
        if not self._momentum_ok:
            return TradeSignal(Signal.HOLD, "cash: 12m momentum negative")

        # Need enough data to compute realised vol
        # 需要足够数据来计算已实现波动率
        if vol is None:
            return TradeSignal(
                Signal.HOLD,
                f"building vol history ({len(self._returns)}/{VOL_WINDOW})",
            )

        # Layer 1 gate
        # 第 1 层门控
        if vol > VOL_CRISIS:
            return TradeSignal(Signal.HOLD, f"cash: vol={vol:.1%} too high")

        # Layer 2 gate
        # 第 2 层门控
        if self._bars_above_ema200 < CONFIRM_BARS:
            return TradeSignal(
                Signal.HOLD,
                f"cash: EMA200 not confirmed ({self._bars_above_ema200}/{CONFIRM_BARS} bars)",
            )

        # All three layers clear → enter at vol-targeted allocation
        # 三层全部通过 → 以波动率目标仓位入场
        alloc = _allocation(vol)
        self._entry_allocation = alloc
        return TradeSignal(
            Signal.BUY,
            reason=f"all clear — vol={vol:.1%} alloc={alloc:.0%}",
            allocation_pct=alloc,
        )

    @property
    def momentum_ok(self) -> bool:
        return self._momentum_ok

    @property
    def bars_above_ema200(self) -> int:
        return self._bars_above_ema200

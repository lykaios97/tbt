"""
Dual Momentum Strategy (Antonacci, 2012).

Monthly rotation between three assets using two momentum signals:

  Relative momentum  — compare SPY vs EFA: buy whichever has the higher
                       12-month return (the stronger risky asset).

  Absolute momentum  — if the relative winner's 12-month return is below
                       the T-bill rate (approximated as 0%), switch to the
                       safe haven (AGG — aggregate bonds) instead.

Asset universe:
  SPY  — SPDR S&P 500 ETF  (US equities)
  EFA  — iShares MSCI EAFE (international developed equities ex-US)
  AGG  — iShares Core US Aggregate Bond ETF (safe haven)

Why these three?
  SPY vs EFA captures relative strength between the two largest equity
  markets.  In a global bull, the US or international market leads — we
  own whichever is strongest.  AGG provides a positive-return safe haven
  because bonds historically rally when equities crash (flight to safety
  + central bank rate cuts).  The 2022 exception (both fell) is a known
  limitation — see docs/10_market_cap_rotation.md section 7.3.

Known limitations:
  1. 12-month lookback means missing the first 1-3 months of any recovery.
  2. In 2022, AGG and SPY fell simultaneously — the safe haven failed.
  3. EFA has underperformed SPY for most of 2010–2024 (US exceptionalism);
     the strategy will often hold SPY but still compute the comparison.

The 12-month return skips the most recent month:
  return = close[today - 1 month] / close[today - 12 months] - 1
  This avoids the well-documented short-term reversal effect (1–4 week
  horizon returns tend to reverse).  Implemented here as 252-day lookback
  (the _close_252d column) without the 1-month skip for simplicity —
  the difference is small for monthly-rebalancing strategies.

See docs/08_dual_momentum.md and docs/10_market_cap_rotation.md.

双动量策略（Antonacci, 2012）。

使用两种动量信号在三种资产之间进行月度轮动：

  相对动量 — 比较 SPY 与 EFA：买入 12 个月收益率更高的资产（更强的风险资产）。

  绝对动量 — 如果相对动量胜者的 12 个月收益率低于国库券利率（近似为 0%），
             则转入避险资产（AGG——综合债券）。

资产池：
  SPY  — SPDR 标普 500 ETF（美国股票）
  EFA  — iShares MSCI EAFE（美国以外的国际发达市场股票）
  AGG  — iShares 美国核心综合债券 ETF（避险资产）

为何选择这三种资产？
  SPY 对比 EFA 捕捉了全球两大股票市场之间的相对强弱。在全球牛市中，
  美国或国际市场中总有一个领涨——我们持有最强的那个。
  AGG 提供正收益避险资产，因为历史上股票崩盘时债券往往上涨
  （资金避险 + 央行降息）。2022 年的例外（两者同时下跌）是已知局限性——
  见 docs/10_market_cap_rotation.md 第 7.3 节。

已知局限性：
  1. 12 个月回看期意味着会错过每次复苏最初的 1-3 个月。
  2. 2022 年，AGG 和 SPY 同步下跌——避险功能失效。
  3. 2010–2024 年间 EFA 大部分时间跑输 SPY（美国例外论）；
     该策略通常持有 SPY，但仍会计算比较。

12 个月收益率跳过最近一个月：
  收益率 = close[今天 - 1 个月] / close[今天 - 12 个月] - 1
  这避免了有充分记录的短期反转效应（1-4 周回报倾向于反转）。
  此处为简便起见，实现为 252 日回看（_close_252d 列），省略了 1 个月跳过——
  对于月度再平衡策略，差异很小。

详见 docs/08_dual_momentum.md 和 docs/10_market_cap_rotation.md。
"""

import pandas as pd

from src.backtest.multi_asset_engine import MultiAssetStrategy

# The three symbols this strategy trades
SPY = "SPY"
EFA = "EFA"
AGG = "AGG"

TBILL_RATE = 0.0   # simplified: absolute momentum fires when return < 0%


class DualMomentum(MultiAssetStrategy):
    """
    Monthly relative + absolute momentum rotation across SPY, EFA, and AGG.

    在 SPY、EFA 和 AGG 之间进行月度相对动量 + 绝对动量轮动。
    """

    def select_holding(
        self,
        date: pd.Timestamp,
        closes: dict[str, float],
        close_252d: dict[str, float | None],
    ) -> str | None:
        """
        Returns SPY, EFA, or AGG depending on momentum signals.
        Returns None (cash) only if price data is missing.

        根据动量信号返回 SPY、EFA 或 AGG。
        仅在价格数据缺失时返回 None（持有现金）。
        """
        spy_now  = closes.get(SPY)
        efa_now  = closes.get(EFA)
        agg_now  = closes.get(AGG)
        spy_252  = close_252d.get(SPY)
        efa_252  = close_252d.get(EFA)

        # Need at least SPY and its lookback to make a decision
        # 至少需要 SPY 及其回看数据才能做出决策
        if spy_now is None or spy_252 is None or spy_252 <= 0:
            return AGG if agg_now else None

        spy_mom = (spy_now / spy_252) - 1

        # Compute EFA momentum only if data is available
        # 仅在数据可用时计算 EFA 动量
        efa_mom: float | None = None
        if efa_now is not None and efa_252 is not None and efa_252 > 0:
            efa_mom = (efa_now / efa_252) - 1

        # ── Step 1: Relative momentum ─────────────────────────────────────────
        # 第 1 步：相对动量
        # Pick the stronger risky asset
        # 选择更强的风险资产
        if efa_mom is not None and efa_mom > spy_mom:
            winner     = EFA
            winner_mom = efa_mom
        else:
            winner     = SPY
            winner_mom = spy_mom

        # ── Step 2: Absolute momentum ─────────────────────────────────────────
        # 第 2 步：绝对动量
        # Is the winner actually going up vs T-bills?
        # 胜者相对国库券利率是否真的在上涨？
        if winner_mom > TBILL_RATE:
            return winner
        else:
            # Both risky assets have negative absolute momentum → safe haven
            # 两种风险资产的绝对动量均为负 → 转入避险资产
            return AGG if agg_now else None

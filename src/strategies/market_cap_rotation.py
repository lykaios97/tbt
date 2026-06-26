"""
Market-Cap Rotation Strategy.

Holds 100% in the single company with the largest market capitalisation,
switching monthly if the #1 changes.

Universe: 12 historically large-cap US companies that have each held (or
contested) the #1 spot since 2000.

Market cap proxy: Close × shares_outstanding_current.
Using current shares is a deliberate simplification — shares change slowly
for blue chips (1-3%/year from buybacks) and the ranking rarely changes as a
result.  Apple's heavy buybacks (26B → 15B shares) slightly understate its
historical dominance but do not change the monthly ranking outcome.

Survivorship bias note: GE and XOM are included even though their market caps
collapsed after their respective peaks.  This partially corrects for the
survivorship bias that would arise from using today's top-10 list only.

See docs/10_market_cap_rotation.md for the full explanation.

市值轮动策略。

100% 持有市值最大的单一公司，若第一名发生变化则每月切换。

资产池：12 家历史上的美国大市值公司，自 2000 年以来各自曾持有（或
争夺）市值第一的位置。

市值代理：收盘价 × 当前流通股数。
使用当前股数是有意为之的简化——蓝筹股的股数变化缓慢
（因回购每年变化 1-3%），排名因此很少改变。
苹果公司大规模回购（260 亿 → 150 亿股）略微低估了其历史主导地位，
但不影响月度排名结果。

幸存者偏差说明：尽管 GE 和 XOM 在各自峰值后市值大幅缩水，仍被纳入其中。
这部分纠正了仅使用当今前 10 名名单所产生的幸存者偏差。

完整说明请参阅 docs/10_market_cap_rotation.md。
"""

import pandas as pd

from src.backtest.multi_asset_engine import MultiAssetStrategy

# ── Universe ──────────────────────────────────────────────────────────────────
# Companies that have each contested the #1 global market-cap spot since 2000.
# 自 2000 年以来各自曾争夺全球市值第一位置的公司。
# GE   : #1 in early 2000s; GFC and management failures cratered it
#        2000 年代初市值第一；金融危机和管理失误导致其崩塌
# XOM  : #1 2005–2012 during the oil supercycle
#        2005–2012 年石油超级周期期间市值第一
# MSFT : #1 1999–2000, #1 again 2019–present (Azure cloud + AI)
#        1999–2000 年市值第一，2019 年至今再度登顶（Azure 云 + AI）
# AAPL : #1 2011–2024 (iPhone era)
#        2011–2024 年市值第一（iPhone 时代）
# GOOGL: IPO 2004; consistently top-5
#        2004 年上市；持续位列前五
# AMZN : top-5 from ~2017
#        约 2017 年起跻身前五
# META : IPO 2012 (as Facebook); entered top-10 ~2014
#        2012 年以 Facebook 名义上市；约 2014 年进入前十
# NVDA : entered top-5 in 2023 (AI GPU monopoly)
#        2023 年进入前五（AI GPU 垄断地位）
# JNJ  : defensive healthcare; always large but never #1
#        防御性医疗保健；始终体量庞大但从未登顶
# JPM  : largest US bank; large but rarely top-5 overall
#        美国最大银行；体量大但整体上鲜少进入前五
# BRK-B: Berkshire Hathaway B-shares; large, stable, never #1
#        伯克希尔哈撒韦 B 股；体量大、稳定，从未登顶
UNIVERSE = [
    "GE",
    "XOM",
    "MSFT",
    "AAPL",
    "GOOGL",
    "AMZN",
    "META",
    "NVDA",
    "JNJ",
    "JPM",
    "BRK-B",
]


class MarketCapRotation(MultiAssetStrategy):
    """
    Monthly rotation to the #1 company by market-cap proxy.

    Args:
        shares: {symbol: shares_outstanding} — fetched once via fetch_shares().
                Symbols with 0 shares are excluded.

    按市值代理每月轮动至排名第一的公司。

    参数：
        shares: {symbol: 流通股数} — 通过 fetch_shares() 获取一次。
                股数为 0 的标的被排除。
    """

    def __init__(self, shares: dict[str, float]):
        self._shares = {s: v for s, v in shares.items() if v > 0}

    def select_holding(
        self,
        date: pd.Timestamp,
        closes: dict[str, float],
        close_252d: dict[str, float | None],
    ) -> str | None:
        """Return the symbol with the highest market-cap proxy this month.
        返回本月市值代理最高的标的代码。"""
        market_caps: dict[str, float] = {}

        for sym, shares in self._shares.items():
            price = closes.get(sym)
            if price is None or (isinstance(price, float) and pd.isna(price)) or price <= 0:
                continue
            market_caps[sym] = price * shares

        if not market_caps:
            return None

        return max(market_caps, key=lambda s: market_caps[s])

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
"""

import pandas as pd

from src.backtest.multi_asset_engine import MultiAssetStrategy

# ── Universe ──────────────────────────────────────────────────────────────────
# Companies that have each contested the #1 global market-cap spot since 2000.
# GE   : #1 in early 2000s; GFC and management failures cratered it
# XOM  : #1 2005–2012 during the oil supercycle
# MSFT : #1 1999–2000, #1 again 2019–present (Azure cloud + AI)
# AAPL : #1 2011–2024 (iPhone era)
# GOOGL: IPO 2004; consistently top-5
# AMZN : top-5 from ~2017
# META : IPO 2012 (as Facebook); entered top-10 ~2014
# NVDA : entered top-5 in 2023 (AI GPU monopoly)
# JNJ  : defensive healthcare; always large but never #1
# JPM  : largest US bank; large but rarely top-5 overall
# BRK-B: Berkshire Hathaway B-shares; large, stable, never #1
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
    """

    def __init__(self, shares: dict[str, float]):
        self._shares = {s: v for s, v in shares.items() if v > 0}

    def select_holding(
        self,
        date: pd.Timestamp,
        closes: dict[str, float],
        close_252d: dict[str, float | None],
    ) -> str | None:
        """Return the symbol with the highest market-cap proxy this month."""
        market_caps: dict[str, float] = {}

        for sym, shares in self._shares.items():
            price = closes.get(sym)
            if price is None or (isinstance(price, float) and pd.isna(price)) or price <= 0:
                continue
            market_caps[sym] = price * shares

        if not market_caps:
            return None

        return max(market_caps, key=lambda s: market_caps[s])

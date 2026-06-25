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
        """
        spy_now  = closes.get(SPY)
        efa_now  = closes.get(EFA)
        agg_now  = closes.get(AGG)
        spy_252  = close_252d.get(SPY)
        efa_252  = close_252d.get(EFA)

        # Need at least SPY and its lookback to make a decision
        if spy_now is None or spy_252 is None or spy_252 <= 0:
            return AGG if agg_now else None

        spy_mom = (spy_now / spy_252) - 1

        # Compute EFA momentum only if data is available
        efa_mom: float | None = None
        if efa_now is not None and efa_252 is not None and efa_252 > 0:
            efa_mom = (efa_now / efa_252) - 1

        # ── Step 1: Relative momentum ─────────────────────────────────────────
        # Pick the stronger risky asset
        if efa_mom is not None and efa_mom > spy_mom:
            winner     = EFA
            winner_mom = efa_mom
        else:
            winner     = SPY
            winner_mom = spy_mom

        # ── Step 2: Absolute momentum ─────────────────────────────────────────
        # Is the winner actually going up vs T-bills?
        if winner_mom > TBILL_RATE:
            return winner
        else:
            # Both risky assets have negative absolute momentum → safe haven
            return AGG if agg_now else None

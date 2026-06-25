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
    """

    def __init__(self, shares: dict[str, float], regime_series: pd.Series):
        self._mcr     = MarketCapRotation(shares)
        self._dm      = DualMomentum()
        self._regimes = regime_series

    def _regime_at(self, date: pd.Timestamp) -> Regime:
        """Return the regime for the given date, falling back to SIDEWAYS."""
        if date in self._regimes.index:
            return self._regimes[date]
        # Forward-fill: use the most recent prior regime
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
            return self._mcr.select_holding(date, closes, close_252d)
        else:
            # Defensive: rotate between SPY / EFA / AGG via momentum
            return self._dm.select_holding(date, closes, close_252d)

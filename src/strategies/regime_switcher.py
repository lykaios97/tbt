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
"""

import pandas as pd

from src.indicators.regime import Regime, RegimeDetector
from src.strategies.absolute_momentum import AbsoluteMomentum, add_momentum_col
from src.strategies.base import BaseStrategy, Signal, TradeSignal
from src.strategies.core_satellite import CoreSatellite
from src.strategies.rsi_mean_reversion import RSIMeanReversion
from src.strategies.volatility_scaled import VolatilityScaled


# Which sub-strategy class handles each regime.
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
    """

    def __init__(self):
        self._detector        = RegimeDetector()
        self._current_regime: Regime | None = None
        self._active:         BaseStrategy | None = None
        self._switching       = False   # True for one bar after a strategy swap

    # ── Public API ────────────────────────────────────────────────────────────

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        regime = self._detector.detect(row)

        # ── Regime change handling ────────────────────────────────────────────
        if regime != self._current_regime:
            old_cls = REGIME_STRATEGY_MAP.get(self._current_regime)
            new_cls = REGIME_STRATEGY_MAP[regime]
            old     = self._current_regime.value if self._current_regime else "none"
            self._current_regime = regime

            if new_cls is not old_cls or self._active is None:
                # Different strategy class — swap it out with a fresh instance
                self._active    = new_cls()
                self._switching = True

                if position_open:
                    return TradeSignal(
                        Signal.SELL,
                        reason=f"regime change {old} → {regime.value}: closing position",
                    )
            # else: BULL↔SIDEWAYS — same VolatilityScaled instance continues,
            # no position close, no settlement bar needed

        # ── One-bar settlement after a strategy swap ───────────────────────────
        if self._switching:
            self._switching = False
            return TradeSignal(Signal.HOLD, f"settling into {regime.value} regime")

        # ── Delegate to active sub-strategy ──────────────────────────────────
        signal = self._active.generate_signal(row, position_open)
        signal.reason = f"[{regime.value}] {signal.reason}"
        return signal

    @property
    def current_regime(self) -> Regime | None:
        return self._current_regime

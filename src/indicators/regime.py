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

# Realised-vol threshold for the HIGH_VOL override (annualised, 20-day window)
VOL_CRISIS_THRESHOLD = 0.25   # 25 % annualised → crisis / panic mode

# ADX threshold separating trending from sideways
ADX_TREND_THRESHOLD  = 18     # used alongside EMA alignment; lower than Wilder's 25
                              # because slow bull markets often have ADX 18-25

# Minimum bars above EMA200 required before calling a BULL regime
# (prevents flip-flopping on brief EMA200 crossings)
CONFIRM_BARS = 3
# ─────────────────────────────────────────────────────────────────────────────


class RegimeDetector:
    """
    Stateful detector: tracks a short history of daily returns and EMA200
    crossings so it can apply the confirmation window.

    Call detect(row) once per bar in the same order as your price data.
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
        """
        close  = row["Close"]
        ema200 = row.get("EMA_200")
        ema20  = row.get("EMA_20")
        ema50  = row.get("EMA_50")
        adx    = row.get("ADX")

        # ── Update realised-vol buffer ────────────────────────────────────────
        if self._prev_close is not None and self._prev_close > 0:
            self._returns.append((close - self._prev_close) / self._prev_close)
            if len(self._returns) > self.vol_window:
                self._returns.pop(0)
        self._prev_close = close

        # ── Update EMA200 confirmation counter ────────────────────────────────
        if pd.isna(ema200):
            return Regime.BEAR   # no data yet — stay defensive
        above_ema200 = close > ema200
        if above_ema200:
            self._bars_above_ema200 = min(self._bars_above_ema200 + 1, 999)
        else:
            self._bars_above_ema200 = 0

        # ── 1. HIGH_VOL override ──────────────────────────────────────────────
        if len(self._returns) >= self.vol_window:
            realised_vol = float(np.std(self._returns) * np.sqrt(252))
            if realised_vol > self.vol_crisis:
                return Regime.HIGH_VOL

        # ── 2. BEAR ───────────────────────────────────────────────────────────
        if self._bars_above_ema200 < self.confirm_bars:
            return Regime.BEAR

        # ── 3. BULL vs SIDEWAYS ───────────────────────────────────────────────────
        #
        # EMA20 > EMA50 (short-term average above medium-term = buyers in control)
        # AND ADX >= threshold (trend has real momentum behind it, not just noise).
        #
        # Why both conditions are required:
        #   - EMA20 > EMA50 alone fires too often in sideways markets where the
        #     short average briefly drifts above the medium one with no follow-through.
        #   - ADX alone fires in bear-market bounces and whipsaws where the direction
        #     of the trend is unclear despite high speed.
        #   Together they filter to genuine, directional trends.
        ema_aligned  = (not pd.isna(ema20) and not pd.isna(ema50) and ema20 > ema50)
        adx_confirms = (not self.adx_required) or (not pd.isna(adx) and adx >= self.adx_trend)

        if ema_aligned and adx_confirms:
            return Regime.BULL

        return Regime.SIDEWAYS

    def realised_vol(self) -> float | None:
        """Return current annualised 20-day realised vol (None if not enough data)."""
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
    """
    det = detector if detector is not None else RegimeDetector()
    return pd.Series(
        {date: det.detect(row) for date, row in df.iterrows()},
        dtype=object,
    )

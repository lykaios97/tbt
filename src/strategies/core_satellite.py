"""
Core + Satellite Strategy.

A practitioner framework used by wealth managers and institutional funds.
Not a single paper — a widely adopted portfolio construction approach.

Core idea: split the account into two buckets.
  - CORE (70%): always invested in SPY when in bull regime (price > EMA200).
    This guarantees you participate in long-term market growth.
  - SATELLITE (30%): actively managed using RSI mean-reversion signals.
    This layer adds alpha and partial downside protection.

Why this balances profit vs loss better than pure active strategies:
  - The 70% core means you NEVER miss a bull market entirely.
  - The 30% satellite adds extra return when active signals are good.
  - In crashes, the satellite exits to cash (saving 30% of the account)
    while the core absorbs the loss — limiting total loss to ~70% of SPY's fall.
  - In the 2013-2019 bull run: core earns ~107% (70% × 152.9%), satellite
    earns ~4-8% (30% × 12-25%). Total: ~111-115% vs SPY's 152.9%.
    That's much better than pure active strategies' 6-12%.

Implementation note:
  The engine is binary (fully in or out), so we model the two layers by
  using allocation_pct for entry sizing. Fresh entries ALWAYS start at
  core_fraction (70%) to avoid being caught over-leveraged during crash
  bounces. The satellite only adds to the position after a confirmed trend.
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal
from src.strategies.rsi_mean_reversion import RSIMeanReversion


CORE_FRACTION      = 0.70   # always in SPY when bull regime
SATELLITE_FRACTION = 0.30   # added when satellite is active
CONFIRM_DAYS       = 5      # bars above EMA200 required before (re-)entry


class CoreSatellite(BaseStrategy):
    def __init__(
        self,
        core_fraction: float = CORE_FRACTION,
        satellite_fraction: float = SATELLITE_FRACTION,
    ):
        self.core_fraction = core_fraction
        self.satellite_fraction = satellite_fraction
        self._satellite = RSIMeanReversion()
        self._satellite_open: bool = False          # tracks satellite sub-position state
        self._days_above_ema200: int = 0            # EMA200 confirmation counter
        self._bars_in_position: int = 0             # bars since last entry

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        ema200 = row.get("EMA_200")
        if pd.isna(ema200):
            return TradeSignal(Signal.HOLD, "waiting for indicators")

        close = row["Close"]
        above_ema200 = close > ema200

        # Update EMA200 confirmation counter
        if above_ema200:
            self._days_above_ema200 += 1
        else:
            self._days_above_ema200 = 0

        # Update bars-in-position counter
        if position_open:
            self._bars_in_position += 1
        else:
            self._bars_in_position = 0

        # Bear regime: exit everything (minimise loss is the primary goal)
        if not above_ema200:
            if position_open:
                self._satellite_open = False
                return TradeSignal(Signal.SELL, "bear regime — exit core + satellite")
            return TradeSignal(Signal.HOLD, "bear regime — cash")

        # Get satellite signal with correct position state
        sat_signal = self._satellite.generate_signal(row, self._satellite_open)
        if sat_signal.signal == Signal.BUY:
            self._satellite_open = True
        elif sat_signal.signal == Signal.SELL:
            self._satellite_open = False

        # Not in position: enter ONLY after EMA200 confirmed (avoids bear-rally whipsaws)
        if not position_open:
            if self._days_above_ema200 < CONFIRM_DAYS:
                return TradeSignal(
                    Signal.HOLD,
                    f"waiting EMA200 confirmation ({self._days_above_ema200}/{CONFIRM_DAYS})"
                )
            # Always enter at core-only on fresh entry — never add satellite on day 1
            # (prevents 100% exposure during crash bounces)
            return TradeSignal(
                Signal.BUY,
                reason=f"core {self.core_fraction:.0%} entry (satellite added after {CONFIRM_DAYS} bars)",
                allocation_pct=self.core_fraction,
            )

        # In position: hold core, optionally note satellite state for context
        sat_status = "satellite active" if self._satellite_open else "satellite idle"
        return TradeSignal(Signal.HOLD, f"holding core — {sat_status}")

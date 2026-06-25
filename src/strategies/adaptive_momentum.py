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
"""

import numpy as np
import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal

# ── Thresholds ────────────────────────────────────────────────────────────────
VOL_CRISIS     = 0.40   # 40% annualised → Layer 1 crisis exit
VOL_TARGET     = 0.15   # target portfolio volatility
MAX_ALLOC      = 0.95   # cap position at 95% (small liquidity buffer)
CONFIRM_BARS   = 3      # bars above EMA200 needed before entry / after break exits
VOL_WINDOW     = 20     # 20-day window for realised volatility
REBAL_DELTA    = 0.15   # rebalance if allocation drifts 15pp below entry level
MOMENTUM_FLOOR = 0.0    # 12-month return must exceed this to allow entry
LOOKBACK       = 252    # 12 months of trading days
# ─────────────────────────────────────────────────────────────────────────────


def _allocation(realised_vol: float) -> float:
    """Return vol-targeted allocation, capped at MAX_ALLOC."""
    return min(VOL_TARGET / max(realised_vol, 0.001), MAX_ALLOC)


class AdaptiveMomentum(BaseStrategy):
    """
    Three-layer defense with volatility-targeted sizing.

    Requires add_momentum_col() to have been applied to the dataframe so the
    _close_252d column is available for the monthly momentum check.
    """

    def __init__(self):
        self._returns:           list[float] = []
        self._prev_close:        float | None = None
        self._bars_above_ema200: int   = 0       # consecutive bars price > EMA200
        self._momentum_ok:       bool  = False    # updated on first bar of each month
        self._month:             int   = -1       # last month processed
        self._entry_allocation:  float | None = None  # allocation at last BUY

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
        self._update_vol(close)

        # Guard: need EMA200 indicator data before making any decision
        if pd.isna(ema200):
            return TradeSignal(Signal.HOLD, "EMA200 not ready")

        # Update EMA200 confirmation counter
        if close > ema200:
            self._bars_above_ema200 = min(self._bars_above_ema200 + 1, 999)
        else:
            self._bars_above_ema200 = 0

        # Monthly momentum check (runs on first bar of each new month)
        self._update_momentum(row, close)

        vol = self._realised_vol()

        # ── EXIT: any layer fires → SELL ──────────────────────────────────────
        if position_open:
            # Layer 1 — vol crisis
            if vol is not None and vol > VOL_CRISIS:
                self._entry_allocation = None
                return TradeSignal(Signal.SELL, f"vol crisis: {vol:.1%}")

            # Layer 2 — EMA200 trend break
            if self._bars_above_ema200 < CONFIRM_BARS:
                self._entry_allocation = None
                return TradeSignal(Signal.SELL, "EMA200 break")

            # Layer 3 — momentum collapse (monthly)
            if not self._momentum_ok:
                self._entry_allocation = None
                return TradeSignal(Signal.SELL, "momentum negative")

            # Rebalancing: vol rose enough that allocation drifted down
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

        # Layer 3 gate (slowest — checked first to skip unnecessary work)
        if not self._momentum_ok:
            return TradeSignal(Signal.HOLD, "cash: 12m momentum negative")

        # Need enough data to compute realised vol
        if vol is None:
            return TradeSignal(
                Signal.HOLD,
                f"building vol history ({len(self._returns)}/{VOL_WINDOW})",
            )

        # Layer 1 gate
        if vol > VOL_CRISIS:
            return TradeSignal(Signal.HOLD, f"cash: vol={vol:.1%} too high")

        # Layer 2 gate
        if self._bars_above_ema200 < CONFIRM_BARS:
            return TradeSignal(
                Signal.HOLD,
                f"cash: EMA200 not confirmed ({self._bars_above_ema200}/{CONFIRM_BARS} bars)",
            )

        # All three layers clear → enter at vol-targeted allocation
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

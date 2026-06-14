"""
Volatility-Scaled Trend Following.

Academic backing: Moreira & Muir (2017) "Volatility-Managed Portfolios";
AQR practitioner research on risk parity and volatility targeting.

Core idea: target a FIXED portfolio volatility (e.g. 15% annualised).
When markets are calm → allocate more. When markets are turbulent → pull back.
This naturally reduces exposure before and during crashes (volatility always
spikes before the bottom) and re-enters as markets stabilise.

Rules:
  1. Regime filter: price must be above EMA200 to invest at all.
  2. Target volatility = 15% annualised.
  3. Current volatility = 20-day realised vol of daily returns (annualised).
  4. Allocation = target_vol / current_vol × base_allocation
     - Capped at max_allocation (don't over-allocate)
     - Floored at 5% when in bull regime (keeps a minimum stake)
  5. Rebalancing: if allocation would drop by more than 15pp from entry
     allocation, exit and immediately re-enter at the new, lower allocation.
     This simulates dynamic position sizing the binary engine cannot do natively.

Why this balances profit vs loss:
  - In calm bull markets: vol is low → allocation is high → captures gains
  - As market starts to crack: vol spikes → rebalance triggers → reduces exposure
  - In full bear market: below EMA200 → allocation = 0 (cash)
  - After crash, as vol settles: allocation rebuilds gradually

Historical behaviour: reduces max drawdown by ~30-40% vs buy-and-hold
while sacrificing only ~15-20% of bull-market gains.
"""

import pandas as pd
import numpy as np

from src.strategies.base import BaseStrategy, Signal, TradeSignal

TARGET_VOL  = 0.15    # 15% annualised target portfolio volatility
BASE_ALLOC  = 0.80    # base allocation when vol = target
MAX_ALLOC   = 0.95    # never go above 95%
VOL_WINDOW  = 20      # 20-day rolling window for realised vol
REBAL_DELTA = 0.15    # exit to rebalance if allocation would drop by 15pp


class VolatilityScaled(BaseStrategy):
    def __init__(
        self,
        target_vol: float = TARGET_VOL,
        base_alloc: float = BASE_ALLOC,
        max_alloc: float = MAX_ALLOC,
        vol_window: int = VOL_WINDOW,
        rebal_delta: float = REBAL_DELTA,
    ):
        self.target_vol  = target_vol
        self.base_alloc  = base_alloc
        self.max_alloc   = max_alloc
        self.vol_window  = vol_window
        self.rebal_delta = rebal_delta

        self._returns_buffer: list[float] = []
        self._prev_close: float | None = None
        self._entry_allocation: float | None = None  # allocation at last BUY
        self._rebalancing: bool = False              # True right after a rebalance exit

    def _compute_allocation(self, realised_vol: float) -> float:
        raw = self.base_alloc * (self.target_vol / realised_vol)
        return min(self.max_alloc, max(0.05, raw))

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close  = row["Close"]
        ema200 = row.get("EMA_200")

        if pd.isna(ema200):
            self._update(close)
            return TradeSignal(Signal.HOLD, "EMA200 not ready")

        # Update vol estimate (runs every bar, including cash periods)
        if self._prev_close is not None and self._prev_close > 0:
            daily_ret = (close - self._prev_close) / self._prev_close
            self._returns_buffer.append(daily_ret)
            if len(self._returns_buffer) > self.vol_window:
                self._returns_buffer.pop(0)
        self._update(close)

        # Regime filter: below EMA200 = bear market → cash
        if close < ema200:
            if position_open:
                self._entry_allocation = None
                self._rebalancing = False
                return TradeSignal(Signal.SELL, "below EMA200 — exit to cash")
            return TradeSignal(Signal.HOLD, "cash: bear regime")

        # Wait until we have enough history to estimate vol
        if len(self._returns_buffer) < self.vol_window:
            return TradeSignal(Signal.HOLD, f"building vol history ({len(self._returns_buffer)}/{self.vol_window})")

        # Compute volatility-scaled allocation
        realised_vol = float(np.std(self._returns_buffer) * np.sqrt(252))
        if realised_vol < 0.001:
            realised_vol = 0.001
        allocation = self._compute_allocation(realised_vol)

        if position_open:
            # Rebalance trigger: if allocation has dropped significantly since entry,
            # exit and re-enter immediately at the correct smaller size.
            if (
                self._entry_allocation is not None
                and allocation < self._entry_allocation - self.rebal_delta
            ):
                self._entry_allocation = None
                self._rebalancing = True
                return TradeSignal(
                    Signal.SELL,
                    f"rebalance: vol={realised_vol:.1%}, new alloc={allocation:.0%}"
                )
            return TradeSignal(Signal.HOLD, f"holding, vol={realised_vol:.1%}, alloc={allocation:.0%}")

        # Entry (new position or immediate re-entry after rebalance)
        self._rebalancing = False
        self._entry_allocation = allocation
        return TradeSignal(
            Signal.BUY,
            reason=f"bull regime, vol={realised_vol:.1%}, alloc={allocation:.0%}",
            allocation_pct=allocation,
        )

    def _update(self, close: float) -> None:
        self._prev_close = close

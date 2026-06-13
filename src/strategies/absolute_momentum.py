"""
Absolute Momentum (Time-Series Momentum) — Gary Antonacci (2012).

Academic backing: Moskowitz, Ooi & Pedersen (2012); Antonacci (2014).

Core idea: if an asset's own return over the past N months is positive,
it tends to keep going up. If negative, it tends to keep falling.
This is called "absolute" or "time-series" momentum — we compare the
asset to its own past, not to other assets.

Rules (checked on the first bar of each month):
  - 12-month SPY return > 0 AND price > EMA200 → invest 80% of account
  - Either condition fails → exit to 100% cash

Why this balances profit vs loss:
  - In bull markets: almost always invested at 80% → captures most gains
  - In bear markets: 12-month return turns negative → exits to cash
  - The lag (12-month lookback) means we miss the first ~10% of each crash,
    but we avoid the remaining 30-45%. Net win over full cycles.

Historical stats (1974-2024, per Antonacci):
  Annual return: ~13%   Max drawdown: ~20%   Sharpe: ~0.9
  vs SPY buy-and-hold:  ~10%              ~55%          ~0.5
"""

import pandas as pd

from src.strategies.base import BaseStrategy, Signal, TradeSignal

ALLOCATION = 0.80          # invest 80% of account when signal is on
LOOKBACK_DAYS = 252        # 12 months of trading days


class AbsoluteMomentum(BaseStrategy):
    def __init__(self, allocation: float = ALLOCATION, lookback: int = LOOKBACK_DAYS):
        self.allocation = allocation
        self.lookback = lookback
        self._month: int = -1   # track month to only recheck monthly

    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        close = row["Close"]
        ema200 = row.get("EMA_200")
        date = row.name if hasattr(row, "name") else None

        if pd.isna(ema200):
            return TradeSignal(Signal.HOLD, "EMA200 not ready")

        # Only re-evaluate on the first bar of each month (reduces trading costs)
        current_month = date.month if date is not None else -1
        if current_month == self._month:
            return TradeSignal(Signal.HOLD, "same month — holding current position")
        self._month = current_month

        # 12-month momentum: is SPY higher than it was 252 trading days ago?
        past_close = row.get(f"_close_{self.lookback}d")  # populated by add_momentum_col
        if past_close is None or pd.isna(past_close):
            return TradeSignal(Signal.HOLD, "insufficient history for momentum")

        momentum_positive = close > past_close
        above_ema200 = close > ema200

        if momentum_positive and above_ema200:
            if position_open:
                return TradeSignal(Signal.HOLD, "momentum on — staying invested")
            return TradeSignal(
                Signal.BUY,
                reason=f"12m momentum positive, above EMA200 — invest {self.allocation:.0%}",
                allocation_pct=self.allocation,
            )
        else:
            reason_parts = []
            if not momentum_positive:
                reason_parts.append("12m momentum negative")
            if not above_ema200:
                reason_parts.append("below EMA200")
            reason = " + ".join(reason_parts)
            if position_open:
                return TradeSignal(Signal.SELL, f"exit to cash: {reason}")
            return TradeSignal(Signal.HOLD, f"cash: {reason}")


def add_momentum_col(df: pd.DataFrame, lookback: int = LOOKBACK_DAYS) -> pd.DataFrame:
    """Add a lagged close column so AbsoluteMomentum can check 12m return."""
    df = df.copy()
    df[f"_close_{lookback}d"] = df["Close"].shift(lookback)
    return df

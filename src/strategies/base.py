"""
Abstract base class for all trading strategies.

A strategy receives a row of indicator data and returns a signal.
It knows nothing about execution or risk sizing — that's the backtest engine's job.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd


class Signal(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass
class TradeSignal:
    signal: Signal
    reason: str = ""
    stop_price: Optional[float] = None    # if None, no hard stop — rely on SELL signal
    target_price: Optional[float] = None
    allocation_pct: Optional[float] = None  # if set, invest this fraction of account (0.0-1.0)
                                             # overrides ATR-based position sizing


class BaseStrategy(ABC):
    """Subclass this and implement generate_signal()."""

    @abstractmethod
    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        """
        Called once per bar.

        Args:
            row:            Current bar (all OHLCV + indicator columns).
            position_open:  True if we currently hold a position.

        Returns:
            TradeSignal with signal, optional stop_price and target_price.
        """
        ...

    def name(self) -> str:
        return self.__class__.__name__

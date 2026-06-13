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
    stop_price: Optional[float] = None   # required with BUY signals
    target_price: Optional[float] = None # optional profit target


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

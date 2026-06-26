"""
Abstract base class for all trading strategies.
抽象基类，用于定义所有交易策略的通用接口。

A strategy receives a row of indicator data and returns a signal.
策略接收一行指标数据并返回一个交易信号。
It knows nothing about execution or risk sizing — that's the backtest engine's job.
策略本身不负责执行或仓位管理——那是回测引擎的职责。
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
    # 若为 None，则无硬性止损——依赖 SELL 信号退出
    target_price: Optional[float] = None
    allocation_pct: Optional[float] = None  # if set, invest this fraction of account (0.0-1.0)
    # 若设置，则按该比例投入账户资金（0.0-1.0）
                                             # overrides ATR-based position sizing
                                             # 覆盖基于 ATR 的仓位计算


class BaseStrategy(ABC):
    """Subclass this and implement generate_signal().
    继承此类并实现 generate_signal() 方法。"""

    @abstractmethod
    def generate_signal(self, row: pd.Series, position_open: bool) -> TradeSignal:
        """
        Called once per bar.
        每根 K 线调用一次。

        Args:
            row:            Current bar (all OHLCV + indicator columns).
            row:            当前 K 线数据（包含所有 OHLCV 与指标列）。
            position_open:  True if we currently hold a position.
            position_open:  若当前持有仓位则为 True。

        Returns:
            TradeSignal with signal, optional stop_price and target_price.
            返回包含信号、可选止损价和目标价的 TradeSignal 对象。
        """
        ...

    def name(self) -> str:
        return self.__class__.__name__

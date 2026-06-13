"""
Simple event-driven backtesting engine.

Simulates trading one bar at a time on daily data.
Handles: position opening/closing, stop-losses, trailing stops, slippage.

This is deliberately simple — it correctly handles the most important mechanics
without the complexity of multi-asset or intraday simulation.
"""

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from src.risk.manager import AccountState, RiskConfig, position_size, stop_from_atr
from src.strategies.base import BaseStrategy, Signal


@dataclass
class Trade:
    entry_date: str
    entry_price: float
    shares: int
    stop_price: float
    target_price: Optional[float]
    exit_date: str = ""
    exit_price: float = 0.0
    exit_reason: str = ""
    pnl: float = 0.0

    @property
    def pnl_pct(self) -> float:
        if self.entry_price == 0:
            return 0.0
        return (self.exit_price - self.entry_price) / self.entry_price


@dataclass
class BacktestResult:
    trades: list[Trade] = field(default_factory=list)
    equity_curve: pd.Series = field(default_factory=pd.Series)
    final_value: float = 0.0
    initial_value: float = 0.0

    @property
    def total_return(self) -> float:
        return (self.final_value - self.initial_value) / self.initial_value

    @property
    def win_rate(self) -> float:
        wins = sum(1 for t in self.trades if t.pnl > 0)
        return wins / len(self.trades) if self.trades else 0.0

    @property
    def max_drawdown(self) -> float:
        if self.equity_curve.empty:
            return 0.0
        rolling_max = self.equity_curve.cummax()
        dd = (self.equity_curve - rolling_max) / rolling_max
        return abs(dd.min())

    @property
    def sharpe_ratio(self) -> float:
        if self.equity_curve.empty or len(self.equity_curve) < 2:
            return 0.0
        daily_returns = self.equity_curve.pct_change().dropna()
        if daily_returns.std() == 0:
            return 0.0
        # Annualise: ~252 trading days per year
        return (daily_returns.mean() / daily_returns.std()) * (252 ** 0.5)

    def summary(self) -> str:
        lines = [
            "=" * 50,
            f"Trades:          {len(self.trades)}",
            f"Win rate:        {self.win_rate:.1%}",
            f"Total return:    {self.total_return:.2%}",
            f"Max drawdown:    {self.max_drawdown:.2%}",
            f"Sharpe ratio:    {self.sharpe_ratio:.2f}",
            f"Final value:     ${self.final_value:,.2f}",
            "=" * 50,
        ]
        return "\n".join(lines)


def run_backtest(
    df: pd.DataFrame,
    strategy: BaseStrategy,
    initial_capital: float = 10_000.0,
    config: RiskConfig = None,
    trailing_stop_trigger_pct: float = 0.03,  # activate trailing stop after +3%
    trailing_stop_pct: float = 0.015,          # trail at 1.5% below peak
) -> BacktestResult:
    """
    Run strategy on df and return a BacktestResult.

    df must already contain all indicator columns (use add_all_indicators).
    Uses next-bar open for execution to avoid look-ahead bias.
    """
    cfg = config or RiskConfig()
    account = AccountState(initial_value=initial_capital, config=cfg)
    equity = {}
    trades: list[Trade] = []

    position: Optional[Trade] = None
    peak_price_in_trade: float = 0.0

    rows = list(df.iterrows())

    for i, (date, row) in enumerate(rows):
        account.new_day()

        # Check circuit breakers
        ok, reason = account.can_trade()

        # Mark-to-market open position
        if position is not None:
            mark_price = row["Close"]
            current_value = account.current_value - (position.entry_price * position.shares) + (mark_price * position.shares)
            account.update(current_value)

            # Trailing stop logic
            if mark_price > peak_price_in_trade:
                peak_price_in_trade = mark_price
            trailing_stop = peak_price_in_trade * (1 - trailing_stop_pct) if peak_price_in_trade > position.entry_price * (1 + trailing_stop_trigger_pct) else None

            # Hard stop-loss (use Low of day as worst case fill)
            effective_stop = position.stop_price
            if trailing_stop and trailing_stop > effective_stop:
                effective_stop = trailing_stop

            if row["Low"] <= effective_stop:
                exit_price = effective_stop * (1 - cfg.slippage_pct)
                position.exit_date = str(date.date())
                position.exit_price = exit_price
                position.exit_reason = "stop-loss" if effective_stop == position.stop_price else "trailing-stop"
                position.pnl = (exit_price - position.entry_price) * position.shares
                trades.append(position)
                account.update(account.current_value + (exit_price - mark_price) * position.shares)
                position = None
                peak_price_in_trade = 0.0

        else:
            account.update(account.current_value)

        equity[date] = account.current_value

        if not ok:
            continue

        # Get signal
        signal = strategy.generate_signal(row, position is not None)

        # Execute next bar (use next row's open to avoid look-ahead)
        if signal.signal == Signal.BUY and position is None:
            if i + 1 >= len(rows):
                continue
            next_date, next_row = rows[i + 1]
            exec_price = next_row["Open"] * (1 + cfg.slippage_pct)
            atr = row.get("ATR", exec_price * 0.01)
            stop = signal.stop_price if signal.stop_price else stop_from_atr(exec_price, atr, cfg)
            shares = position_size(account.current_value, exec_price, stop, cfg)
            if shares <= 0:
                continue
            cost = exec_price * shares
            if cost > account.current_value:
                shares = int(account.current_value / exec_price)
            if shares <= 0:
                continue
            position = Trade(
                entry_date=str(next_date.date()),
                entry_price=exec_price,
                shares=shares,
                stop_price=stop,
                target_price=signal.target_price,
            )
            peak_price_in_trade = exec_price

        elif signal.signal == Signal.SELL and position is not None:
            if i + 1 >= len(rows):
                continue
            next_date, next_row = rows[i + 1]
            exec_price = next_row["Open"] * (1 - cfg.slippage_pct)
            position.exit_date = str(next_date.date())
            position.exit_price = exec_price
            position.exit_reason = "signal"
            position.pnl = (exec_price - position.entry_price) * position.shares
            trades.append(position)
            account.update(account.current_value + position.pnl)
            position = None
            peak_price_in_trade = 0.0

    # Force-close any open position at end
    if position is not None and rows:
        last_date, last_row = rows[-1]
        exec_price = last_row["Close"]
        position.exit_date = str(last_date.date())
        position.exit_price = exec_price
        position.exit_reason = "end-of-data"
        position.pnl = (exec_price - position.entry_price) * position.shares
        trades.append(position)
        account.update(account.current_value + position.pnl)

    equity_series = pd.Series(equity)

    return BacktestResult(
        trades=trades,
        equity_curve=equity_series,
        final_value=account.current_value,
        initial_value=initial_capital,
    )

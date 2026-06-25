"""
Multi-Asset Portfolio Backtest Engine.

Simulates rotation strategies that hold one asset at a time and switch
monthly between a fixed universe of symbols (e.g. SPY, EFA, AGG or a
basket of individual large-cap stocks).

Design differences from the single-asset engine (engine.py):
  - No stop-losses or ATR sizing — rotation strategies don't use them.
  - Fills on the next trading day's open after the signal (same as engine.py).
  - Tracks portfolio value as: cash if out of market, or holdings × price.
  - One switch per month maximum (signal is monthly).
  - Returns the same BacktestResult type so charts can reuse existing code.

Usage:
    from src.backtest.multi_asset_engine import run_multi_asset_backtest
    result = run_multi_asset_backtest(price_dict, strategy, initial_capital=10_000)
"""

from dataclasses import dataclass, field

import pandas as pd

from src.backtest.engine import BacktestResult, Trade


class MultiAssetStrategy:
    """
    Base class for multi-asset rotation strategies.

    Subclasses implement select_holding() which returns the symbol to hold
    at month-end, or None to stay in cash.
    """

    def select_holding(
        self,
        date: pd.Timestamp,
        closes: dict[str, float],
        close_252d: dict[str, float | None],
    ) -> str | None:
        """
        Called once at the end of each month.

        Args:
            date:       Current bar date.
            closes:     {symbol: today's close} for all symbols.
            close_252d: {symbol: close 252 bars ago} (None if not enough history).

        Returns:
            Symbol to hold, or None to go to cash.
        """
        raise NotImplementedError


def run_multi_asset_backtest(
    price_dict: dict[str, pd.DataFrame],
    strategy: MultiAssetStrategy,
    initial_capital: float = 10_000.0,
) -> BacktestResult:
    """
    Simulate a monthly-rotation strategy across multiple assets.

    Args:
        price_dict:       {symbol: DataFrame with at least a 'Close' column}.
                          All DataFrames must share the same DatetimeIndex.
        strategy:         A MultiAssetStrategy subclass.
        initial_capital:  Starting portfolio value.

    Returns:
        BacktestResult with equity_curve, trades, and summary statistics.
    """
    # ── Build a merged Close-price DataFrame ─────────────────────────────────
    closes = pd.DataFrame({sym: df["Close"] for sym, df in price_dict.items()})
    opens  = pd.DataFrame({sym: df["Open"]  for sym, df in price_dict.items()})
    closes = closes.sort_index().ffill()
    opens  = opens.sort_index().ffill()

    # 252-bar lookback for momentum signals
    close_252d = closes.shift(252)

    dates = closes.index
    n     = len(dates)

    capital        = float(initial_capital)
    holding:  str | None = None   # currently held symbol
    shares:   float      = 0.0    # units held
    entry_px: float      = 0.0
    entry_dt: pd.Timestamp | None = None

    equity:         list[float]    = []
    trades:         list[Trade]    = []
    prev_month:     int            = -1
    pending_switch: str | None     = None   # symbol to buy on next open
    pending_exit:   bool           = False  # sell on next open

    for i, date in enumerate(dates):
        row_closes  = closes.iloc[i]
        row_opens   = opens.iloc[i]
        row_252d    = close_252d.iloc[i]

        # ── Fill pending exit (sell at today's open) ─────────────────────────
        if pending_exit and holding is not None:
            fill_px = row_opens.get(holding, row_closes.get(holding, entry_px))
            pnl     = (fill_px - entry_px) * shares
            trades.append(Trade(
                entry_date  = str(entry_dt.date()) if entry_dt else "?",
                entry_price = entry_px,
                shares      = int(shares),
                stop_price  = 0.0,
                target_price= None,
                exit_date   = str(date.date()),
                exit_price  = fill_px,
                exit_reason = f"switch from {holding}",
                pnl         = pnl,
            ))
            capital  = shares * fill_px
            holding  = None
            shares   = 0.0
            pending_exit = False

        # ── Fill pending buy (enter new holding at today's open) ─────────────
        if pending_switch is not None and holding is None:
            sym     = pending_switch
            px      = row_opens.get(sym, row_closes.get(sym))
            if px and px > 0:
                shares    = capital / px
                entry_px  = px
                entry_dt  = date
                holding   = sym
            pending_switch = None

        # ── Mark-to-market ────────────────────────────────────────────────────
        if holding is not None and holding in row_closes:
            portfolio_value = shares * row_closes[holding]
        else:
            portfolio_value = capital

        equity.append(portfolio_value)

        # ── Monthly signal ────────────────────────────────────────────────────
        month = date.month
        if month != prev_month:
            prev_month = month

            closes_today  = row_closes.to_dict()
            closes_252d_d = {
                sym: (row_252d[sym] if sym in row_252d and not pd.isna(row_252d[sym]) else None)
                for sym in closes_today
            }

            new_holding = strategy.select_holding(date, closes_today, closes_252d_d)

            if new_holding != holding:
                # Schedule: sell current (if any), buy new (if any)
                if holding is not None:
                    # Update capital to current market value before switching
                    if holding in row_closes:
                        capital = shares * row_closes[holding]
                    pending_exit = True
                if new_holding is not None:
                    pending_switch = new_holding
                elif holding is not None:
                    # Going to cash — no pending_switch needed
                    pass

    # ── Close any open position at end of data ────────────────────────────────
    if holding is not None and len(dates) > 0:
        last_close = closes.iloc[-1].get(holding, entry_px)
        pnl = (last_close - entry_px) * shares
        trades.append(Trade(
            entry_date   = str(entry_dt.date()) if entry_dt else "?",
            entry_price  = entry_px,
            shares       = int(shares),
            stop_price   = 0.0,
            target_price = None,
            exit_date    = str(dates[-1].date()),
            exit_price   = last_close,
            exit_reason  = "end of data",
            pnl          = pnl,
        ))
        equity[-1] = shares * last_close

    equity_series = pd.Series(equity, index=dates, dtype=float)

    result = BacktestResult(
        trades        = trades,
        equity_curve  = equity_series,
        final_value   = float(equity_series.iloc[-1]) if len(equity_series) else initial_capital,
        initial_value = initial_capital,
    )
    return result

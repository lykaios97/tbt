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

多资产投资组合回测引擎。

模拟每次持有一种资产、并在固定标的池（如 SPY、EFA、AGG 或一篮子
大盘个股）中按月切换的轮动策略。

与单资产引擎（engine.py）的设计差异：
  - 无止损或 ATR 头寸管理——轮动策略不使用它们。
  - 在信号发出后的下一个交易日开盘价成交（与 engine.py 相同）。
  - 投资组合价值追踪：不持仓时为现金，持仓时为持仓量 × 价格。
  - 每月最多切换一次（信号为月度）。
  - 返回相同的 BacktestResult 类型，以便图表复用现有代码。

用法：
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

    多资产轮动策略的基类。

    子类实现 select_holding()，返回月末应持有的标的代码，
    或返回 None 以保持现金状态。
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

        每月末调用一次。

        参数：
            date:       当前 K 线日期。
            closes:     {symbol: 今日收盘价}，覆盖所有标的。
            close_252d: {symbol: 252 根 K 线前的收盘价}（历史数据不足时为 None）。

        返回：
            应持有的标的代码，或返回 None 以转为现金。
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

    模拟跨多种资产的月度轮动策略。

    参数：
        price_dict:       {symbol: 至少包含 'Close' 列的 DataFrame}。
                          所有 DataFrame 必须共享相同的 DatetimeIndex。
        strategy:         MultiAssetStrategy 的子类实例。
        initial_capital:  初始投资组合资金。

    返回：
        包含 equity_curve、trades 和汇总统计数据的 BacktestResult。
    """
    # ── Build a merged Close-price DataFrame ─────────────────────────────────
    # 构建合并的收盘价 DataFrame
    closes = pd.DataFrame({sym: df["Close"] for sym, df in price_dict.items()})
    opens  = pd.DataFrame({sym: df["Open"]  for sym, df in price_dict.items()})
    closes = closes.sort_index().ffill()
    opens  = opens.sort_index().ffill()

    # 252-bar lookback for momentum signals
    # 用于动量信号的 252 根 K 线回看
    close_252d = closes.shift(252)

    dates = closes.index
    n     = len(dates)

    capital        = float(initial_capital)
    holding:  str | None = None   # currently held symbol
                                  # 当前持有的标的
    shares:   float      = 0.0    # units held
                                  # 持有的单位数
    entry_px: float      = 0.0
    entry_dt: pd.Timestamp | None = None

    equity:         list[float]    = []
    trades:         list[Trade]    = []
    prev_month:     int            = -1
    pending_switch: str | None     = None   # symbol to buy on next open
                                            # 下一个开盘价时买入的标的
    pending_exit:   bool           = False  # sell on next open
                                            # 在下一个开盘价时卖出

    for i, date in enumerate(dates):
        row_closes  = closes.iloc[i]
        row_opens   = opens.iloc[i]
        row_252d    = close_252d.iloc[i]

        # ── Fill pending exit (sell at today's open) ─────────────────────────
        # 执行待处理的卖出（以今日开盘价成交）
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
        # 执行待处理的买入（以今日开盘价建立新持仓）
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
        # 按市值计价
        if holding is not None and holding in row_closes:
            portfolio_value = shares * row_closes[holding]
        else:
            portfolio_value = capital

        equity.append(portfolio_value)

        # ── Monthly signal ────────────────────────────────────────────────────
        # 月度信号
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
                    # 切换前将资金更新为当前市值
                    if holding in row_closes:
                        capital = shares * row_closes[holding]
                    pending_exit = True
                if new_holding is not None:
                    pending_switch = new_holding
                elif holding is not None:
                    # Going to cash — no pending_switch needed
                    # 转为现金——无需 pending_switch
                    pass

    # ── Close any open position at end of data ────────────────────────────────
    # 在数据结束时平掉所有未平仓位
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

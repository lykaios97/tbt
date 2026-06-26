"""
Simple event-driven backtesting engine.
简单的事件驱动回测引擎。

Simulates trading one bar at a time on daily data.
在日线数据上逐根K线模拟交易。
Handles: position opening/closing, stop-losses, trailing stops, slippage.
处理内容：开仓/平仓、止损、移动止损、滑点。

Key design:
核心设计原则：
  - Tracks cash and position value SEPARATELY to avoid double-counting gains.
  - 分别跟踪现金和持仓市值，避免重复计算收益。
  - Uses next-bar open for fills to prevent look-ahead bias.
  - 使用下一根K线的开盘价成交，防止未来数据偏差。
  - Stop-loss is tested against the bar's Low (worst-case intraday fill).
  - 以当根K线的最低价检验止损（盘中最不利成交情形）。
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
    def annualised_return(self) -> float:
        n_days = len(self.equity_curve)
        if n_days < 2:
            return 0.0
        return (1 + self.total_return) ** (252 / n_days) - 1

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
        return (daily_returns.mean() / daily_returns.std()) * (252 ** 0.5)

    @property
    def calmar_ratio(self) -> float:
        """Annualised return / max drawdown. Higher = better risk-adjusted return.
        年化收益率 / 最大回撤。数值越高代表风险调整后收益越好。"""
        if self.max_drawdown == 0:
            return float("inf")
        return self.annualised_return / self.max_drawdown

    @property
    def max_consecutive_losses(self) -> int:
        """Longest losing streak — key loss metric.
        最长连续亏损笔数——核心亏损指标。"""
        max_streak = streak = 0
        for t in self.trades:
            if t.pnl <= 0:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 0
        return max_streak

    @property
    def worst_trade_pct(self) -> float:
        """Worst single trade as a % loss.
        单笔最大亏损百分比。"""
        if not self.trades:
            return 0.0
        return min(t.pnl_pct for t in self.trades)

    @property
    def avg_loss(self) -> float:
        """Average dollar loss per losing trade.
        每笔亏损交易的平均亏损金额（美元）。"""
        losses = [t.pnl for t in self.trades if t.pnl < 0]
        return sum(losses) / len(losses) if losses else 0.0

    @property
    def avg_win(self) -> float:
        wins = [t.pnl for t in self.trades if t.pnl > 0]
        return sum(wins) / len(wins) if wins else 0.0

    @property
    def recovery_days(self) -> int:
        """Longest number of consecutive days spent below a previous equity peak.
        账户净值持续处于历史峰值以下的最长连续天数。"""
        if self.equity_curve.empty:
            return 0
        peak = self.equity_curve.cummax()
        underwater = self.equity_curve < peak
        max_streak = streak = 0
        for u in underwater:
            if u:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 0
        return max_streak

    @property
    def time_in_market_pct(self) -> float:
        """Fraction of bars we held a position (vs sitting in cash).
        持有仓位的时间占总交易时间的比例（相对于空仓状态）。"""
        if not self.trades or self.equity_curve.empty:
            return 0.0
        n_total = len(self.equity_curve)
        n_in = sum(
            max(0, (pd.Timestamp(t.exit_date) - pd.Timestamp(t.entry_date)).days)
            for t in self.trades if t.exit_date
        )
        return min(1.0, n_in / n_total)

    def summary(self) -> str:
        lines = [
            "=" * 50,
            f"Trades:             {len(self.trades)}",
            f"Win rate:           {self.win_rate:.1%}",
            f"--- Loss metrics (primary) ---",
            f"Max drawdown:       {self.max_drawdown:.2%}",
            f"Worst trade:        {self.worst_trade_pct:.2%}",
            f"Max losing streak:  {self.max_consecutive_losses}",
            f"Avg loss per trade: ${self.avg_loss:,.2f}",
            f"Longest underwater: {self.recovery_days} days",
            f"--- Return metrics (secondary) ---",
            f"Total return:       {self.total_return:.2%}",
            f"Annualised return:  {self.annualised_return:.2%}",
            f"Sharpe ratio:       {self.sharpe_ratio:.2f}",
            f"Calmar ratio:       {self.calmar_ratio:.2f}",
            f"Final value:        ${self.final_value:,.2f}",
            "=" * 50,
        ]
        return "\n".join(lines)


def run_backtest(
    df: pd.DataFrame,
    strategy: BaseStrategy,
    initial_capital: float = 10_000.0,
    config: RiskConfig = None,
    trailing_stop_trigger_pct: float = 0.03,
    trailing_stop_pct: float = 0.015,
) -> BacktestResult:
    """
    Run strategy on df and return a BacktestResult.
    在df上运行策略并返回回测结果对象。

    df must already contain all indicator columns (use add_all_indicators).
    df必须已包含所有指标列（使用add_all_indicators生成）。
    """
    cfg = config or RiskConfig()

    # Track cash and position separately to avoid mark-to-market double-counting
    # 分别跟踪现金和持仓，避免按市值计算时重复计算
    cash = initial_capital
    position: Optional[Trade] = None
    peak_price_in_trade: float = 0.0

    equity: dict = {}
    trades: list[Trade] = []

    rows = list(df.iterrows())

    for i, (date, row) in enumerate(rows):
        close = row["Close"]
        low = row["Low"]

        # --- Mark-to-market ---
        # --- 按市值计算当前持仓价值 ---
        position_value = (close * position.shares) if position is not None else 0.0
        account_value = cash + position_value

        # --- Stop-loss and trailing-stop checks (before signal) ---
        # --- 在处理信号前检查止损和移动止损条件 ---
        if position is not None:
            if close > peak_price_in_trade:
                peak_price_in_trade = close

            trailing_stop = None
            if peak_price_in_trade > position.entry_price * (1 + trailing_stop_trigger_pct):
                trailing_stop = peak_price_in_trade * (1 - trailing_stop_pct)

            effective_stop = position.stop_price  # may be None for allocation-based strategies
            # 对于按比例分配的策略，此值可能为None
            if trailing_stop and (effective_stop is None or trailing_stop > effective_stop):
                effective_stop = trailing_stop

            if effective_stop is not None and low <= effective_stop:
                exit_price = effective_stop * (1 - cfg.slippage_pct)
                pnl = (exit_price - position.entry_price) * position.shares
                cash += exit_price * position.shares
                position.exit_date = str(date.date())
                position.exit_price = exit_price
                is_trailing = trailing_stop is not None and (
                    position.stop_price is None or trailing_stop > position.stop_price
                )
                position.exit_reason = "trailing-stop" if is_trailing else "stop-loss"
                position.pnl = pnl
                trades.append(position)
                position = None
                peak_price_in_trade = 0.0
                account_value = cash

        # Record equity AFTER stops
        # 在处理止损后记录账户净值
        equity[date] = cash + (close * position.shares if position else 0)

        # --- Circuit breakers ---
        # --- 熔断机制检查 ---
        drawdown = (max(equity.values()) - equity[date]) / max(equity.values()) if equity else 0.0
        if drawdown >= cfg.max_drawdown:
            continue

        # --- Strategy signal ---
        # --- 获取策略信号 ---
        signal = strategy.generate_signal(row, position is not None)

        # --- Execute on next bar's open ---
        # --- 在下一根K线开盘价执行交易 ---
        if signal.signal == Signal.BUY and position is None:
            if i + 1 >= len(rows):
                continue
            next_date, next_row = rows[i + 1]
            exec_price = next_row["Open"] * (1 + cfg.slippage_pct)

            atr = row.get("ATR", exec_price * 0.01)
            if pd.isna(atr):
                atr = exec_price * 0.01

            if signal.allocation_pct is not None:
                # Allocation-based sizing: invest a fixed fraction of account
                # 按比例分配仓位：将账户资金的固定比例投入
                shares = int(cash * signal.allocation_pct / exec_price)
                stop = signal.stop_price  # may be None — strategy relies on SELL signal
                # 可能为None——策略依靠卖出信号来平仓
            else:
                stop = signal.stop_price if signal.stop_price else stop_from_atr(exec_price, atr, cfg)
                shares = position_size(cash, exec_price, stop, cfg)
                if shares <= 0:
                    continue
                cost = exec_price * shares
                if cost > cash:
                    shares = int(cash / exec_price)

            if shares <= 0:
                continue

            cash -= exec_price * shares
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
            pnl = (exec_price - position.entry_price) * position.shares
            cash += exec_price * position.shares
            position.exit_date = str(next_date.date())
            position.exit_price = exec_price
            position.exit_reason = "signal"
            position.pnl = pnl
            trades.append(position)
            position = None
            peak_price_in_trade = 0.0

    # Force-close open position at end of data
    # 在数据结束时强制平掉所有未平仓位
    if position is not None and rows:
        last_date, last_row = rows[-1]
        exec_price = last_row["Close"]
        pnl = (exec_price - position.entry_price) * position.shares
        cash += exec_price * position.shares
        position.exit_date = str(last_date.date())
        position.exit_price = exec_price
        position.exit_reason = "end-of-data"
        position.pnl = pnl
        trades.append(position)
        position = None

    final_value = cash
    equity_series = pd.Series(equity)

    return BacktestResult(
        trades=trades,
        equity_curve=equity_series,
        final_value=final_value,
        initial_value=initial_capital,
    )

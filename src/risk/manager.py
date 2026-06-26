"""
Risk management: position sizing, stop-loss calculation, and circuit breakers.
风险管理：仓位规模计算、止损设置和熔断机制。

The 1% rule: never risk more than 1% of account on a single trade.
1%法则：单笔交易的风险永远不超过账户总值的1%。
This is the single most important module in the project.
这是整个项目中最重要的模块。
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RiskConfig:
    risk_per_trade: float = 0.01      # 1% of account per trade
                                       # 每笔交易占账户资金的1%
    atr_stop_multiplier: float = 2.0  # stop = entry - 2×ATR
                                       # 止损 = 入场价 - 2×ATR
    min_reward_risk: float = 2.0      # only take trades with R/R ≥ 2
                                       # 只接受盈亏比 ≥ 2 的交易
    max_drawdown: float = 0.10        # halt trading if down 10% from peak
                                       # 若从峰值回撤超过10%则暂停交易
    daily_loss_limit: float = 0.02    # halt today if down 2% today
                                       # 当日亏损超过2%则停止当天交易
    max_open_positions: int = 1       # SPY-only: one position at a time
                                       # 仅限SPY：同一时间只持有一个仓位
    slippage_pct: float = 0.0002      # 0.02% per trade (round-trip)
                                       # 每笔交易滑点为0.02%（含往返）


def position_size(
    account_value: float,
    entry_price: float,
    stop_price: float,
    config: RiskConfig = None,
) -> int:
    """
    Calculate how many shares to buy so a stop-out loses at most risk_per_trade × account.
    计算买入股数，使得触发止损时的最大亏损不超过 risk_per_trade × 账户总值。

    Returns number of whole shares (rounds down for safety).
    返回整数股数（为安全起见向下取整）。
    Returns 0 if stop_price >= entry_price (invalid setup).
    若止损价 >= 入场价（无效设置），则返回0。
    """
    cfg = config or RiskConfig()
    risk_per_share = entry_price - stop_price
    if risk_per_share <= 0:
        return 0
    max_loss = account_value * cfg.risk_per_trade
    shares = int(max_loss / risk_per_share)
    return shares


def stop_from_atr(entry_price: float, atr: float, config: RiskConfig = None) -> float:
    """Set stop-loss at entry_price - multiplier × ATR.
    将止损设置在 入场价 - 倍数 × ATR 的位置。"""
    cfg = config or RiskConfig()
    return entry_price - cfg.atr_stop_multiplier * atr


def reward_risk_ok(entry: float, stop: float, target: float, config: RiskConfig = None) -> bool:
    """Return True if the trade's R/R ratio meets the minimum threshold.
    若该笔交易的盈亏比达到最低要求则返回True。"""
    cfg = config or RiskConfig()
    risk = entry - stop
    reward = target - entry
    if risk <= 0:
        return False
    return (reward / risk) >= cfg.min_reward_risk


@dataclass
class AccountState:
    """Tracks running account state for circuit breakers.
    跟踪账户实时状态，用于触发熔断机制。"""
    initial_value: float
    current_value: float = 0.0
    peak_value: float = 0.0
    daily_start_value: float = 0.0
    config: RiskConfig = field(default_factory=RiskConfig)

    def __post_init__(self):
        self.current_value = self.initial_value
        self.peak_value = self.initial_value
        self.daily_start_value = self.initial_value

    def update(self, new_value: float):
        self.current_value = new_value
        if new_value > self.peak_value:
            self.peak_value = new_value

    def drawdown(self) -> float:
        """Current drawdown from peak (0.10 = 10%).
        当前相对峰值的回撤幅度（0.10 = 10%）。"""
        return (self.peak_value - self.current_value) / self.peak_value

    def daily_pnl_pct(self) -> float:
        """Today's P&L as fraction of day-start value.
        今日盈亏占当日开始账户价值的比例。"""
        return (self.current_value - self.daily_start_value) / self.daily_start_value

    def max_drawdown_hit(self) -> bool:
        return self.drawdown() >= self.config.max_drawdown

    def daily_loss_limit_hit(self) -> bool:
        return self.daily_pnl_pct() <= -self.config.daily_loss_limit

    def can_trade(self) -> tuple[bool, str]:
        """Returns (True, '') if safe to trade, else (False, reason).
        若可以安全交易则返回 (True, '')，否则返回 (False, 原因说明)。"""
        if self.max_drawdown_hit():
            return False, f"Max drawdown hit ({self.drawdown():.1%}). Stop trading and review strategy."
        if self.daily_loss_limit_hit():
            return False, f"Daily loss limit hit ({self.daily_pnl_pct():.1%}). No more trades today."
        return True, ""

    def new_day(self):
        """Call at the start of each trading day.
        在每个交易日开始时调用此方法。"""
        self.daily_start_value = self.current_value

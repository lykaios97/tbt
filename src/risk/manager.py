"""
Risk management: position sizing, stop-loss calculation, and circuit breakers.

The 1% rule: never risk more than 1% of account on a single trade.
This is the single most important module in the project.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RiskConfig:
    risk_per_trade: float = 0.01      # 1% of account per trade
    atr_stop_multiplier: float = 2.0  # stop = entry - 2×ATR
    min_reward_risk: float = 2.0      # only take trades with R/R ≥ 2
    max_drawdown: float = 0.10        # halt trading if down 10% from peak
    daily_loss_limit: float = 0.02    # halt today if down 2% today
    max_open_positions: int = 1       # SPY-only: one position at a time
    slippage_pct: float = 0.0002      # 0.02% per trade (round-trip)


def position_size(
    account_value: float,
    entry_price: float,
    stop_price: float,
    config: RiskConfig = None,
) -> int:
    """
    Calculate how many shares to buy so a stop-out loses at most risk_per_trade × account.

    Returns number of whole shares (rounds down for safety).
    Returns 0 if stop_price >= entry_price (invalid setup).
    """
    cfg = config or RiskConfig()
    risk_per_share = entry_price - stop_price
    if risk_per_share <= 0:
        return 0
    max_loss = account_value * cfg.risk_per_trade
    shares = int(max_loss / risk_per_share)
    return shares


def stop_from_atr(entry_price: float, atr: float, config: RiskConfig = None) -> float:
    """Set stop-loss at entry_price - multiplier × ATR."""
    cfg = config or RiskConfig()
    return entry_price - cfg.atr_stop_multiplier * atr


def reward_risk_ok(entry: float, stop: float, target: float, config: RiskConfig = None) -> bool:
    """Return True if the trade's R/R ratio meets the minimum threshold."""
    cfg = config or RiskConfig()
    risk = entry - stop
    reward = target - entry
    if risk <= 0:
        return False
    return (reward / risk) >= cfg.min_reward_risk


@dataclass
class AccountState:
    """Tracks running account state for circuit breakers."""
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
        """Current drawdown from peak (0.10 = 10%)."""
        return (self.peak_value - self.current_value) / self.peak_value

    def daily_pnl_pct(self) -> float:
        """Today's P&L as fraction of day-start value."""
        return (self.current_value - self.daily_start_value) / self.daily_start_value

    def max_drawdown_hit(self) -> bool:
        return self.drawdown() >= self.config.max_drawdown

    def daily_loss_limit_hit(self) -> bool:
        return self.daily_pnl_pct() <= -self.config.daily_loss_limit

    def can_trade(self) -> tuple[bool, str]:
        """Returns (True, '') if safe to trade, else (False, reason)."""
        if self.max_drawdown_hit():
            return False, f"Max drawdown hit ({self.drawdown():.1%}). Stop trading and review strategy."
        if self.daily_loss_limit_hit():
            return False, f"Daily loss limit hit ({self.daily_pnl_pct():.1%}). No more trades today."
        return True, ""

    def new_day(self):
        """Call at the start of each trading day."""
        self.daily_start_value = self.current_value

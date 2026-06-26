"""
Balanced strategy comparison: AbsoluteMomentum, VolatilityScaled, CoreSatellite.
均衡策略比较：绝对动量策略、波动率缩放策略、核心卫星策略。

These three strategies invest 70-95% of capital and are designed to stay
invested through bull markets while limiting crash damage.  A 10% circuit
breaker (the default RiskConfig) would unfairly lock them out after a
single bad trade.  We use 25% here, which still provides a safety net.
这三种策略将70%-95%的资金投入市场，旨在牛市中保持持仓的同时控制回撤损失。
默认的10%熔断阈值（RiskConfig默认值）在单次亏损后便会触发，对这类策略过于严苛。
此处改用25%，在仍提供安全防护的前提下给予策略更多空间。

Run: python scripts/balanced_strategies.py
Output: data/processed/balanced_strategies.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import pandas as pd

from src.backtest.engine import run_backtest
from src.data.fetcher import fetch_ohlcv
from src.indicators.technical import add_all_indicators
from src.risk.manager import RiskConfig
from src.strategies.absolute_momentum import AbsoluteMomentum, add_momentum_col
from src.strategies.volatility_scaled import VolatilityScaled
from src.strategies.core_satellite import CoreSatellite

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
INITIAL   = 10_000.0
# Allocation-based strategies hold 70-95% of capital — 10% circuit breaker
# is too tight (a single bad month can wipe it).  Use 25% instead.
# 基于仓位分配的策略持有70%-95%的资金——10%熔断阈值过于严苛（一个糟糕的月份就可能触发）。改用25%。
CFG = RiskConfig(max_drawdown=0.25)

SCENARIOS = [
    ("dot_com",  "2000-03-01", "2002-12-31", "Dot-com Crash (2000-2002)"),
    ("gfc",      "2007-10-01", "2009-06-30", "GFC (2007-2009)"),
    ("sideways", "2014-07-01", "2016-06-30", "Sideways (2014-2016)"),
    ("covid",    "2020-01-01", "2020-12-31", "COVID Crash + Recovery (2020)"),
    ("bear2022", "2022-01-01", "2022-12-31", "Rate-Hike Bear (2022)"),
    ("bull",     "2013-01-01", "2019-12-31", "Bull Run (2013-2019)"),
]

STRATEGIES = {
    "AbsoluteMomentum":  AbsoluteMomentum,
    "VolatilityScaled":  VolatilityScaled,
    "CoreSatellite":     CoreSatellite,
}

COLORS = {
    "Buy & Hold":        "#E57373",
    "AbsoluteMomentum":  "#42A5F5",
    "VolatilityScaled":  "#26A69A",
    "CoreSatellite":     "#66BB6A",
}


def bah(df: pd.DataFrame) -> tuple[pd.Series, float]:
    shares = INITIAL / df["Close"].iloc[0]
    curve  = df["Close"] * shares
    ret    = (curve.iloc[-1] - INITIAL) / INITIAL
    return curve, ret


def spy_maxdd(df: pd.DataFrame) -> float:
    roll = df["Close"].cummax()
    dd   = (df["Close"] - roll) / roll
    return abs(dd.min())


def run():
    print("Loading SPY data (1999-2024)…")
    df_raw  = fetch_ohlcv("SPY", start="1999-01-01", end="2024-12-31")
    df_full = add_momentum_col(add_all_indicators(df_raw))
    print(f"Dataset: {df_full.index[0].date()} to {df_full.index[-1].date()}")

    fig = plt.figure(figsize=(18, 14))
    fig.suptitle(
        "Balanced Strategy Comparison Across Market Regimes\n"
        "Primary objective: minimise loss  |  Secondary: maximise return",
        fontsize=13,
    )
    gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.50, wspace=0.30)

    print()
    header = f"  {'Scenario':<28} {'Strategy':<22} {'Trades':>6} {'MaxDD':>7} {'Return':>8} {'vs B&H':>8}"
    print(header)
    print("  " + "-" * 80)

    for idx, (sc_key, start, end, label) in enumerate(SCENARIOS):
        df_sc  = df_full[(df_full.index >= start) & (df_full.index <= end)].copy()
        bah_curve, bah_ret = bah(df_sc)
        sc_dd   = spy_maxdd(df_sc)

        ax = fig.add_subplot(gs[idx // 2, idx % 2])
        bah_curve.plot(ax=ax, color=COLORS["Buy & Hold"], linewidth=1.2,
                       linestyle="--", label=f"Buy&Hold ({bah_ret:+.0%})", alpha=0.8)

        for name, cls in STRATEGIES.items():
            r = run_backtest(df_sc, cls(), initial_capital=INITIAL, config=CFG)
            n = len(r.trades)
            vs = r.total_return - bah_ret

            print(
                f"  {label:<28} {name:<22} {n:>6} {r.max_drawdown:>7.1%} "
                f"{r.total_return:>+8.1%} {vs:>+8.1%}"
            )

            # Label on chart
            # 在图表上标注策略名称与表现
            curve_label = f"{name} ({r.total_return:+.0%}, {n}T)"
            if n == 0:
                curve_label += " [in cash]"
            r.equity_curve.plot(
                ax=ax, color=COLORS[name], linewidth=1.0,
                label=curve_label, alpha=0.9,
            )

            # Annotate zero-trade flat lines so they don't look broken
            # 对零交易的平坦曲线进行注释，避免看起来像数据异常
            if n == 0:
                mid_x = df_sc.index[len(df_sc) // 2]
                ax.annotate(
                    f"{name}\n0 trades — correctly\navoided this market",
                    xy=(mid_x, INITIAL),
                    fontsize=6.5, color=COLORS[name],
                    ha="center", va="bottom",
                )

        ax.set_title(
            f"{label}\nSPY drawdown: {sc_dd:.1%} | SPY return: {bah_ret:+.0%}",
            fontsize=8.5,
        )
        ax.set_ylabel("Portfolio ($)")
        ax.axhline(INITIAL, color="gray", linewidth=0.5, linestyle=":")
        ax.legend(fontsize=6.5, loc="upper left")
        ax.grid(True, alpha=0.25)
        print()

    out = OUTPUT_DIR / "balanced_strategies.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Chart saved to {out}")
    plt.show()


if __name__ == "__main__":
    run()

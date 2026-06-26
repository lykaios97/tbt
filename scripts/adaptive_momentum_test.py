"""
Adaptive Momentum strategy — cross-scenario comparison.
自适应动量策略——跨情景比较。

Compares AdaptiveMomentum against RegimeSwitcher, VolatilityScaled, and
Buy & Hold across all six historical test scenarios.
将AdaptiveMomentum与RegimeSwitcher、VolatilityScaled以及买入并持有策略
在全部六个历史测试情景中进行比较。

Shows:
  - In/out timeline strip below each equity curve
  - Layer that triggered each exit (vol crisis / EMA200 / momentum)
  - Console table of returns, drawdowns, and trade counts

展示：
  - 每条权益曲线下方的持仓/空仓时间轴色带
  - 触发每次出场的条件层（波动危机 / EMA200 / 动量）
  - 包含收益率、回撤及交易次数的控制台表格

Run: python scripts/adaptive_momentum_test.py
Output: data/processed/adaptive_momentum.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

from src.backtest.engine import run_backtest
from src.data.fetcher import fetch_ohlcv
from src.indicators.technical import add_all_indicators
from src.risk.manager import RiskConfig
from src.strategies.absolute_momentum import add_momentum_col
from src.strategies.adaptive_momentum import AdaptiveMomentum
from src.strategies.regime_switcher import RegimeSwitcher
from src.strategies.volatility_scaled import VolatilityScaled

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INITIAL  = 10_000.0
CFG      = RiskConfig(max_drawdown=0.25)

SCENARIOS = [
    ("dot_com",  "2000-03-01", "2002-12-31", "Dot-com Crash (2000-2002)"),
    ("gfc",      "2007-10-01", "2009-06-30", "GFC (2007-2009)"),
    ("sideways", "2014-07-01", "2016-06-30", "Sideways (2014-2016)"),
    ("covid",    "2020-01-01", "2020-12-31", "COVID Crash + Recovery (2020)"),
    ("bear2022", "2022-01-01", "2022-12-31", "Rate-Hike Bear (2022)"),
    ("bull",     "2013-01-01", "2019-12-31", "Bull Run (2013-2019)"),
]

IN_COLOR  = "#66BB6A"   # green  — strategy in market
# 绿色——策略持仓中
OUT_COLOR = "#EF5350"   # red    — strategy in cash
# 红色——策略空仓中


# ── Helpers ───────────────────────────────────────────────────────────────────

def bah(df: pd.DataFrame) -> tuple[pd.Series, float]:
    shares = INITIAL / df["Close"].iloc[0]
    curve  = df["Close"] * shares
    return curve, (curve.iloc[-1] - INITIAL) / INITIAL


def position_series(result) -> pd.Series:
    """Return a boolean series: True when strategy held a position.

    返回布尔类型Series：策略持仓时为True。
    """
    if not result.trades:
        return pd.Series(False, index=result.equity_curve.index)
    mask = pd.Series(False, index=result.equity_curve.index)
    for t in result.trades:
        if t.exit_date:
            mask[t.entry_date:t.exit_date] = True
        else:
            mask[t.entry_date:] = True
    return mask


# ── Main ──────────────────────────────────────────────────────────────────────

def run():
    print("Loading SPY data (1999-2024)…")
    df_raw  = fetch_ohlcv("SPY", start="1999-01-01", end="2024-12-31")
    df_full = add_momentum_col(add_all_indicators(df_raw))
    print(f"Dataset: {df_full.index[0].date()} to {df_full.index[-1].date()}\n")

    fig = plt.figure(figsize=(20, 16))
    fig.suptitle(
        "Adaptive Momentum vs RegimeSwitcher vs VolatilityScaled vs Buy & Hold\n"
        "Green strip = in market   |   Red strip = in cash",
        fontsize=12,
    )
    gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.60, wspace=0.30)

    header = f"  {'Scenario':<28} {'Strategy':<20} {'Return':>8} {'MaxDD':>7} {'Trades':>7}"
    print(header)
    print("  " + "-" * 74)

    for idx, (sc_key, start, end, label) in enumerate(SCENARIOS):
        df_sc = df_full[(df_full.index >= start) & (df_full.index <= end)].copy()

        bah_curve, bah_ret = bah(df_sc)

        am  = run_backtest(df_sc, AdaptiveMomentum(), initial_capital=INITIAL, config=CFG)
        rs  = run_backtest(df_sc, RegimeSwitcher(),   initial_capital=INITIAL, config=CFG)
        vs  = run_backtest(df_sc, VolatilityScaled(), initial_capital=INITIAL, config=CFG)

        def row(name, r):
            vs_bah = r.total_return - bah_ret
            return (f"  {'':<28} {name:<20} {r.total_return:>+7.1%}  "
                    f"{r.max_drawdown:>6.1%}  {len(r.trades):>6}  {vs_bah:>+7.1%}")

        print(f"  {label:<28}")
        print(f"  {'':28} {'Strategy':<20} {'Return':>8} {'MaxDD':>7} {'Trades':>7} {'vs B&H':>8}")
        print(f"  {'':28} {'AdaptiveMomentum':<20} {am.total_return:>+7.1%}  {am.max_drawdown:>6.1%}  {len(am.trades):>6}  {am.total_return - bah_ret:>+7.1%}  << NEW")
        print(f"  {'':28} {'RegimeSwitcher':<20} {rs.total_return:>+7.1%}  {rs.max_drawdown:>6.1%}  {len(rs.trades):>6}  {rs.total_return - bah_ret:>+7.1%}")
        print(f"  {'':28} {'VolatilityScaled':<20} {vs.total_return:>+7.1%}  {vs.max_drawdown:>6.1%}  {len(vs.trades):>6}  {vs.total_return - bah_ret:>+7.1%}")
        print(f"  {'':28} {'Buy & Hold':<20} {bah_ret:>+7.1%}  {'—':>6}  {'—':>6}  {'0.0%':>7}")
        print()

        # ── Plot ─────────────────────────────────────────────────────────────
        ax = fig.add_subplot(gs[idx // 2, idx % 2])

        # In/out strip for AdaptiveMomentum
        # 为AdaptiveMomentum绘制持仓/空仓色带
        in_pos = position_series(am)
        for i in range(len(df_sc) - 1):
            date_a = df_sc.index[i]
            date_b = df_sc.index[i + 1]
            color  = IN_COLOR if in_pos.get(date_a, False) else OUT_COLOR
            ax.axvspan(date_a, date_b, ymin=0, ymax=0.04,
                       color=color, alpha=0.85, linewidth=0)

        bah_curve.plot(ax=ax, color="#E57373", linewidth=1.2, linestyle="--",
                       label=f"Buy&Hold ({bah_ret:+.0%})", alpha=0.8)
        vs.equity_curve.plot(ax=ax, color="#42A5F5", linewidth=1.0,
                             label=f"VolScaled ({vs.total_return:+.0%})", alpha=0.8)
        rs.equity_curve.plot(ax=ax, color="#FFA726", linewidth=1.2,
                             label=f"RegimeSwitcher ({rs.total_return:+.0%})", alpha=0.85)
        am.equity_curve.plot(ax=ax, color="#AB47BC", linewidth=1.8,
                             label=f"AdaptiveMomentum ({am.total_return:+.0%}, {len(am.trades)}T)",
                             alpha=0.95)

        ax.set_title(f"{label}", fontsize=9)
        ax.set_ylabel("Portfolio ($)")
        ax.axhline(INITIAL, color="gray", linewidth=0.5, linestyle=":")
        ax.legend(fontsize=6.5, loc="upper left")
        ax.grid(True, alpha=0.20)

    # Legend for strips
    # 色带图例
    patches = [
        mpatches.Patch(color=IN_COLOR,  label="AdaptiveMomentum: in market"),
        mpatches.Patch(color=OUT_COLOR, label="AdaptiveMomentum: in cash"),
    ]
    fig.legend(handles=patches, loc="lower center", ncol=2, fontsize=9)

    out = OUTPUT_DIR / "adaptive_momentum.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Chart saved to {out}")
    plt.show()


if __name__ == "__main__":
    run()

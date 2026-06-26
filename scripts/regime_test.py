"""
Regime-switching strategy test across all 6 market scenarios.
跨全部6个市场情景的趋势切换策略测试。

Shows:
  - Which regime was active on each bar (regime timeline strip below each chart)
  - RegimeSwitcher equity curve vs Buy & Hold and the best individual strategy
  - Console table with regime breakdown and performance

展示：
  - 每根K线对应的活跃市场趋势（图表下方的趋势时间轴色带）
  - RegimeSwitcher权益曲线与买入并持有及最优单一策略的对比
  - 带有趋势分布和绩效数据的控制台表格

Run: python scripts/regime_test.py
Output: data/processed/regime_switching.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import pandas as pd

from src.backtest.engine import run_backtest
from src.data.fetcher import fetch_ohlcv
from src.indicators.technical import add_all_indicators
from src.indicators.regime import Regime, RegimeDetector
from src.risk.manager import RiskConfig
from src.strategies.absolute_momentum import AbsoluteMomentum, add_momentum_col
from src.strategies.core_satellite import CoreSatellite
from src.strategies.regime_switcher import RegimeSwitcher
from src.strategies.rsi_mean_reversion import RSIMeanReversion
from src.strategies.volatility_scaled import VolatilityScaled

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
INITIAL = 10_000.0
CFG     = RiskConfig(max_drawdown=0.25)

SCENARIOS = [
    ("dot_com",  "2000-03-01", "2002-12-31", "Dot-com Crash (2000-2002)"),
    ("gfc",      "2007-10-01", "2009-06-30", "GFC (2007-2009)"),
    ("sideways", "2014-07-01", "2016-06-30", "Sideways (2014-2016)"),
    ("covid",    "2020-01-01", "2020-12-31", "COVID Crash + Recovery (2020)"),
    ("bear2022", "2022-01-01", "2022-12-31", "Rate-Hike Bear (2022)"),
    ("bull",     "2013-01-01", "2019-12-31", "Bull Run (2013-2019)"),
]

# Best individual strategy per scenario (from balanced_strategies.py results)
# 每个情景表现最优的单一策略（来自balanced_strategies.py的回测结果）
BEST_INDIVIDUAL: dict[str, tuple[str, type]] = {
    "dot_com":  ("AbsoluteMomentum", AbsoluteMomentum),
    "gfc":      ("AbsoluteMomentum", AbsoluteMomentum),
    "sideways": ("VolatilityScaled", VolatilityScaled),
    "covid":    ("VolatilityScaled", VolatilityScaled),
    "bear2022": ("CoreSatellite",    CoreSatellite),
    "bull":     ("VolatilityScaled", VolatilityScaled),
}

REGIME_COLORS = {
    Regime.BULL:     "#66BB6A",   # green
    # 绿色
    Regime.SIDEWAYS: "#FFA726",   # amber
    # 琥珀色
    Regime.BEAR:     "#EF5350",   # red
    # 红色
    Regime.HIGH_VOL: "#AB47BC",   # purple
    # 紫色
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def bah(df: pd.DataFrame) -> tuple[pd.Series, float]:
    shares = INITIAL / df["Close"].iloc[0]
    curve  = df["Close"] * shares
    return curve, (curve.iloc[-1] - INITIAL) / INITIAL


def spy_maxdd(df: pd.DataFrame) -> float:
    roll = df["Close"].cummax()
    return float(abs(((df["Close"] - roll) / roll).min()))


def compute_regime_series(df: pd.DataFrame) -> pd.Series:
    """Run the detector over df and return a Series of Regime values.

    对df运行趋势检测器并返回包含趋势枚举值的Series。
    """
    det  = RegimeDetector()
    regs = {}
    for date, row in df.iterrows():
        regs[date] = det.detect(row)
    return pd.Series(regs)


def regime_breakdown(reg_series: pd.Series) -> dict[Regime, float]:
    counts = reg_series.value_counts()
    total  = len(reg_series)
    return {r: counts.get(r, 0) / total for r in Regime}


# ── Main ──────────────────────────────────────────────────────────────────────

def run():
    print("Loading SPY data (1999-2024)…")
    df_raw  = fetch_ohlcv("SPY", start="1999-01-01", end="2024-12-31")
    df_full = add_momentum_col(add_all_indicators(df_raw))
    print(f"Dataset: {df_full.index[0].date()} to {df_full.index[-1].date()}\n")

    fig = plt.figure(figsize=(20, 16))
    fig.suptitle(
        "Regime-Switching Strategy vs Buy & Hold and Best Individual Strategy\n"
        "Colour strip = detected regime  |  Green=Bull  Amber=Sideways  Red=Bear  Purple=HighVol",
        fontsize=12,
    )
    gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.60, wspace=0.30)

    print(f"  {'Scenario':<28} {'Strategy':<22} {'Trades':>6} {'MaxDD':>7} {'Return':>8} {'vs B&H':>8}")
    print("  " + "-" * 82)

    for idx, (sc_key, start, end, label) in enumerate(SCENARIOS):
        df_sc      = df_full[(df_full.index >= start) & (df_full.index <= end)].copy()
        bah_curve, bah_ret = bah(df_sc)
        sc_dd      = spy_maxdd(df_sc)
        reg_series = compute_regime_series(df_sc)
        breakdown  = regime_breakdown(reg_series)

        # Run RegimeSwitcher
        # 运行趋势切换策略
        rs   = run_backtest(df_sc, RegimeSwitcher(), initial_capital=INITIAL, config=CFG)
        rs_n = len(rs.trades)
        rs_vs = rs.total_return - bah_ret

        # Run best individual for this scenario
        # 运行该情景下表现最优的单一策略
        best_name, best_cls = BEST_INDIVIDUAL[sc_key]
        bi = run_backtest(df_sc, best_cls(), initial_capital=INITIAL, config=CFG)

        print(f"  {label:<28} {'RegimeSwitcher':<22} {rs_n:>6} {rs.max_drawdown:>7.1%} {rs.total_return:>+8.1%} {rs_vs:>+8.1%}")
        print(f"  {'':<28} {best_name:<22} {len(bi.trades):>6} {bi.max_drawdown:>7.1%} {bi.total_return:>+8.1%} {bi.total_return - bah_ret:>+8.1%}")
        print(f"  {'':<28} {'Buy & Hold':<22} {'—':>6} {'—':>7} {bah_ret:>+8.1%} {'0.0%':>8}")

        # Regime breakdown
        # 趋势分布统计
        bd_str = "  " + "  ".join(
            f"{r.value}={pct:.0%}" for r, pct in breakdown.items() if pct > 0.01
        )
        print(bd_str)
        print()

        # ── Plot ─────────────────────────────────────────────────────────────
        ax = fig.add_subplot(gs[idx // 2, idx % 2])

        # Regime colour strip along x-axis
        # 沿x轴绘制趋势颜色色带
        for i in range(len(df_sc) - 1):
            date_a = df_sc.index[i]
            date_b = df_sc.index[i + 1]
            reg    = reg_series.get(date_a, Regime.BEAR)
            ax.axvspan(date_a, date_b, ymin=0, ymax=0.04,
                       color=REGIME_COLORS[reg], alpha=0.85, linewidth=0)

        bah_curve.plot(ax=ax, color="#E57373", linewidth=1.2, linestyle="--",
                       label=f"Buy&Hold ({bah_ret:+.0%})", alpha=0.8)
        bi.equity_curve.plot(ax=ax, color="#42A5F5", linewidth=1.0,
                             label=f"{best_name} ({bi.total_return:+.0%})", alpha=0.85)
        rs.equity_curve.plot(ax=ax, color="#FF7043", linewidth=1.5,
                             label=f"RegimeSwitcher ({rs.total_return:+.0%}, {rs_n}T)",
                             alpha=0.95)

        ax.set_title(
            f"{label}\nSPY dd={sc_dd:.1%}  |  "
            + "  ".join(f"{r.value[0].upper()}={pct:.0%}" for r, pct in breakdown.items() if pct > 0.01),
            fontsize=8,
        )
        ax.set_ylabel("Portfolio ($)")
        ax.axhline(INITIAL, color="gray", linewidth=0.5, linestyle=":")
        ax.legend(fontsize=6.5, loc="upper left")
        ax.grid(True, alpha=0.20)

    # Legend for regime colours
    # 趋势颜色图例
    patches = [mpatches.Patch(color=c, label=r.value.title())
               for r, c in REGIME_COLORS.items()]
    fig.legend(handles=patches, loc="lower center", ncol=4, fontsize=9,
               title="Detected Regime", title_fontsize=9)

    out = OUTPUT_DIR / "regime_switching.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Chart saved to {out}")
    plt.show()


if __name__ == "__main__":
    run()

"""
Scenario testing across 6 distinct market conditions.
跨6种不同市场环境的情景测试。

Tests each strategy against: crashes, bull runs, sideways markets, and
volatile recoveries. Metrics are ordered loss-first, profit-second —
matching the project's core objective.
对每种策略在以下市场环境中进行测试：暴跌、牛市、横盘及震荡反弹。
指标按"先损失、后收益"的顺序排列，与项目核心目标保持一致。

Run: python scripts/scenario_test.py

Output:
  - Console table for each scenario (loss metrics highlighted)
  - Multi-panel equity curve chart: data/processed/scenarios.png
  - Summary rankings table at the end

输出：
  - 每个情景的控制台表格（损失指标高亮显示）
  - 多面板权益曲线图：data/processed/scenarios.png
  - 末尾的汇总排名表
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import pandas as pd

from src.backtest.engine import BacktestResult, run_backtest
from src.data.fetcher import fetch_ohlcv, load_cached
from src.indicators.technical import add_all_indicators
from src.strategies.ema200_regime import EMA200Regime
from src.strategies.rsi_mean_reversion import RSIMeanReversion
from src.strategies.trend_with_protection import TrendWithProtection

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
INITIAL_CAPITAL = 10_000.0

# ---------------------------------------------------------------------------
# Scenario definitions
# ---------------------------------------------------------------------------
# Each scenario is: (start, end, label, description, expected_spy_move)
# We load full data from 1999 and slice — this ensures EMA200 has enough
# warmup bars even for early scenarios.
# 每个情景格式为：(开始日期, 结束日期, 标签, 描述, 预期SPY涨跌幅)
# 从1999年加载完整数据再切片——确保即使是早期情景EMA200也有足够的预热K线。

SCENARIOS = {
    "dot_com_crash": (
        "2000-03-01", "2002-12-31",
        "Dot-com Crash (2000-2002)",
        "NASDAQ lost 78%. SPY fell ~50% over 2.5 years.",
    ),
    "gfc": (
        "2007-10-01", "2009-06-30",
        "Financial Crisis / GFC (2007-2009)",
        "Worst crash since 1929. SPY fell 56% peak to trough.",
    ),
    "sideways": (
        "2014-07-01", "2016-06-30",
        "Choppy / Sideways Market (2014-2016)",
        "Multiple 10-15% corrections. Market ended roughly flat over 2 years.",
    ),
    "covid_crash": (
        "2020-01-01", "2020-12-31",
        "COVID Crash + Recovery (2020)",
        "Fastest 34% crash in history (33 days). Fully recovered in 5 months.",
    ),
    "bear_2022": (
        "2022-01-01", "2022-12-31",
        "Rate-Hike Bear Market (2022)",
        "SPY fell 27% over 9 months as Fed raised rates aggressively.",
    ),
    "bull_run": (
        "2013-01-01", "2019-12-31",
        "Long Bull Run (2013-2019)",
        "Longest bull market in US history. Few corrections > 15%.",
    ),
}

STRATEGIES = {
    "EMA200Regime": EMA200Regime,
    "TrendWithProtection": TrendWithProtection,
    "RSIMeanReversion": RSIMeanReversion,
}

COLORS = {
    "Buy & Hold": "#E57373",       # muted red
    # 哑红色
    "EMA200Regime": "#42A5F5",     # blue
    # 蓝色
    "TrendWithProtection": "#66BB6A",  # green
    # 绿色
    "RSIMeanReversion": "#FFA726",  # orange
    # 橙色
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def buy_and_hold(df: pd.DataFrame, capital: float) -> tuple[pd.Series, float]:
    shares = capital / df["Close"].iloc[0]
    curve = df["Close"] * shares
    total_return = (curve.iloc[-1] - capital) / capital
    return curve, total_return


def spy_max_drawdown(df: pd.DataFrame) -> float:
    rolling_max = df["Close"].cummax()
    dd = (df["Close"] - rolling_max) / rolling_max
    return abs(dd.min())


def print_scenario_table(
    scenario_label: str,
    description: str,
    df_scenario: pd.DataFrame,
    results: dict[str, BacktestResult],
):
    bah_curve, bah_return = buy_and_hold(df_scenario, INITIAL_CAPITAL)
    bah_dd = spy_max_drawdown(df_scenario)

    print()
    print("=" * 78)
    print(f"  {scenario_label}")
    print(f"  {description}")
    print(f"  SPY buy-and-hold: return={bah_return:+.1%}, max drawdown={bah_dd:.1%}")
    print("=" * 78)
    print(
        f"  {'Strategy':<22} {'MaxDD':>7} {'WorstTrd':>9} {'Streak':>6} "
        f"{'Underwater':>11} {'Return':>8} {'Calmar':>7} {'vs B&H':>8}"
    )
    print(f"  {'-'*22} {'-'*7} {'-'*9} {'-'*6} {'-'*11} {'-'*8} {'-'*7} {'-'*8}")

    # Buy-and-hold row
    # 买入并持有基准行
    print(
        f"  {'Buy & Hold':<22} {bah_dd:>7.1%} {'N/A':>9} {'N/A':>6} "
        f"{'N/A':>11} {bah_return:>+8.1%} {'N/A':>7} {'---':>8}"
    )

    for name, result in results.items():
        if name.startswith("_"):
            continue
        vs_bah = result.total_return - bah_return
        calmar = f"{result.calmar_ratio:.2f}" if result.calmar_ratio != float("inf") else "inf"
        streak = str(result.max_consecutive_losses) if result.trades else "-"
        underwater = f"{result.recovery_days}d" if result.trades else "-"
        worst = f"{result.worst_trade_pct:.1%}" if result.trades else "-"

        # Flag if strategy loses more than B&H (bad) or much less (good)
        # 标记：若策略亏损超过买持（不好），或远低于买持（优秀）
        flag = ""
        if result.max_drawdown > bah_dd * 1.1:
            flag = " (!)"
        elif result.max_drawdown < bah_dd * 0.3:
            flag = " (*)"

        print(
            f"  {name:<22} {result.max_drawdown:>7.1%} {worst:>9} {streak:>6} "
            f"{underwater:>11} {result.total_return:>+8.1%} {calmar:>7} {vs_bah:>+8.1%}{flag}"
        )

    print("  (* = max drawdown < 30% of B&H   ! = worse than B&H)")


def print_summary_rankings(all_results: dict):
    """Print a final table ranking strategies by max drawdown across all scenarios.

    打印按所有情景最大回撤排名的汇总表格。
    """
    print()
    print("=" * 78)
    print("  SUMMARY — Average metrics across all scenarios (loss-first order)")
    print("=" * 78)
    print(f"  {'Strategy':<22} {'Avg MaxDD':>10} {'Avg Return':>11} {'Avg Calmar':>11} {'Wins vs B&H':>12}")
    print(f"  {'-'*22} {'-'*10} {'-'*11} {'-'*11} {'-'*12}")

    strategy_names = list(STRATEGIES.keys())
    scenario_names = list(SCENARIOS.keys())

    for name in strategy_names:
        dds, returns, calmars, bah_wins = [], [], [], 0
        for sc in scenario_names:
            if sc not in all_results:
                continue
            r = all_results[sc][name]
            bah_r = all_results[sc]["_bah_return"]
            dds.append(r.max_drawdown)
            returns.append(r.total_return)
            if r.calmar_ratio != float("inf"):
                calmars.append(r.calmar_ratio)
            if r.total_return > bah_r:
                bah_wins += 1

        avg_dd = sum(dds) / len(dds)
        avg_ret = sum(returns) / len(returns)
        avg_cal = sum(calmars) / len(calmars) if calmars else 0
        print(
            f"  {name:<22} {avg_dd:>10.1%} {avg_ret:>+11.1%} {avg_cal:>11.2f} "
            f"  {bah_wins}/{len(scenario_names)} scenarios"
        )
    print("=" * 78)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def load_full_data():
    df = load_cached("SPY", interval="1d")
    # Need data back to 1999 for dot-com scenario
    # 点com情景需要追溯到1999年的历史数据
    if df is None or df.index[0].year > 1999:
        print("Downloading full SPY history from 1999...")
        df = fetch_ohlcv("SPY", start="1999-01-01", end="2024-12-31", force_refresh=False)
    return add_all_indicators(df)


def run():
    print("Loading full SPY dataset (1999-2024)...")
    df_full = load_full_data()
    print(f"Dataset: {df_full.index[0].date()} to {df_full.index[-1].date()} ({len(df_full)} bars)")

    all_results = {}

    fig = plt.figure(figsize=(18, 14))
    fig.suptitle("Strategy Performance Across Market Regimes\n(loss metrics are primary objective)", fontsize=13)
    gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.45, wspace=0.3)

    for idx, (sc_key, (start, end, label, description)) in enumerate(SCENARIOS.items()):
        df_sc = df_full[(df_full.index >= start) & (df_full.index <= end)].copy()
        if len(df_sc) < 20:
            print(f"Warning: {label} has only {len(df_sc)} bars, skipping.")
            continue

        results = {}
        for name, cls in STRATEGIES.items():
            results[name] = run_backtest(df_sc, cls(), initial_capital=INITIAL_CAPITAL)

        bah_curve, bah_return = buy_and_hold(df_sc, INITIAL_CAPITAL)
        all_results[sc_key] = results
        all_results[sc_key]["_bah_return"] = bah_return

        print_scenario_table(label, description, df_sc, results)

        # Plot
        # 绘图
        ax = fig.add_subplot(gs[idx // 2, idx % 2])
        bah_curve.plot(ax=ax, color=COLORS["Buy & Hold"], linewidth=1.2,
                       linestyle="--", label="Buy & Hold", alpha=0.8)
        for name, result in results.items():
            if name.startswith("_"):
                continue
            n_trades = len(result.trades)
            lbl = f"{name} ({result.total_return:+.0%}, {n_trades}T)"
            result.equity_curve.plot(ax=ax, color=COLORS[name], linewidth=1.0,
                                     label=lbl, alpha=0.9)
            # Flat $10k line = strategy correctly avoided ALL trades in this regime
            # 平坦的$10k曲线说明策略在此市场环境中正确地回避了所有交易
            if n_trades == 0:
                mid_x = df_sc.index[len(df_sc) // 2]
                ax.annotate(
                    f"{name}\n0 trades\n(in cash — correct)",
                    xy=(mid_x, INITIAL_CAPITAL * 1.005),
                    fontsize=6, color=COLORS[name], ha="center", va="bottom",
                )

        spy_dd = spy_max_drawdown(df_sc)
        ax.set_title(f"{label}\nSPY max drawdown: {spy_dd:.1%}", fontsize=9)
        ax.set_ylabel("Portfolio ($)")
        ax.axhline(INITIAL_CAPITAL, color="gray", linewidth=0.5, linestyle=":")
        ax.legend(fontsize=7, loc="upper left")
        ax.grid(True, alpha=0.25)

    print_summary_rankings(all_results)

    out_path = OUTPUT_DIR / "scenarios.png"
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    print(f"\nChart saved to {out_path}")
    plt.show()


if __name__ == "__main__":
    run()

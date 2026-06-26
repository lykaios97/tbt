"""
Market-Cap Rotation, Dual Momentum & Hybrid Momentum — cross-scenario test.

Tests four strategies across all six historical scenarios:

  MarketCapRotation — 100% in world's #1 company by market cap, switch monthly
  DualMomentum      — monthly rotation: SPY vs EFA, with AGG as safe haven
  HybridMomentum    — BULL regime → MCR, all other regimes → DualMomentum
  AdaptiveMomentum  — three-layer SPY-only defense (benchmark)

Run: python scripts/market_cap_rotation_test.py
Output: data/processed/market_cap_rotation.png

市值轮动、双动量与混合动量策略——跨情景测试。

在六个历史情景中测试四种策略：

  MarketCapRotation — 100% 持仓全球市值第一公司，每月切换
  DualMomentum      — 每月轮动：SPY 与 EFA 比较，以 AGG 作为避险资产
  HybridMomentum    — 牛市状态 → MCR，其余状态 → DualMomentum
  AdaptiveMomentum  — 三层纯 SPY 防御策略（基准）

运行：    python scripts/market_cap_rotation_test.py
输出：    data/processed/market_cap_rotation.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import warnings
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")   # non-interactive backend — avoids blocking
                        # 非交互式后端 — 避免阻塞进程

import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import pandas as pd

from src.backtest.engine import run_backtest
from src.backtest.multi_asset_engine import run_multi_asset_backtest
from src.data.fetcher import fetch_multi_ohlcv, fetch_shares
from src.indicators.technical import add_all_indicators
from src.risk.manager import RiskConfig
from src.strategies.absolute_momentum import add_momentum_col
from src.strategies.adaptive_momentum import AdaptiveMomentum
from src.indicators.regime import RegimeDetector, compute_regime_series
from src.strategies.dual_momentum import DualMomentum
from src.strategies.hybrid_momentum import HybridMomentum
from src.strategies.market_cap_rotation import UNIVERSE, MarketCapRotation

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INITIAL = 10_000.0
CFG     = RiskConfig(max_drawdown=0.25)

SCENARIOS = [
    ("dot_com",  "2000-03-01", "2002-12-31", "Dot-com Crash (2000–2002)"),
    ("gfc",      "2007-10-01", "2009-06-30", "GFC (2007–2009)"),
    ("sideways", "2014-07-01", "2016-06-30", "Sideways (2014–2016)"),
    ("covid",    "2020-01-01", "2020-12-31", "COVID Crash + Recovery (2020)"),
    ("bear2022", "2022-01-01", "2022-12-31", "Rate-Hike Bear (2022)"),
    ("bull",     "2013-01-01", "2019-12-31", "Bull Run (2013–2019)"),
]

# ── Load data ─────────────────────────────────────────────────────────────────

print("Fetching all symbols (SPY + EFA + AGG + large-cap universe)…")
ALL_SYMBOLS = ["SPY", "EFA", "AGG"] + UNIVERSE
price_dict  = fetch_multi_ohlcv(ALL_SYMBOLS, start="1999-01-01", end="2024-12-31")

print("\nFetching shares outstanding for market-cap universe…")
shares = fetch_shares(UNIVERSE)

# Prepare a single SPY DataFrame with indicators (for AdaptiveMomentum)
# 准备含有技术指标的 SPY 单资产 DataFrame（供 AdaptiveMomentum 使用）
df_spy_full = add_momentum_col(add_all_indicators(price_dict["SPY"]))


def bah(df: pd.DataFrame) -> tuple[pd.Series, float]:
    """Buy-and-hold equity curve and total return for a single DataFrame.
    计算单个 DataFrame 的买入并持有权益曲线及总回报。"""
    s = INITIAL / df["Close"].iloc[0]
    curve = df["Close"] * s
    return curve, (curve.iloc[-1] - INITIAL) / INITIAL


def spy_maxdd(df: pd.DataFrame) -> float:
    roll = df["Close"].cummax()
    return float(abs(((df["Close"] - roll) / roll).min()))


def holding_label(result, price_dict_sc: dict[str, pd.DataFrame]) -> str:
    """Return a short description of what was held most (for chart subtitles).
    返回持仓最多的资产的简短描述（用于图表副标题）。"""
    if not result.trades:
        return "cash"
    # Count days in each symbol
    # 统计每个标的的持仓天数
    counts: dict[str, int] = {}
    for t in result.trades:
        # Infer symbol from exit_reason or just list unique entry prices
        # 从 exit_reason 推断标的，或列出唯一的建仓价格
        pass
    return f"{len(result.trades)} switches"


# ── Main ──────────────────────────────────────────────────────────────────────

fig = plt.figure(figsize=(20, 20))
fig.suptitle(
    "Strategy Comparison: MarketCap Rotation | Dual Momentum | Hybrid | AdaptiveMomentum\n"
    "Hybrid = BULL regime → #1 market-cap stock  |  all other regimes → SPY/EFA/AGG rotation",
    fontsize=10,
)
gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.65, wspace=0.30)

# Pre-compute regime series for HybridMomentum using a relaxed detector:
# adx_required=False means BULL = EMA20 > EMA50 only (no ADX gate).
# Crash protection is still provided by the BEAR (price < EMA200) and
# HIGH_VOL (realised vol > 25%) overrides, which fire before BULL is checked.
# 使用宽松检测器为 HybridMomentum 预计算市场状态序列：
# adx_required=False 意味着牛市 = 仅 EMA20 > EMA50（无 ADX 过滤）。
# 崩盘保护仍由 BEAR（价格 < EMA200）和
# HIGH_VOL（实际波动率 > 25%）覆盖条件提供，这些条件在判断 BULL 前优先触发。
print("Pre-computing daily regime series for SPY (relaxed BULL: EMA20>EMA50 only)…")
full_regime_series = compute_regime_series(
    df_spy_full, detector=RegimeDetector(adx_required=False)
)

print(f"\n  {'Scenario':<28} {'Strategy':<22} {'Return':>8} {'MaxDD':>7} {'Trades':>7} {'vs B&H':>8}")
print("  " + "-" * 80)

for idx, (sc_key, start, end, label) in enumerate(SCENARIOS):

    # Slice every symbol's data to the scenario window
    # 将每个标的的数据裁剪到情景时间窗口
    price_sc: dict[str, pd.DataFrame] = {}
    for sym, df in price_dict.items():
        sl = df[(df.index >= start) & (df.index <= end)].copy()
        if len(sl) > 10:
            price_sc[sym] = sl

    if "SPY" not in price_sc:
        print(f"  SKIP {label} — no SPY data")
        # 该情景缺少 SPY 数据，跳过
        continue

    df_spy_sc = price_sc["SPY"]
    bah_curve, bah_ret = bah(df_spy_sc)

    # Slice regime series to scenario window
    # 将市场状态序列裁剪到情景时间窗口
    reg_sc = full_regime_series[
        (full_regime_series.index >= start) & (full_regime_series.index <= end)
    ]
    # Regime breakdown for subtitle
    # 计算各状态占比，用于图表副标题
    from src.indicators.regime import Regime
    bd = {r: (reg_sc == r).mean() for r in Regime}
    labels = {Regime.BULL: "BULL", Regime.SIDEWAYS: "SIDE", Regime.BEAR: "BEAR", Regime.HIGH_VOL: "HVOL"}
    bd_str = "  ".join(f"{labels[r]}={v:.0%}" for r, v in bd.items() if v > 0.01)

    # ── AdaptiveMomentum (single-asset SPY) ──────────────────────────────────
    df_am = df_spy_full[(df_spy_full.index >= start) & (df_spy_full.index <= end)].copy()
    am_res = run_backtest(df_am, AdaptiveMomentum(), initial_capital=INITIAL, config=CFG)

    # ── DualMomentum (multi-asset) ────────────────────────────────────────────
    dm_res = run_multi_asset_backtest(price_sc, DualMomentum(), initial_capital=INITIAL)

    # ── MarketCapRotation ─────────────────────────────────────────────────────
    mcr_res = run_multi_asset_backtest(
        price_sc, MarketCapRotation(shares), initial_capital=INITIAL,
    )

    # ── HybridMomentum ────────────────────────────────────────────────────────
    hyb_res = run_multi_asset_backtest(
        price_sc, HybridMomentum(shares, reg_sc), initial_capital=INITIAL,
    )

    def vs(r): return r.total_return - bah_ret

    print(f"  {label:<28} {'AdaptiveMomentum':<22} {am_res.total_return:>+7.1%}  {am_res.max_drawdown:>6.1%}  {len(am_res.trades):>6}  {vs(am_res):>+7.1%}")
    print(f"  {'':<28} {'DualMomentum':<22} {dm_res.total_return:>+7.1%}  {dm_res.max_drawdown:>6.1%}  {len(dm_res.trades):>6}  {vs(dm_res):>+7.1%}")
    print(f"  {'':<28} {'MarketCapRotation':<22} {mcr_res.total_return:>+7.1%}  {mcr_res.max_drawdown:>6.1%}  {len(mcr_res.trades):>6}  {vs(mcr_res):>+7.1%}")
    print(f"  {'':<28} {'HybridMomentum':<22} {hyb_res.total_return:>+7.1%}  {hyb_res.max_drawdown:>6.1%}  {len(hyb_res.trades):>6}  {vs(hyb_res):>+7.1%}")
    print(f"  {'':<28} {'Buy & Hold (SPY)':<22} {bah_ret:>+7.1%}  {'—':>6}  {'—':>6}  {'0.0%':>7}")
    print(f"  {'':<28} {bd_str}")
    print()

    # ── Plot ──────────────────────────────────────────────────────────────────
    ax = fig.add_subplot(gs[idx // 2, idx % 2])

    bah_curve.plot(ax=ax, color="#E57373", linewidth=1.0, linestyle="--",
                   label=f"B&H SPY ({bah_ret:+.0%})", alpha=0.6)
    am_res.equity_curve.plot(ax=ax, color="#42A5F5", linewidth=1.1,
                             label=f"AdaptiveMom ({am_res.total_return:+.0%})", alpha=0.75)
    dm_res.equity_curve.plot(ax=ax, color="#66BB6A", linewidth=1.2,
                             label=f"DualMom ({dm_res.total_return:+.0%}, {len(dm_res.trades)}T)", alpha=0.8)
    mcr_res.equity_curve.plot(ax=ax, color="#FFA726", linewidth=1.2,
                              label=f"MktCapRot ({mcr_res.total_return:+.0%}, {len(mcr_res.trades)}T)", alpha=0.8)
    hyb_res.equity_curve.plot(ax=ax, color="#AB47BC", linewidth=2.0,
                              label=f"Hybrid ({hyb_res.total_return:+.0%}, {len(hyb_res.trades)}T)", alpha=0.95)

    ax.set_title(
        f"{label}\nSPY dd={spy_maxdd(df_spy_sc):.1%}  |  {bd_str}",
        fontsize=7.5,
    )
    ax.set_ylabel("Portfolio ($)")
    ax.axhline(INITIAL, color="gray", linewidth=0.5, linestyle=":")
    ax.legend(fontsize=6, loc="upper left")
    ax.grid(True, alpha=0.20)

out = OUTPUT_DIR / "market_cap_rotation.png"
plt.savefig(out, dpi=150, bbox_inches="tight")
print(f"\nChart saved to {out}")

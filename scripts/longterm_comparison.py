"""
Long-term strategy comparison: the fullest available history for each strategy.

Data sources / proxies
----------------------
SPY:   ^GSPC index (1927+) spliced with SPY ETF from 1993
AGG:   10Y Treasury total-return synthetic from ^TNX yield (1962+),
       spliced with AGG ETF from 2003
EFA:   EFA ETF from 2001 only; absent before → DualMom skips international leg
Stocks: Yahoo Finance from each symbol's IPO date
         GE/XOM/JNJ/JPM  ≈ 1962    AAPL ≈ 1980    MSFT ≈ 1986
         AMZN/NVDA ≈ 1997-1999     GOOGL ≈ 2004    META ≈ 2012

Strategy start dates
--------------------
  RegimeSwitcher    1928  (^GSPC daily + EMA200 warmup)
  DualMomentum      1963  (SPY + AGG proxy with 252-bar lookback from 1962)
  MarketCapRotation 1963  (GE/XOM available from 1962)
  HybridMomentum    1963  (combines MCR + DualMomentum)
  Buy & Hold SPY    1928  (^GSPC benchmark)

Run:    python scripts/longterm_comparison.py
Output: data/processed/longterm_comparison.png

长期策略比较：每种策略的最完整可用历史数据。

数据来源 / 代理资产
----------------------
SPY:   ^GSPC 指数（1927年起）与 1993 年起的 SPY ETF 拼接
AGG:   基于 ^TNX 收益率（1962年起）合成的 10 年期国债总回报，
       与 2003 年起的 AGG ETF 拼接
EFA:   EFA ETF 仅从 2001 年起有数据；此前缺失 → DualMom 跳过国际腿
Stocks: 通过 Yahoo Finance 从各股票 IPO 日期起获取
         GE/XOM/JNJ/JPM  ≈ 1962    AAPL ≈ 1980    MSFT ≈ 1986
         AMZN/NVDA ≈ 1997-1999     GOOGL ≈ 2004    META ≈ 2012

策略起始日期
--------------------
  RegimeSwitcher    1928  （^GSPC 日线 + EMA200 预热）
  DualMomentum      1963  （SPY + AGG 代理，252 根回望期从 1962 年起）
  MarketCapRotation 1963  （GE/XOM 从 1962 年起可用）
  HybridMomentum    1963  （结合 MCR + DualMomentum）
  Buy & Hold SPY    1928  （^GSPC 基准）

运行：    python scripts/longterm_comparison.py
输出：    data/processed/longterm_comparison.png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import warnings
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import yfinance as yf

from src.backtest.engine import run_backtest
from src.backtest.multi_asset_engine import run_multi_asset_backtest
from src.data.fetcher import fetch_multi_ohlcv, fetch_shares
from src.indicators.regime import RegimeDetector, compute_regime_series
from src.indicators.technical import add_all_indicators
from src.risk.manager import RiskConfig
from src.strategies.absolute_momentum import add_momentum_col
from src.strategies.dual_momentum import DualMomentum
from src.strategies.hybrid_momentum import HybridMomentum
from src.strategies.market_cap_rotation import UNIVERSE, MarketCapRotation
from src.strategies.regime_switcher import RegimeSwitcher

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INITIAL    = 10_000.0
# max_drawdown=0.99 effectively disables the portfolio-level circuit-breaker
# in engine.py (which would permanently freeze trading once it fires).
# Individual trade stop-losses still function; the freeze is the bug.
# max_drawdown=0.99 实际上禁用了 engine.py 中的组合级熔断机制
# （一旦触发，该机制会永久冻结交易）。
# 个别交易的止损仍然有效；冻结是一个已知缺陷。
CFG_LONG   = RiskConfig(max_drawdown=0.99)
FULL_START = "1927-01-01"
MCR_START  = "1963-01-01"   # 1-year warmup after stocks start 1962
                             # 股票数据从 1962 年起，预热 1 年后开始
END        = "2026-06-01"


# ── Data helpers ──────────────────────────────────────────────────────────────

def _dl(ticker: str, start: str, end: str) -> pd.DataFrame:
    """Download from yfinance, flatten MultiIndex, ensure DatetimeIndex.
    从 yfinance 下载数据，展开 MultiIndex，确保索引为 DatetimeIndex。"""
    raw = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    raw.index = pd.to_datetime(raw.index)
    raw.index.name = "Date"
    return raw


def build_bond_proxy(start: str, end: str) -> pd.DataFrame:
    """
    Simulate a bond total-return index from the 10Y Treasury yield (^TNX).
    Modified duration ≈ 7.5 years: dP/P ≈ −7.5 × Δyield.
    Returns an OHLCV-shaped DataFrame (O=H=L=C = total-return index).

    基于 10 年期国债收益率（^TNX）模拟债券总回报指数。
    修正久期 ≈ 7.5 年：dP/P ≈ −7.5 × Δ收益率。
    返回 OHLCV 格式的 DataFrame（开高低收均等于总回报指数值）。
    """
    print("  Fetching ^TNX (10Y Treasury yield for bond proxy)…")
    raw = _dl("^TNX", start, end)
    if raw.empty:
        raise RuntimeError("^TNX download failed — cannot build bond proxy")

    yields = raw["Close"].ffill()          # ^TNX in percent (e.g. 4.5 = 4.5%)
                                           # ^TNX 以百分比表示（例如 4.5 表示 4.5%）
    DURATION = 7.5
    y   = yields / 100.0
    dy  = y.diff().fillna(0)
    accrual    = y / 252.0                 # daily coupon
                                           # 每日票息收入
    daily_ret  = (accrual - DURATION * dy).clip(-0.12, 0.12)
    tr          = (1 + daily_ret).cumprod()
    tr          = tr / tr.iloc[0] * 100.0  # index base 100
                                            # 指数基准设为 100

    return pd.DataFrame(
        {"Open": tr, "High": tr, "Low": tr, "Close": tr, "Volume": 0.0},
        index=tr.index,
    )


# ── Load all data ─────────────────────────────────────────────────────────────

print("Loading data…")
print("  Fetching ^GSPC (S&P 500, 1927+)…")
gspc_df = _dl("^GSPC", FULL_START, END)

print("  Fetching ETFs (SPY 1993+, EFA 2001+, AGG 2003+)…")
etf_dict = fetch_multi_ohlcv(["SPY", "EFA", "AGG"], start="1993-01-01", end=END)

print("  Fetching individual stocks (1962+)…")
stock_dict = fetch_multi_ohlcv(UNIVERSE, start="1962-01-01", end=END)

print("  Fetching shares outstanding…")
shares = fetch_shares(UNIVERSE)

# ── Build long SPY: ^GSPC pre-1993 scaled to SPY levels, SPY from 1993 ───────
# ^GSPC traded at ~$438 in Jan 1993; SPY launched at ~$44 (1/10 scale).
# Without scaling, the splice creates a fake -90% price drop that corrupts
# all 252-day momentum signals and EMA calculations for ~1 year.
# 构建长期 SPY：1993 年前使用按比例缩放的 ^GSPC，1993 年起使用 SPY
# 1993 年 1 月 ^GSPC 约为 438 美元；SPY 以约 44 美元（1/10 比例）上市。
# 若不缩放，拼接处会产生虚假的 -90% 价格跌幅，
# 导致约 1 年内所有 252 日动量信号和 EMA 计算数据失真。
spy_etf   = etf_dict["SPY"]
spy_start = spy_etf.index[0]
gspc_pre  = gspc_df[gspc_df.index < spy_start]
spy_scale = spy_etf["Close"].iloc[0] / gspc_pre["Close"].iloc[-1]
gspc_scaled = gspc_pre.copy()
for col in ["Open", "High", "Low", "Close"]:
    if col in gspc_scaled.columns:
        gspc_scaled[col] = gspc_scaled[col] * spy_scale
spy_full = pd.concat([gspc_scaled, spy_etf]).sort_index()

# ── Build long bond: ^TNX proxy pre-2003, AGG from 2003 ──────────────────────
bond_proxy = build_bond_proxy("1962-01-01", END)
agg_etf    = etf_dict.get("AGG")
if agg_etf is not None and not agg_etf.empty:
    splice     = agg_etf.index[0]
    proxy_last = bond_proxy["Close"].asof(splice - pd.Timedelta(days=1))
    scale      = agg_etf["Close"].iloc[0] / proxy_last if proxy_last > 0 else 1.0
    bond_proxy_scaled = bond_proxy * scale
    bond_proxy_scaled["Volume"] = 0.0
    bond_full = pd.concat([
        bond_proxy_scaled[bond_proxy_scaled.index < splice],
        agg_etf,
    ]).sort_index()
else:
    bond_full = bond_proxy

# ── Unified price dict for multi-asset strategies ────────────────────────────
price_dict_all: dict[str, pd.DataFrame] = {
    "SPY": spy_full,
    "AGG": bond_full,
    **stock_dict,
}
if "EFA" in etf_dict and not etf_dict["EFA"].empty:
    price_dict_all["EFA"] = etf_dict["EFA"]

# ── Indicators on SPY (needed by RegimeSwitcher + regime series) ──────────────
print("\nComputing indicators and regime series…")
spy_ind = add_momentum_col(add_all_indicators(spy_full.copy()))

# Relaxed BULL detector for HybridMomentum (EMA20 > EMA50 only, no ADX)
# HybridMomentum 使用宽松的牛市检测器（仅要求 EMA20 > EMA50，无 ADX 过滤）
regime_series = compute_regime_series(
    spy_ind, detector=RegimeDetector(adx_required=False)
)


# ── Strategy slice helper ─────────────────────────────────────────────────────

def slice_from(d: dict[str, pd.DataFrame], start: str) -> dict[str, pd.DataFrame]:
    """Keep only symbols that have >10 rows on or after `start`.
    仅保留从 `start` 日期起拥有超过 10 行数据的标的。"""
    ts = pd.Timestamp(start)
    return {k: v[v.index >= ts].copy() for k, v in d.items()
            if (v.index >= ts).sum() > 10}


# ── Run strategies ────────────────────────────────────────────────────────────

print("\nRunning strategies…")

# RegimeSwitcher — single-asset on SPY/^GSPC from 1928
# Uses CFG_LONG (max_drawdown=0.99) to avoid the engine's circuit-breaker
# permanently freezing trades after the Great Depression's -86% drawdown.
# RegimeSwitcher — 从 1928 年起在 SPY/^GSPC 上运行的单资产策略
# 使用 CFG_LONG（max_drawdown=0.99）以防止引擎熔断机制
# 在大萧条 -86% 回撤后永久冻结交易。
print("  RegimeSwitcher (1928+)…")
regime_start = "1928-06-01"          # ~200 bars for EMA200 warmup
                                     # EMA200 预热约需 200 根 K 线
spy_1928 = spy_ind[spy_ind.index >= regime_start].copy()
rs_res = run_backtest(spy_1928, RegimeSwitcher(), initial_capital=INITIAL, config=CFG_LONG)

# RegimeSwitcher from 1963 for fair comparison with MCR/Hybrid
# 从 1963 年起运行 RegimeSwitcher，以便与 MCR/Hybrid 进行公平比较
print("  RegimeSwitcher (1963+, fair comparison)…")
spy_1963 = spy_ind[spy_ind.index >= MCR_START].copy()
rs_1963_res = run_backtest(spy_1963, RegimeSwitcher(), initial_capital=INITIAL, config=CFG_LONG)

# DualMomentum — multi-asset from 1963
# DualMomentum — 从 1963 年起的多资产策略
print("  DualMomentum (1963+)…")
price_1963 = slice_from(price_dict_all, MCR_START)
dm_res = run_multi_asset_backtest(price_1963, DualMomentum(), initial_capital=INITIAL)

# MarketCapRotation — multi-asset from 1963
# MarketCapRotation — 从 1963 年起的多资产策略
print("  MarketCapRotation (1963+)…")
mcr_res = run_multi_asset_backtest(
    price_1963, MarketCapRotation(shares), initial_capital=INITIAL
)

# HybridMomentum — multi-asset from 1963
# HybridMomentum — 从 1963 年起的多资产策略
print("  HybridMomentum (1963+)…")
reg_1963 = regime_series[regime_series.index >= MCR_START]
hyb_res = run_multi_asset_backtest(
    price_1963,
    HybridMomentum(shares, reg_1963),
    initial_capital=INITIAL,
)

# Buy & Hold benchmarks
# 买入并持有基准
bah_1928 = INITIAL * spy_1928["Close"] / spy_1928["Close"].iloc[0]
bah_1963 = INITIAL * price_1963["SPY"]["Close"] / price_1963["SPY"]["Close"].iloc[0]


# ── Performance metrics ───────────────────────────────────────────────────────

def metrics(eq: pd.Series) -> dict:
    n_yr   = (eq.index[-1] - eq.index[0]).days / 365.25
    total  = eq.iloc[-1] / INITIAL - 1
    cagr   = (1 + total) ** (1 / n_yr) - 1 if n_yr > 0 else 0
    dd     = ((eq - eq.cummax()) / eq.cummax()).min()
    dr     = eq.pct_change().dropna()
    sharpe = (dr.mean() / dr.std() * np.sqrt(252)) if dr.std() > 0 else 0
    return dict(cagr=cagr, max_dd=dd, total=total,
                final=eq.iloc[-1], years=n_yr, sharpe=sharpe)


bah_1963 = INITIAL * price_1963["SPY"]["Close"] / price_1963["SPY"]["Close"].iloc[0]

STRATEGIES = [
    ("RegimeSwitcher (1928)", rs_res.equity_curve,     "1928", "#9C27B0"),
    ("RegimeSwitcher (1963)", rs_1963_res.equity_curve,"1963", "#CE93D8"),
    ("DualMomentum",          dm_res.equity_curve,     "1963", "#2196F3"),
    ("MktCapRotation",        mcr_res.equity_curve,    "1963", "#FF9800"),
    ("HybridMomentum",        hyb_res.equity_curve,    "1963", "#4CAF50"),
    ("B&H S&P 500 (1963)",    bah_1963,                "1963", "#EF9A9A"),
    ("B&H S&P 500 (1928)",    bah_1928,                "1928", "#F44336"),
]

print(f"\n  {'Strategy':<24} {'Start':>5} {'Years':>6} {'CAGR':>7} {'MaxDD':>7} "
      f"{'Sharpe':>7} {'Final $':>14}")
print("  " + "-" * 76)
for name, eq, start, _ in STRATEGIES:
    m = metrics(eq)
    print(f"  {name:<24} {start:>5} {m['years']:>6.0f} {m['cagr']:>+7.2%} "
          f"{m['max_dd']:>7.1%} {m['sharpe']:>7.2f}  ${m['final']:>12,.0f}")


# ── Chart ─────────────────────────────────────────────────────────────────────

BEAR_BANDS = [
    ("1929-09-03", "1932-07-08",  "Great\nDepression"),
    ("1937-03-10", "1938-04-28",  ""),
    ("1969-12-29", "1970-07-07",  ""),
    ("1973-01-11", "1974-10-03",  "Oil\nCrisis"),
    ("2000-03-24", "2002-10-09",  "Dot-com"),
    ("2007-10-09", "2009-03-09",  "GFC"),
    ("2020-02-19", "2020-03-23",  "COVID"),
    ("2022-01-03", "2022-10-12",  "Rate\nHike"),
]

fig, axes = plt.subplots(
    2, 1, figsize=(20, 13),
    gridspec_kw={"height_ratios": [3, 1]},
)
ax_main, ax_dd = axes
fig.suptitle(
    "Long-Term Strategy Comparison  |  $10,000 Initial Capital  |  Log Scale\n"
    "RegimeSwitcher & B&H from 1928  ·  DualMomentum, MCR, Hybrid from 1963",
    fontsize=12,
)

# ── Main log-scale equity curves ─────────────────────────────────────────────
for name, eq, start, color in STRATEGIES:
    m  = metrics(eq)
    bh = "B&H" in name
    ax_main.plot(
        eq.index, eq.values,
        label=f"{name}  CAGR {m['cagr']:+.1%}  MaxDD {m['max_dd']:.0%}  "
              f"(${m['final']:,.0f})",
        color=color,
        linewidth=2.5 if "Hybrid" in name else (1.8 if bh else 1.5),
        linestyle="--" if bh else "-",
        alpha=0.90 if "Hybrid" in name else 0.75,
    )

ax_main.set_yscale("log")
ax_main.set_ylabel("Portfolio value  ($, log scale)", fontsize=9)
ax_main.axhline(INITIAL, color="gray", linewidth=0.5, linestyle=":")
ax_main.yaxis.set_major_formatter(
    mticker.FuncFormatter(lambda x, _: f"${x:,.0f}")
)
ax_main.legend(fontsize=7.5, loc="upper left", framealpha=0.85)
ax_main.grid(True, alpha=0.18)

# ── Drawdown comparison (1963 baseline) ──────────────────────────────────────
for name, eq, color, alpha in [
    ("HybridMomentum",   hyb_res.equity_curve,     "#4CAF50", 0.55),
    ("RegimeSwitcher",   rs_1963_res.equity_curve, "#9C27B0", 0.45),
    ("DualMomentum",     dm_res.equity_curve,      "#2196F3", 0.40),
    ("MktCapRotation",   mcr_res.equity_curve,     "#FF9800", 0.35),
    ("B&H S&P 500",      bah_1963,                 "#F44336", 0.30),
]:
    dd = (eq - eq.cummax()) / eq.cummax() * 100
    ax_dd.fill_between(dd.index, dd.values, 0, alpha=alpha, color=color, label=name)

ax_dd.set_ylabel("Drawdown  (%)", fontsize=9)
ax_dd.set_ylim(-95, 5)
ax_dd.legend(fontsize=7.5, loc="lower right", framealpha=0.85)
ax_dd.grid(True, alpha=0.18)

# ── Bear market shading ───────────────────────────────────────────────────────
for s, e, lbl in BEAR_BANDS:
    s_ts = pd.Timestamp(s)
    e_ts = pd.Timestamp(e)
    ax_main.axvspan(s_ts, e_ts, alpha=0.08, color="#EF5350", zorder=0)
    ax_dd.axvspan(s_ts, e_ts, alpha=0.08, color="#EF5350", zorder=0)
    if lbl:
        ypos = ax_main.get_ylim()[0] * 2   # just above bottom of log plot
                                            # 对数坐标图底部稍上方的位置
        ax_main.text(
            s_ts + (e_ts - s_ts) / 2, INITIAL * 1.2, lbl,
            ha="center", va="bottom", fontsize=6.5, color="#B71C1C",
            rotation=0,
        )

# Align x-axes to 1963 start for the drawdown chart
# 将 x 轴对齐到 1963 年起始时间，用于回撤子图
ax_dd.set_xlim(pd.Timestamp(MCR_START), pd.Timestamp(END))

plt.tight_layout(rect=[0, 0, 1, 0.96])
out = OUTPUT_DIR / "longterm_comparison.png"
plt.savefig(out, dpi=150, bbox_inches="tight")
print(f"\nChart saved to {out}")

"""
Visualise price, indicators, and trade entries/exits on a chart.
可视化价格、指标以及交易入场/出场信号的图表。

Run: python scripts/visualize.py

This is the main tool for developing intuition about how indicators behave.
这是培养对指标行为直觉的主要工具。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from src.data.fetcher import fetch_ohlcv, load_cached
from src.indicators.technical import add_all_indicators

OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def plot_overview(df: pd.DataFrame, title: str = "SPY with Indicators"):
    fig, axes = plt.subplots(4, 1, figsize=(14, 14), sharex=True,
                              gridspec_kw={"height_ratios": [3, 1, 1, 1]})

    # --- Panel 1: Price + EMAs + Bollinger Bands ---
    # --- 面板1：价格 + 指数移动平均线 + 布林带 ---
    ax = axes[0]
    ax.plot(df.index, df["Close"], color="black", linewidth=1, label="Close")
    ax.plot(df.index, df["EMA_20"], color="blue", linewidth=0.8, alpha=0.8, label="EMA 20")
    ax.plot(df.index, df["EMA_50"], color="orange", linewidth=0.8, alpha=0.8, label="EMA 50")
    ax.plot(df.index, df["EMA_200"], color="red", linewidth=1.2, alpha=0.6, label="EMA 200")
    ax.fill_between(df.index, df["BB_upper"], df["BB_lower"], alpha=0.08, color="blue", label="Bollinger Bands")
    ax.set_ylabel("Price ($)")
    ax.legend(loc="upper left", fontsize=8)
    ax.set_title(title)
    ax.grid(True, alpha=0.3)

    # Shade periods when EMA20 > EMA50 (uptrend)
    # 当EMA20 > EMA50时（上升趋势），对该区间进行阴影填充
    uptrend = df["EMA_20"] > df["EMA_50"]
    ax.fill_between(df.index, df["Low"].min() * 0.98, df["High"].max() * 1.02,
                    where=uptrend, alpha=0.05, color="green")

    # --- Panel 2: Volume ---
    # --- 面板2：成交量 ---
    ax2 = axes[1]
    colors = ["green" if c >= o else "red" for c, o in zip(df["Close"], df["Open"])]
    ax2.bar(df.index, df["Volume"], color=colors, alpha=0.5, width=1)
    ax2.plot(df.index, df["Volume_SMA_20"], color="orange", linewidth=1, label="Vol SMA 20")
    ax2.set_ylabel("Volume")
    ax2.legend(loc="upper left", fontsize=8)
    ax2.grid(True, alpha=0.3)

    # --- Panel 3: RSI ---
    # --- 面板3：相对强弱指数 ---
    ax3 = axes[2]
    ax3.plot(df.index, df["RSI"], color="purple", linewidth=1)
    ax3.axhline(70, color="red", linestyle="--", alpha=0.6, linewidth=0.8)
    ax3.axhline(50, color="gray", linestyle="--", alpha=0.4, linewidth=0.8)
    ax3.axhline(30, color="green", linestyle="--", alpha=0.6, linewidth=0.8)
    ax3.fill_between(df.index, df["RSI"], 30, where=df["RSI"] < 30, alpha=0.3, color="green")
    ax3.fill_between(df.index, df["RSI"], 70, where=df["RSI"] > 70, alpha=0.3, color="red")
    ax3.set_ylabel("RSI")
    ax3.set_ylim(0, 100)
    ax3.grid(True, alpha=0.3)

    # --- Panel 4: MACD ---
    # --- 面板4：指数平滑异同移动平均线 ---
    ax4 = axes[3]
    ax4.plot(df.index, df["MACD"], color="blue", linewidth=0.8, label="MACD")
    ax4.plot(df.index, df["MACD_signal"], color="orange", linewidth=0.8, label="Signal")
    hist_colors = ["green" if v >= 0 else "red" for v in df["MACD_hist"]]
    ax4.bar(df.index, df["MACD_hist"], color=hist_colors, alpha=0.4, width=1, label="Histogram")
    ax4.axhline(0, color="gray", linewidth=0.5)
    ax4.set_ylabel("MACD")
    ax4.legend(loc="upper left", fontsize=8)
    ax4.grid(True, alpha=0.3)

    ax4.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax4.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    plt.xticks(rotation=45)

    plt.tight_layout()
    out_path = OUTPUT_DIR / "indicators_chart.png"
    plt.savefig(out_path, dpi=150)
    print(f"Chart saved to {out_path}")
    plt.show()


def main():
    df = load_cached("SPY")
    if df is None:
        print("No cached data found. Downloading 2020–2024...")
        df = fetch_ohlcv("SPY", start="2020-01-01", end="2024-12-31")

    df = add_all_indicators(df)
    # Show last 2 years for clarity
    # 仅显示最近两年的数据，以便图表更清晰
    df_recent = df.tail(504)
    plot_overview(df_recent, title="SPY — Last 2 Years with Indicators")


if __name__ == "__main__":
    main()

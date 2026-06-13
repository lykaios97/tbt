"""
Download SPY historical data and save to data/raw/.

Run: python scripts/fetch_data.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.fetcher import fetch_ohlcv

if __name__ == "__main__":
    # Full history for backtesting (in-sample + out-of-sample split)
    df = fetch_ohlcv("SPY", start="2010-01-01", end="2024-12-31")
    print(f"\nDownloaded {len(df)} daily bars")
    print(f"Date range: {df.index[0].date()} to {df.index[-1].date()}")
    print(f"\nFirst 5 rows:")
    print(df.head())
    print(f"\nBasic stats:")
    print(df["Close"].describe())

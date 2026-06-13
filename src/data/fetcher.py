"""
Downloads and caches OHLCV data from Yahoo Finance via yfinance.

Usage:
    from src.data.fetcher import fetch_ohlcv
    df = fetch_ohlcv("SPY", start="2010-01-01", end="2024-12-31")
"""

import os
from pathlib import Path

import pandas as pd
import yfinance as yf

DATA_DIR = Path(__file__).parent.parent.parent / "data" / "raw"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def fetch_ohlcv(
    ticker: str,
    start: str = "2010-01-01",
    end: str = None,
    interval: str = "1d",
    force_refresh: bool = False,
) -> pd.DataFrame:
    """
    Download OHLCV data and cache it locally as CSV.

    Args:
        ticker:        Ticker symbol, e.g. "SPY"
        start:         Start date string "YYYY-MM-DD"
        end:           End date string, defaults to today
        interval:      Bar size: "1d", "1h", "15m", etc.
        force_refresh: Re-download even if a cached file exists

    Returns:
        DataFrame with columns: Open, High, Low, Close, Volume
        Index: DatetimeIndex (UTC, timezone-aware for intraday)
    """
    safe_end = end or pd.Timestamp.today().strftime("%Y-%m-%d")
    cache_file = DATA_DIR / f"{ticker}_{interval}_{start}_{safe_end}.csv"

    if cache_file.exists() and not force_refresh:
        df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
        print(f"[fetcher] Loaded {ticker} from cache ({len(df)} rows)")
        return df

    print(f"[fetcher] Downloading {ticker} {start} to {safe_end} ({interval}) ...")
    raw = yf.download(ticker, start=start, end=safe_end, interval=interval, auto_adjust=True, progress=False)

    if raw.empty:
        raise ValueError(f"No data returned for {ticker}. Check ticker symbol and dates.")

    # Flatten multi-level column index that yfinance sometimes returns
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)

    df = raw[["Open", "High", "Low", "Close", "Volume"]].copy()
    df.index.name = "Date"
    df.to_csv(cache_file)
    print(f"[fetcher] Saved to {cache_file} ({len(df)} rows)")
    return df


def load_cached(ticker: str, interval: str = "1d") -> pd.DataFrame | None:
    """Return the most recently cached file for a ticker, or None."""
    files = sorted(DATA_DIR.glob(f"{ticker}_{interval}_*.csv"))
    if not files:
        return None
    df = pd.read_csv(files[-1], index_col=0, parse_dates=True)
    print(f"[fetcher] Loaded latest cache: {files[-1].name}")
    return df

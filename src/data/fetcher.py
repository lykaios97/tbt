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


def fetch_multi_ohlcv(
    tickers: list[str],
    start: str = "1999-01-01",
    end: str = None,
    force_refresh: bool = False,
) -> dict[str, pd.DataFrame]:
    """
    Fetch OHLCV data for multiple tickers, returning a dict {symbol: DataFrame}.
    Each DataFrame is independently cached.
    """
    result: dict[str, pd.DataFrame] = {}
    for ticker in tickers:
        try:
            result[ticker] = fetch_ohlcv(ticker, start=start, end=end,
                                          force_refresh=force_refresh)
        except ValueError as e:
            print(f"[fetcher] WARNING: skipping {ticker}: {e}")
    return result


def fetch_shares(tickers: list[str]) -> dict[str, float]:
    """
    Return current shares outstanding for each ticker from Yahoo Finance.
    Used as a constant approximation for historical market-cap ranking.
    Cached in data/raw/shares_outstanding.csv to avoid repeated API calls.
    """
    cache = DATA_DIR / "shares_outstanding.csv"
    cached: dict[str, float] = {}
    if cache.exists():
        df_c = pd.read_csv(cache, index_col=0)
        cached = df_c["shares"].to_dict()

    missing = [t for t in tickers if t not in cached]
    if missing:
        print(f"[fetcher] Fetching shares outstanding for: {missing}")
        for ticker in missing:
            try:
                info = yf.Ticker(ticker).fast_info
                shares = getattr(info, "shares", None)
                if shares is None or shares == 0:
                    # Fallback to info dict
                    full = yf.Ticker(ticker).info
                    shares = full.get("sharesOutstanding", 0)
                cached[ticker] = float(shares or 0)
                print(f"[fetcher]   {ticker}: {cached[ticker]:,.0f} shares")
            except Exception as e:
                print(f"[fetcher]   WARNING: could not get shares for {ticker}: {e}")
                cached[ticker] = 0.0
        # Save updated cache
        pd.DataFrame({"shares": cached}).to_csv(cache)

    return {t: cached.get(t, 0.0) for t in tickers}

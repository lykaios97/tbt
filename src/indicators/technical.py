"""
Technical indicator calculations.

All functions accept a DataFrame with at least a 'Close' column
and return a new DataFrame with indicator columns added.

Nothing here predicts the future — these describe momentum, trend, and volatility.
"""

import numpy as np
import pandas as pd


def add_ema(df: pd.DataFrame, period: int, col: str = "Close") -> pd.DataFrame:
    """Exponential Moving Average."""
    df = df.copy()
    df[f"EMA_{period}"] = df[col].ewm(span=period, adjust=False).mean()
    return df


def add_sma(df: pd.DataFrame, period: int, col: str = "Close") -> pd.DataFrame:
    """Simple Moving Average."""
    df = df.copy()
    df[f"SMA_{period}"] = df[col].rolling(period).mean()
    return df


def add_rsi(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Relative Strength Index (0–100).

    < 30: Oversold territory.
    > 70: Overbought territory.
    """
    df = df.copy()
    delta = df["Close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss
    df["RSI"] = 100 - (100 / (1 + rs))
    return df


def add_macd(
    df: pd.DataFrame,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """
    MACD = EMA(fast) - EMA(slow)
    Signal = EMA(signal) of MACD
    Histogram = MACD - Signal
    """
    df = df.copy()
    ema_fast = df["Close"].ewm(span=fast, adjust=False).mean()
    ema_slow = df["Close"].ewm(span=slow, adjust=False).mean()
    df["MACD"] = ema_fast - ema_slow
    df["MACD_signal"] = df["MACD"].ewm(span=signal, adjust=False).mean()
    df["MACD_hist"] = df["MACD"] - df["MACD_signal"]
    return df


def add_bollinger_bands(df: pd.DataFrame, period: int = 20, n_std: float = 2.0) -> pd.DataFrame:
    """
    Bollinger Bands around SMA(period).

    BB_upper / BB_lower define a volatility envelope.
    BB_pct shows where price sits within the bands (0=lower, 1=upper).
    """
    df = df.copy()
    sma = df["Close"].rolling(period).mean()
    std = df["Close"].rolling(period).std()
    df["BB_middle"] = sma
    df["BB_upper"] = sma + n_std * std
    df["BB_lower"] = sma - n_std * std
    df["BB_pct"] = (df["Close"] - df["BB_lower"]) / (df["BB_upper"] - df["BB_lower"])
    return df


def add_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Average True Range — measures typical daily price movement (volatility).

    Used to set dynamic stop-loss distances:
        stop = entry_price - 2 * ATR
    """
    df = df.copy()
    high_low = df["High"] - df["Low"]
    high_prev = (df["High"] - df["Close"].shift(1)).abs()
    low_prev = (df["Low"] - df["Close"].shift(1)).abs()
    true_range = pd.concat([high_low, high_prev, low_prev], axis=1).max(axis=1)
    df["ATR"] = true_range.ewm(com=period - 1, min_periods=period).mean()
    return df


def add_volume_sma(df: pd.DataFrame, period: int = 20) -> pd.DataFrame:
    """Rolling average volume — used to filter low-conviction signals."""
    df = df.copy()
    df[f"Volume_SMA_{period}"] = df["Volume"].rolling(period).mean()
    return df


def add_adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Average Directional Index (Wilder, 1978).

    Measures trend STRENGTH, not direction.
      ADX < 20  → no clear trend (sideways / ranging)
      ADX 20-25 → weak trend forming
      ADX > 25  → strong, established trend

    Also adds DI_plus (buying pressure) and DI_minus (selling pressure).
    When DI_plus > DI_minus the trend is up; when DI_minus > DI_plus it is down.
    """
    df = df.copy()
    high   = df["High"]
    low    = df["Low"]
    close  = df["Close"]

    # True Range
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)

    # Directional movement
    up   = high - high.shift(1)
    down = low.shift(1) - low
    dm_plus  = np.where((up > down) & (up > 0), up, 0.0)
    dm_minus = np.where((down > up) & (down > 0), down, 0.0)

    # Wilder smoothing (equivalent to EMA with com = period-1)
    def wilder(series, n):
        return pd.Series(series).ewm(com=n - 1, min_periods=n).mean()

    atr_w   = wilder(tr,       period)
    di_plus  = 100 * wilder(dm_plus,  period) / atr_w
    di_minus = 100 * wilder(dm_minus, period) / atr_w

    dx = 100 * (di_plus - di_minus).abs() / (di_plus + di_minus).replace(0, np.nan)

    df["ADX"]      = wilder(dx, period)
    df["DI_plus"]  = di_plus
    df["DI_minus"] = di_minus
    return df


def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add the full set of indicators used by our strategies."""
    df = add_ema(df, 20)
    df = add_ema(df, 50)
    df = add_ema(df, 200)
    df = add_sma(df, 20)
    df = add_rsi(df)
    df = add_macd(df)
    df = add_bollinger_bands(df)
    df = add_atr(df)
    df = add_volume_sma(df, 20)
    df = add_adx(df)
    return df

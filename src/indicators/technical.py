"""
Technical indicator calculations.
技术指标计算。

All functions accept a DataFrame with at least a 'Close' column
and return a new DataFrame with indicator columns added.
所有函数接受至少包含'Close'列的DataFrame，并返回添加了指标列的新DataFrame。

Nothing here predicts the future — these describe momentum, trend, and volatility.
这里的指标不预测未来——它们描述的是动量、趋势和波动性。
"""

import numpy as np
import pandas as pd


def add_ema(df: pd.DataFrame, period: int, col: str = "Close") -> pd.DataFrame:
    """Exponential Moving Average.
    指数移动平均线。"""
    df = df.copy()
    df[f"EMA_{period}"] = df[col].ewm(span=period, adjust=False).mean()
    return df


def add_sma(df: pd.DataFrame, period: int, col: str = "Close") -> pd.DataFrame:
    """Simple Moving Average.
    简单移动平均线。"""
    df = df.copy()
    df[f"SMA_{period}"] = df[col].rolling(period).mean()
    return df


def add_rsi(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Relative Strength Index (0–100).
    相对强弱指数（0–100）。

    < 30: Oversold territory.
    < 30：超卖区域。
    > 70: Overbought territory.
    > 70：超买区域。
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
    信号线 = MACD的EMA(signal)
    Histogram = MACD - Signal
    柱状图 = MACD - 信号线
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
    基于SMA(period)的布林带。

    BB_upper / BB_lower define a volatility envelope.
    BB_upper / BB_lower 构成波动性包络线。
    BB_pct shows where price sits within the bands (0=lower, 1=upper).
    BB_pct 表示价格在布林带中的相对位置（0=下轨，1=上轨）。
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
    平均真实波幅——衡量典型的日内价格波动幅度（波动性）。

    Used to set dynamic stop-loss distances:
    用于设置动态止损距离：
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
    """Rolling average volume — used to filter low-conviction signals.
    滚动平均成交量——用于过滤低置信度信号。"""
    df = df.copy()
    df[f"Volume_SMA_{period}"] = df["Volume"].rolling(period).mean()
    return df


def add_adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Average Directional Index (Wilder, 1978).
    平均趋向指数（Wilder，1978年）。

    Measures trend STRENGTH, not direction.
    衡量趋势的强度，而非方向。
      ADX < 20  → no clear trend (sideways / ranging)
      ADX < 20  → 无明显趋势（横盘震荡）
      ADX 20-25 → weak trend forming
      ADX 20-25 → 弱势趋势形成中
      ADX > 25  → strong, established trend
      ADX > 25  → 强势、确立的趋势

    Also adds DI_plus (buying pressure) and DI_minus (selling pressure).
    同时计算DI_plus（买方压力）和DI_minus（卖方压力）。
    When DI_plus > DI_minus the trend is up; when DI_minus > DI_plus it is down.
    当DI_plus > DI_minus时趋势向上；当DI_minus > DI_plus时趋势向下。
    """
    df = df.copy()
    high   = df["High"]
    low    = df["Low"]
    close  = df["Close"]

    # True Range
    # 真实波幅
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)

    # Directional movement
    # 方向性运动
    up   = high - high.shift(1)
    down = low.shift(1) - low
    dm_plus  = np.where((up > down) & (up > 0), up, 0.0)
    dm_minus = np.where((down > up) & (down > 0), down, 0.0)

    # Wilder smoothing (equivalent to EMA with com = period-1)
    # Wilder平滑（等价于com=period-1的EMA）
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
    """Add the full set of indicators used by our strategies.
    添加所有策略所使用的完整指标集。"""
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

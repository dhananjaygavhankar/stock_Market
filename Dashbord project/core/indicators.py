"""
Technical & Quantitative Statistical Indicators Engine.
Provides high-performance mathematical implementations of DMI/ADX, Classical Pivots,
Session-Reset VWAP, Wilder ATR, Bollinger Bands, and Z-Score.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd


def calculate_dmi_adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Computes 14-period Wilder Directional Movement Index (DMI):
    +DI, -DI, ADX, and Directional Spread (|plus_di - minus_di|).
    """
    if len(df) < period + 2:
        res = df.copy()
        res["plus_di"] = 0.0
        res["minus_di"] = 0.0
        res["adx"] = 0.0
        res["di_spread"] = 0.0
        return res

    high = df["high"].values.astype(float)
    low = df["low"].values.astype(float)
    close = df["close"].values.astype(float)

    up_move = high[1:] - high[:-1]
    down_move = low[:-1] - low[1:]

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    tr1 = high[1:] - low[1:]
    tr2 = np.abs(high[1:] - close[:-1])
    tr3 = np.abs(low[1:] - close[:-1])
    tr = np.maximum(tr1, np.maximum(tr2, tr3))

    alpha = 1.0 / period
    tr_smooth = np.zeros(len(tr))
    pdm_smooth = np.zeros(len(plus_dm))
    mdm_smooth = np.zeros(len(minus_dm))

    tr_smooth[0] = tr[0]
    pdm_smooth[0] = plus_dm[0]
    mdm_smooth[0] = minus_dm[0]

    for i in range(1, len(tr)):
        tr_smooth[i] = tr_smooth[i - 1] * (1.0 - alpha) + tr[i] * alpha
        pdm_smooth[i] = pdm_smooth[i - 1] * (1.0 - alpha) + plus_dm[i] * alpha
        mdm_smooth[i] = mdm_smooth[i - 1] * (1.0 - alpha) + minus_dm[i] * alpha

    plus_di = 100.0 * (pdm_smooth / np.where(tr_smooth == 0, 1e-9, tr_smooth))
    minus_di = 100.0 * (mdm_smooth / np.where(tr_smooth == 0, 1e-9, tr_smooth))

    di_sum = plus_di + minus_di
    di_diff = np.abs(plus_di - minus_di)
    dx = 100.0 * (di_diff / np.where(di_sum == 0, 1e-9, di_sum))

    adx = np.zeros(len(dx))
    adx[0] = dx[0]
    for i in range(1, len(dx)):
        adx[i] = adx[i - 1] * (1.0 - alpha) + dx[i] * alpha

    res = df.copy()
    res["plus_di"] = np.pad(plus_di, (1, 0), "edge")
    res["minus_di"] = np.pad(minus_di, (1, 0), "edge")
    res["adx"] = np.pad(adx, (1, 0), "edge")
    res["di_spread"] = np.abs(res["plus_di"] - res["minus_di"])

    return res


def calculate_classical_pivots(high: float, low: float, close: float) -> Dict[str, float]:
    """
    Computes Standard Classical Daily Pivot Points (P, S1, S2, S3, R1, R2, R3).
    """
    p = (high + low + close) / 3.0
    r1 = (2.0 * p) - low
    s1 = (2.0 * p) - high
    r2 = p + (high - low)
    s2 = p - (high - low)
    r3 = high + 2.0 * (p - low)
    s3 = low - 2.0 * (high - p)

    return {
        "P": round(p, 4),
        "R1": round(r1, 4),
        "S1": round(s1, 4),
        "R2": round(r2, 4),
        "S2": round(s2, 4),
        "R3": round(r3, 4),
        "S3": round(s3, 4),
    }


def calculate_vwap(df: pd.DataFrame) -> pd.Series:
    """
    Computes Session-Reset Volume Weighted Average Price.
    Resets at each trading date boundary when timestamps are available.
    """
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    pv = typical_price * df["volume"]

    if "timestamp" in df.columns:
        dates = pd.to_datetime(df["timestamp"]).dt.date
        cum_pv = pv.groupby(dates).cumsum()
        cum_vol = df["volume"].groupby(dates).cumsum()
    elif isinstance(df.index, pd.DatetimeIndex):
        dates = df.index.date
        cum_pv = pv.groupby(dates).cumsum()
        cum_vol = df["volume"].groupby(dates).cumsum()
    else:
        cum_pv = pv.cumsum()
        cum_vol = df["volume"].cumsum()

    vwap = cum_pv / np.where(cum_vol == 0, 1e-9, cum_vol)
    return vwap.round(4)


def calculate_bollinger_bands(df: pd.DataFrame, length: int = 20, std_dev: float = 2.0) -> pd.DataFrame:
    """Computes Bollinger Bands (Middle, Upper, Lower, Bandwidth)."""
    res = df.copy()
    sma = res["close"].rolling(window=length).mean()
    std = res["close"].rolling(window=length).std()
    res["bb_mid"] = sma
    res["bb_upper"] = sma + (std * std_dev)
    res["bb_lower"] = sma - (std * std_dev)
    res["bb_bandwidth"] = (res["bb_upper"] - res["bb_lower"]) / np.where(sma == 0, 1e-9, sma)
    return res


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Computes Wilder-smoothed Average True Range (ATR)."""
    high = df["high"]
    low = df["low"]
    close_prev = df["close"].shift(1)
    tr = pd.concat(
        [high - low, (high - close_prev).abs(), (low - close_prev).abs()],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean().round(4)


def calculate_zscore(series: pd.Series, period: int = 20) -> pd.Series:
    """Computes rolling statistical Z-score."""
    mean = series.rolling(window=period).mean()
    std = series.rolling(window=period).std()
    return ((series - mean) / np.where(std == 0, 1e-9, std)).round(2)

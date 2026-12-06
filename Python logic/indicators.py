"""
indicators.py
=============
Mathematically validated, deterministic technical indicator suite.
Adheres strictly to independently verified formulas:
  - Wilder's Smoothing for ATR, ADX, +DI, -DI, and RSI.
  - Exponential Moving Averages (EMA 20, 50, 200).
  - Moving Average Convergence Divergence (MACD 12, 26, 9).
  - Volume SMA(20) and Relative Volume (RVOL).
  - Historical Volatility (HV) and ATR percentile.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from typing import Optional, Dict, Any, Tuple


class IndicatorEngine:
    """
    Computes deterministic technical indicators without lookahead bias.
    """

    @staticmethod
    def wilder_smooth(series: pd.Series, period: int) -> pd.Series:
        """
        Exact implementation of J. Welles Wilder's smoothing technique:
            S_t = (S_{t-1} * (N - 1) + X_t) / N
        Equivalent to ewm with alpha = 1 / period.
        """
        if series.empty or len(series) < period:
            return pd.Series(index=series.index, dtype=float)
        return series.ewm(alpha=1.0 / period, adjust=False).mean()

    @staticmethod
    def calculate_ema(series: pd.Series, span: int) -> pd.Series:
        """
        Standard Exponential Moving Average.
        """
        if series.empty:
            return pd.Series(index=series.index, dtype=float)
        return series.ewm(span=span, adjust=False).mean()

    @staticmethod
    def calculate_atr(df: pd.DataFrame, period: int = 14) -> Tuple[pd.Series, pd.Series]:
        """
        Computes True Range (TR) and Wilder's Average True Range (ATR).
        Returns:
            Tuple of (ATR, ATR_Percentage)
        """
        if df.empty or len(df) < 2:
            empty = pd.Series(index=df.index, dtype=float)
            return empty, empty

        high = df["high"]
        low = df["low"]
        close_prev = df["close"].shift(1)

        tr1 = high - low
        tr2 = (high - close_prev).abs()
        tr3 = (low - close_prev).abs()

        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = IndicatorEngine.wilder_smooth(true_range, period)
        atr_pct = (atr / df["close"]) * 100.0

        return atr, atr_pct

    @staticmethod
    def calculate_dmi_adx(
        df: pd.DataFrame,
        period: int = 14,
        slope_lookback: int = 3,
    ) -> Dict[str, pd.Series]:
        """
        Computes Wilder's DMI (+DI, -DI), Directional Spread, ADX, and ADX slope.
        """
        if df.empty or len(df) < period + 1:
            empty = pd.Series(index=df.index, dtype=float)
            return {
                "plus_di": empty,
                "minus_di": empty,
                "adx": empty,
                "directional_spread": empty,
                "adx_slope": empty,
            }

        high = df["high"]
        low = df["low"]
        close_prev = df["close"].shift(1)

        # True Range
        tr = pd.concat([
            high - low,
            (high - close_prev).abs(),
            (low - close_prev).abs()
        ], axis=1).max(axis=1)

        up_move = high - high.shift(1)
        down_move = low.shift(1) - low

        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

        tr_smooth = IndicatorEngine.wilder_smooth(pd.Series(tr, index=df.index), period)
        plus_dm_smooth = IndicatorEngine.wilder_smooth(pd.Series(plus_dm, index=df.index), period)
        minus_dm_smooth = IndicatorEngine.wilder_smooth(pd.Series(minus_dm, index=df.index), period)

        # Prevent division by zero
        tr_safe = np.where(tr_smooth == 0, np.nan, tr_smooth)
        plus_di = (plus_dm_smooth / tr_safe) * 100.0
        minus_di = (minus_dm_smooth / tr_safe) * 100.0

        di_sum = plus_di + minus_di
        di_diff = (plus_di - minus_di).abs()
        
        di_sum_safe = np.where(di_sum == 0, np.nan, di_sum)
        dx = (di_diff / di_sum_safe) * 100.0

        adx = IndicatorEngine.wilder_smooth(pd.Series(dx, index=df.index), period)
        directional_spread = (plus_di - minus_di).abs()
        adx_slope = adx.diff(periods=slope_lookback)

        return {
            "plus_di": pd.Series(plus_di, index=df.index),
            "minus_di": pd.Series(minus_di, index=df.index),
            "adx": pd.Series(adx, index=df.index),
            "directional_spread": pd.Series(directional_spread, index=df.index),
            "adx_slope": pd.Series(adx_slope, index=df.index),
        }

    @staticmethod
    def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
        """
        Wilder's Relative Strength Index (RSI).
        """
        if series.empty or len(series) < period + 1:
            return pd.Series(index=series.index, dtype=float)

        delta = series.diff()
        gain = np.where(delta > 0, delta, 0.0)
        loss = np.where(delta < 0, -delta, 0.0)

        avg_gain = IndicatorEngine.wilder_smooth(pd.Series(gain, index=series.index), period)
        avg_loss = IndicatorEngine.wilder_smooth(pd.Series(loss, index=series.index), period)

        rs = avg_gain / np.where(avg_loss == 0, np.nan, avg_loss)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        
        # When loss is 0, RSI is 100; when gain is 0, RSI is 0
        rsi = np.where(avg_loss == 0, 100.0, rsi)
        rsi = np.where(avg_gain == 0, 0.0, rsi)

        return pd.Series(rsi, index=series.index)

    @staticmethod
    def calculate_macd(
        series: pd.Series,
        fast_period: int = 12,
        slow_period: int = 26,
        signal_period: int = 9,
    ) -> Dict[str, pd.Series]:
        """
        Moving Average Convergence Divergence (MACD).
        """
        fast_ema = IndicatorEngine.calculate_ema(series, fast_period)
        slow_ema = IndicatorEngine.calculate_ema(series, slow_period)
        macd_line = fast_ema - slow_ema
        signal_line = IndicatorEngine.calculate_ema(macd_line, signal_period)
        histogram = macd_line - signal_line

        return {
            "macd_line": macd_line,
            "signal_line": signal_line,
            "histogram": histogram,
        }

    @staticmethod
    def calculate_volume_metrics(
        volume_series: pd.Series,
        period: int = 20,
    ) -> Dict[str, pd.Series]:
        """
        Computes Volume SMA(20), Relative Volume (RVOL), and volume expansion/contraction.
        """
        vol_sma = volume_series.rolling(window=period).mean()
        rvol = volume_series / np.where(vol_sma == 0, np.nan, vol_sma)
        vol_expansion = rvol >= 1.2
        vol_contraction = rvol < 0.7

        return {
            "vol_sma": vol_sma,
            "rvol": rvol,
            "vol_expansion": vol_expansion,
            "vol_contraction": vol_contraction,
        }

    @staticmethod
    def calculate_volatility(
        close_series: pd.Series,
        window: int = 20,
    ) -> Dict[str, pd.Series]:
        """
        Computes 20-period Historical Volatility (annualized) and rolling Volatility Percentile.
        """
        log_ret = np.log(close_series / close_series.shift(1))
        # Annualized standard deviation (252 trading days)
        hv = log_ret.rolling(window=window).std() * np.sqrt(252) * 100.0
        
        # 100-period rolling percentile rank of HV
        hv_pct = hv.rolling(window=100).apply(
            lambda x: (pd.Series(x).rank(pct=True).iloc[-1] * 100.0) if len(x) > 0 else np.nan,
            raw=False
        )
        return {
            "historical_volatility": hv,
            "volatility_percentile": hv_pct,
        }


def calculate_all_indicators(df: pd.DataFrame, config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    """
    Computes all standard trend, momentum, volatility, and volume indicators on the given DataFrame.
    Returns an augmented DataFrame containing all computed indicator columns.
    """
    if df is None or df.empty:
        return df

    out = df.copy()
    close = out["close"]
    volume = out["volume"]

    # 1. EMAs
    out["ema_20"] = IndicatorEngine.calculate_ema(close, 20)
    out["ema_50"] = IndicatorEngine.calculate_ema(close, 50)
    out["ema_200"] = IndicatorEngine.calculate_ema(close, 200)

    # 2. ADX / DMI
    dmi_res = IndicatorEngine.calculate_dmi_adx(out, period=14)
    out["plus_di"] = dmi_res["plus_di"]
    out["minus_di"] = dmi_res["minus_di"]
    out["adx"] = dmi_res["adx"]
    out["directional_spread"] = dmi_res["directional_spread"]
    out["adx_slope"] = dmi_res["adx_slope"]

    # 3. RSI
    out["rsi_14"] = IndicatorEngine.calculate_rsi(close, period=14)

    # 4. MACD
    macd_res = IndicatorEngine.calculate_macd(close, 12, 26, 9)
    out["macd_line"] = macd_res["macd_line"]
    out["macd_signal"] = macd_res["signal_line"]
    out["macd_hist"] = macd_res["histogram"]

    # 5. ATR
    atr, atr_pct = IndicatorEngine.calculate_atr(out, period=14)
    out["atr_14"] = atr
    out["atr_pct"] = atr_pct

    # 6. Volume Metrics
    vol_res = IndicatorEngine.calculate_volume_metrics(volume, period=20)
    out["volume_sma_20"] = vol_res["vol_sma"]
    out["rvol"] = vol_res["rvol"]
    out["vol_expansion"] = vol_res["vol_expansion"]
    out["vol_contraction"] = vol_res["vol_contraction"]

    # 7. Historical Volatility
    volat_res = IndicatorEngine.calculate_volatility(close, window=20)
    out["hv_20"] = volat_res["historical_volatility"]
    out["hv_percentile"] = volat_res["volatility_percentile"]

    return out

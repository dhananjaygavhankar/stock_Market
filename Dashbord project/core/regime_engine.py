"""
Market Regime Classification Engine.
Determines current macro and micro market conditions based on multi-pillar statistical criteria.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd
from core.indicators import (
    calculate_dmi_adx,
    calculate_bollinger_bands,
    calculate_atr,
    calculate_vwap
)

REGIME_TRENDING_BULLISH = "TRENDING_BULLISH"
REGIME_TRENDING_BEARISH = "TRENDING_BEARISH"
REGIME_CHOPPY = "CHOPPY_MEAN_REVERTING"
REGIME_VOLATILITY_BREAKOUT = "VOLATILITY_BREAKOUT"
REGIME_SQUEEZE = "LOW_VOLATILITY_SQUEEZE"

def classify_market_regime(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Classifies market regime from recent OHLCV candle series.
    Returns detailed diagnostics including ADX, DI spread, ATR, and recommended stance.
    """
    if len(df) < 30:
        return {
            "regime": REGIME_CHOPPY,
            "adx": 15.0,
            "plus_di": 20.0,
            "minus_di": 20.0,
            "di_spread": 0.0,
            "atr": 0.05,
            "volume_ratio": 1.0,
            "confidence": 0.50,
            "recommended_strategy": "WAIT / NO_TRADE",
            "description": "Insufficient candle history for confident regime classification."
        }

    # Compute technical metrics
    dmi_df = calculate_dmi_adx(df)
    bb_df = calculate_bollinger_bands(dmi_df)
    atr_series = calculate_atr(df)
    vwap_series = calculate_vwap(df)

    latest = bb_df.iloc[-1]
    prev_20_vol = df["volume"].iloc[-21:-1].mean() if len(df) > 21 else df["volume"].mean()
    vol_ratio = float(latest["volume"] / prev_20_vol) if prev_20_vol > 0 else 1.0

    adx_val = float(latest["adx"])
    p_di = float(latest["plus_di"])
    m_di = float(latest["minus_di"])
    spread = float(latest["di_spread"])
    atr_val = float(atr_series.iloc[-1]) if not atr_series.empty else 0.05
    bandwidth = float(latest["bb_bandwidth"])
    ltp = float(latest["close"])
    vwap = float(vwap_series.iloc[-1])

    # Squeeze detection: bandwidth lower than historical 20-period rolling 25th percentile
    recent_bw = bb_df["bb_bandwidth"].tail(30)
    is_squeeze = bandwidth <= recent_bw.quantile(0.25)

    # Volatility breakout detection: sudden volume surge + candle range expansion
    candle_range = float(latest["high"] - latest["low"])
    is_breakout = (vol_ratio >= 1.4) and (candle_range >= 1.3 * atr_val)

    if is_breakout and adx_val >= 20.0:
        regime = REGIME_VOLATILITY_BREAKOUT
        strategy = "MOMENTUM_BREAKOUT"
        conf = 0.85
        desc = "High volume volatility expansion detected. Favorable for momentum continuation."
    elif is_squeeze and adx_val < 22.0:
        regime = REGIME_SQUEEZE
        strategy = "SQUEEZE_WATCH"
        conf = 0.80
        desc = "Volatility compression inside narrow Bollinger Bandwidth. Breakout imminent."
    elif adx_val >= 22.0 and spread >= 5.0:
        if p_di > m_di and ltp >= vwap:
            regime = REGIME_TRENDING_BULLISH
            strategy = "DMI_TREND_LONG"
            conf = min(0.95, 0.60 + (adx_val / 100.0) + (spread / 100.0))
            desc = f"Strong Bullish Trend. +DI ({p_di:.1f}) > -DI ({m_di:.1f}), ADX={adx_val:.1f}."
        elif m_di > p_di and ltp <= vwap:
            regime = REGIME_TRENDING_BEARISH
            strategy = "DMI_TREND_SHORT"
            conf = min(0.95, 0.60 + (adx_val / 100.0) + (spread / 100.0))
            desc = f"Strong Bearish Trend. -DI ({m_di:.1f}) > +DI ({p_di:.1f}), ADX={adx_val:.1f}."
        else:
            regime = REGIME_CHOPPY
            strategy = "PIVOT_REVERSAL"
            conf = 0.65
            desc = "Directional conflict between price action and VWAP."
    else:
        regime = REGIME_CHOPPY
        strategy = "PIVOT_REVERSAL"
        conf = 0.75
        desc = f"Low directional momentum (ADX: {adx_val:.1f} < 22.0, Spread: {spread:.1f}). Mean-reverting regime."

    return {
        "regime": regime,
        "adx": round(adx_val, 2),
        "plus_di": round(p_di, 2),
        "minus_di": round(m_di, 2),
        "di_spread": round(spread, 2),
        "atr": round(atr_val, 4),
        "volume_ratio": round(vol_ratio, 2),
        "confidence": round(conf, 2),
        "recommended_strategy": strategy,
        "description": desc
    }

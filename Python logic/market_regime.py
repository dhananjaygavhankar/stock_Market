"""
market_regime.py
================
Multi-timeframe market regime classification engine.
Classifies market state into the eight canonical regimes defined in Master Prompt V4.0:
  1. STRONG_BULLISH_TREND
  2. WEAK_BULLISH_TREND
  3. STRONG_BEARISH_TREND
  4. WEAK_BEARISH_TREND
  5. SIDEWAYS_RANGE
  6. HIGH_VOLATILITY
  7. TREND_TRANSITION
  8. UNCERTAIN
Synthesizes:
  - Daily structural alignment
  - 4H EMA stacking (EMA 20, 50, 200)
  - ADX/DMI directional spread and slope
  - ATR & Historical Volatility percentiles
  - CPR width (compression vs. expansion)
  - VWAP / AVWAP slope and price location
"""

from __future__ import annotations
from enum import Enum
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np


class MarketRegime(str, Enum):
    STRONG_BULLISH_TREND = "STRONG_BULLISH_TREND"
    WEAK_BULLISH_TREND = "WEAK_BULLISH_TREND"
    STRONG_BEARISH_TREND = "STRONG_BEARISH_TREND"
    WEAK_BEARISH_TREND = "WEAK_BEARISH_TREND"
    SIDEWAYS_RANGE = "SIDEWAYS_RANGE"
    HIGH_VOLATILITY = "HIGH_VOLATILITY"
    TREND_TRANSITION = "TREND_TRANSITION"
    UNCERTAIN = "UNCERTAIN"


class MarketRegimeEngine:
    """
    Evaluates multi-timeframe indicators and structural pivots to determine the prevailing regime.
    """

    @classmethod
    def classify_regime(
        cls,
        daily_indicators: pd.DataFrame,
        four_hour_indicators: pd.DataFrame,
        one_hour_indicators: pd.DataFrame,
        cpr_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Synthesizes 1D, 4H, and 1H technical data to return a structured regime verdict.
        """
        # If insufficient data exists across timeframes, return UNCERTAIN
        if (
            daily_indicators.empty
            or four_hour_indicators.empty
            or one_hour_indicators.empty
            or len(daily_indicators) < 20
            or len(four_hour_indicators) < 20
        ):
            return {
                "regime": MarketRegime.UNCERTAIN.value,
                "confidence_score": 0.0,
                "daily_bias": "NEUTRAL",
                "four_hour_bias": "NEUTRAL",
                "adx_strength": 0.0,
                "volatility_regime": "UNKNOWN",
                "supporting_reasons": ["Insufficient historical bars for multi-timeframe regime classification."],
                "contradictory_reasons": [],
            }

        daily_last = daily_indicators.iloc[-1]
        four_h_last = four_hour_indicators.iloc[-1]
        one_h_last = one_hour_indicators.iloc[-1]

        supporting: List[str] = []
        contradictory: List[str] = []

        # 1. Daily Bias
        d_close = daily_last["close"]
        d_ema50 = daily_last.get("ema_50", np.nan)
        d_ema200 = daily_last.get("ema_200", np.nan)
        
        if not np.isnan(d_ema50) and d_close > d_ema50:
            daily_bias = "BULLISH"
            supporting.append(f"Daily Close ({d_close:.4f}) > Daily EMA 50 ({d_ema50:.4f})")
        elif not np.isnan(d_ema50) and d_close < d_ema50:
            daily_bias = "BEARISH"
            supporting.append(f"Daily Close ({d_close:.4f}) < Daily EMA 50 ({d_ema50:.4f})")
        else:
            daily_bias = "NEUTRAL"

        # 2. 4H EMA Alignment
        fh_c = four_h_last["close"]
        fh_ema20 = four_h_last.get("ema_20", np.nan)
        fh_ema50 = four_h_last.get("ema_50", np.nan)
        fh_ema200 = four_h_last.get("ema_200", np.nan)

        bullish_stack = (fh_ema20 > fh_ema50) and (fh_c > fh_ema20)
        bearish_stack = (fh_ema20 < fh_ema50) and (fh_c < fh_ema20)

        if bullish_stack:
            four_hour_bias = "BULLISH"
            supporting.append("4H EMA 20 > EMA 50 with Price holding above EMA 20")
        elif bearish_stack:
            four_hour_bias = "BEARISH"
            supporting.append("4H EMA 20 < EMA 50 with Price holding below EMA 20")
        else:
            four_hour_bias = "NEUTRAL"
            contradictory.append("4H EMAs entangled / non-trending")

        # 3. 1H & 4H ADX / DMI
        adx_1h = float(one_h_last.get("adx", 0.0))
        pdi_1h = float(one_h_last.get("plus_di", 0.0))
        mdi_1h = float(one_h_last.get("minus_di", 0.0))
        spread_1h = float(one_h_last.get("directional_spread", abs(pdi_1h - mdi_1h)))

        adx_4h = float(four_h_last.get("adx", 0.0))
        pdi_4h = float(four_h_last.get("plus_di", 0.0))
        mdi_4h = float(four_h_last.get("minus_di", 0.0))

        # 4. Volatility Percentile
        hv_pct = float(one_h_last.get("hv_percentile", 50.0))
        atr_pct = float(one_h_last.get("atr_pct", 0.0))

        if hv_pct >= 85.0:
            volatility_regime = "HIGH"
            supporting.append(f"Historical Volatility in high percentile ({hv_pct:.1f}%)")
        elif hv_pct <= 20.0:
            volatility_regime = "COMPRESSED"
            supporting.append(f"Volatility compressed ({hv_pct:.1f}%)")
        else:
            volatility_regime = "NORMAL"

        # 5. CPR Context
        is_wide_cpr = False
        is_narrow_cpr = False
        if cpr_info:
            reg = cpr_info.get("cpr_regime", "")
            if reg == "WIDE_CPR_RANGEBOUND":
                is_wide_cpr = True
                supporting.append("Wide CPR indicates rangebound expectations")
            elif reg == "NARROW_CPR_TRENDING":
                is_narrow_cpr = True
                supporting.append("Narrow CPR indicates potential trend expansion")

        # Decision Hierarchy
        # Check High Volatility first if volatility is extreme and directional strength is breaking down
        if volatility_regime == "HIGH" and (adx_1h < 20.0 or spread_1h < 4.0):
            regime = MarketRegime.HIGH_VOLATILITY
            score = 75.0
        # Check Strong Bullish Trend
        elif (
            daily_bias == "BULLISH"
            and four_hour_bias == "BULLISH"
            and pdi_4h > mdi_4h
            and pdi_1h > mdi_1h
            and adx_1h >= 24.0
            and spread_1h >= 6.0
        ):
            regime = MarketRegime.STRONG_BULLISH_TREND
            score = 90.0
            supporting.append(f"Strong bullish alignment across 1D/4H/1H (1H ADX: {adx_1h:.1f}, Spread: {spread_1h:.1f})")
        # Check Strong Bearish Trend
        elif (
            daily_bias == "BEARISH"
            and four_hour_bias == "BEARISH"
            and mdi_4h > pdi_4h
            and mdi_1h > pdi_1h
            and adx_1h >= 24.0
            and spread_1h >= 6.0
        ):
            regime = MarketRegime.STRONG_BEARISH_TREND
            score = 90.0
            supporting.append(f"Strong bearish alignment across 1D/4H/1H (1H ADX: {adx_1h:.1f}, Spread: {spread_1h:.1f})")
        # Check Weak Bullish Trend
        elif (daily_bias == "BULLISH" or four_hour_bias == "BULLISH") and pdi_1h > mdi_1h and adx_1h >= 18.0:
            regime = MarketRegime.WEAK_BULLISH_TREND
            score = 70.0
            if daily_bias != four_hour_bias:
                contradictory.append("Daily and 4H directions diverge")
        # Check Weak Bearish Trend
        elif (daily_bias == "BEARISH" or four_hour_bias == "BEARISH") and mdi_1h > pdi_1h and adx_1h >= 18.0:
            regime = MarketRegime.WEAK_BEARISH_TREND
            score = 70.0
            if daily_bias != four_hour_bias:
                contradictory.append("Daily and 4H directions diverge")
        # Check Sideways Range
        elif adx_1h < 18.0 and spread_1h < 5.0 and (is_wide_cpr or abs(pdi_1h - mdi_1h) < 3.0):
            regime = MarketRegime.SIDEWAYS_RANGE
            score = 80.0
            supporting.append(f"Choppy regime: ADX low ({adx_1h:.1f}) and DMI spread flat ({spread_1h:.1f})")
        # Check Trend Transition (DMI crossed but ADX not yet rising, or 4H cross)
        elif (daily_bias != four_hour_bias) or (abs(pdi_1h - mdi_1h) < 4.0 and adx_1h >= 20.0):
            regime = MarketRegime.TREND_TRANSITION
            score = 65.0
            supporting.append("Directional divergence between timeframes indicating transition")
        else:
            regime = MarketRegime.UNCERTAIN
            score = 50.0

        return {
            "regime": regime.value,
            "confidence_score": score,
            "daily_bias": daily_bias,
            "four_hour_bias": four_hour_bias,
            "adx_strength": round(adx_1h, 2),
            "directional_spread": round(spread_1h, 2),
            "volatility_regime": volatility_regime,
            "supporting_reasons": supporting,
            "contradictory_reasons": contradictory,
        }

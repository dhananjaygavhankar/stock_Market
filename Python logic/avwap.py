"""
avwap.py
========
Event-Anchored Volume Weighted Average Price (AVWAP) and Session VWAP.
Adheres strictly to the formula:
    AVWAP = sum(Typical Price * Volume) / sum(Volume)
    Typical Price = (High + Low + Close) / 3
Supports:
  - Daily Session VWAP
  - Weekly AVWAP
  - Swing-High Anchored AVWAP
  - Swing-Low Anchored AVWAP
  - Custom Event / Timestamp Anchored AVWAP
  - Standard Deviation Volatility Bands (+/- 1 SD, +/- 2 SD)
  - Distance from AVWAP and slope tracking
"""

from __future__ import annotations
from typing import Dict, Any, Optional, Tuple
import pandas as pd
import numpy as np


class AVWAPEngine:
    """
    Computes Session VWAP and Event-Anchored VWAP lines without future-looking assumptions.
    """

    @staticmethod
    def calculate_session_vwap(df: pd.DataFrame) -> pd.Series:
        """
        Computes standard intraday VWAP resetting at each day's session open.
        """
        if df.empty:
            return pd.Series(index=df.index, dtype=float)

        tp = (df["high"] + df["low"] + df["close"]) / 3.0
        pv = tp * df["volume"]

        # Group by calendar date in IST
        date_group = df.index.date
        cum_pv = pv.groupby(date_group).cumsum()
        cum_vol = df["volume"].groupby(date_group).cumsum()

        vwap = cum_pv / np.where(cum_vol == 0, np.nan, cum_vol)
        return pd.Series(vwap, index=df.index)

    @staticmethod
    def calculate_anchored_vwap(
        df: pd.DataFrame,
        anchor_timestamp: pd.Timestamp,
        calc_bands: bool = True,
    ) -> Dict[str, pd.Series]:
        """
        Computes AVWAP starting from an explicit anchor timestamp.
        Bars prior to anchor_timestamp return NaN.
        """
        if df.empty:
            empty = pd.Series(index=df.index, dtype=float)
            return {"avwap": empty, "upper_1sd": empty, "lower_1sd": empty, "upper_2sd": empty, "lower_2sd": empty}

        # Filter from anchor onward
        mask = df.index >= anchor_timestamp
        sub_df = df[mask]

        if sub_df.empty:
            empty = pd.Series(index=df.index, dtype=float)
            return {"avwap": empty, "upper_1sd": empty, "lower_1sd": empty, "upper_2sd": empty, "lower_2sd": empty}

        tp = (sub_df["high"] + sub_df["low"] + sub_df["close"]) / 3.0
        pv = tp * sub_df["volume"]
        vol = sub_df["volume"]

        cum_pv = pv.cumsum()
        cum_vol = vol.cumsum()

        avwap_sub = cum_pv / np.where(cum_vol == 0, np.nan, cum_vol)

        avwap_full = pd.Series(index=df.index, dtype=float)
        avwap_full.loc[mask] = avwap_sub

        upper_1sd = pd.Series(index=df.index, dtype=float)
        lower_1sd = pd.Series(index=df.index, dtype=float)
        upper_2sd = pd.Series(index=df.index, dtype=float)
        lower_2sd = pd.Series(index=df.index, dtype=float)

        if calc_bands:
            # Variance = sum(vol * (tp - avwap)^2) / cum_vol
            sq_diff = (tp - avwap_sub) ** 2
            cum_sq_diff_pv = (vol * sq_diff).cumsum()
            variance = cum_sq_diff_pv / np.where(cum_vol == 0, np.nan, cum_vol)
            sd = np.sqrt(variance)

            upper_1sd.loc[mask] = avwap_sub + sd
            lower_1sd.loc[mask] = avwap_sub - sd
            upper_2sd.loc[mask] = avwap_sub + (2.0 * sd)
            lower_2sd.loc[mask] = avwap_sub - (2.0 * sd)

        return {
            "avwap": avwap_full,
            "upper_1sd": upper_1sd,
            "lower_1sd": lower_1sd,
            "upper_2sd": upper_2sd,
            "lower_2sd": lower_2sd,
        }

    @classmethod
    def calculate_swing_anchored_vwap(
        cls,
        df: pd.DataFrame,
        lookback: int = 50,
        anchor_type: str = "high",
    ) -> Tuple[Optional[pd.Timestamp], Dict[str, pd.Series]]:
        """
        Finds the swing high or swing low within the lookback window and computes AVWAP anchored to it.
        """
        if df.empty or len(df) < lookback:
            empty = pd.Series(index=df.index, dtype=float)
            return None, {"avwap": empty, "upper_1sd": empty, "lower_1sd": empty, "upper_2sd": empty, "lower_2sd": empty}

        recent_slice = df.tail(lookback)
        if anchor_type.lower() == "high":
            anchor_ts = recent_slice["high"].idxmax()
        else:
            anchor_ts = recent_slice["low"].idxmin()

        res = cls.calculate_anchored_vwap(df, anchor_ts)
        return anchor_ts, res

    @staticmethod
    def get_avwap_metrics(price: float, avwap_val: float, avwap_prev: float) -> Dict[str, Any]:
        """
        Extracts distance, relative position, and slope for strategy evaluation.
        """
        if np.isnan(avwap_val) or avwap_val == 0:
            return {
                "available": False,
                "distance_points": None,
                "distance_pct": None,
                "slope": None,
                "position": "UNKNOWN",
            }

        dist_pts = price - avwap_val
        dist_pct = (dist_pts / avwap_val) * 100.0
        slope = avwap_val - avwap_prev if not np.isnan(avwap_prev) else 0.0

        if dist_pts > 0:
            position = "ABOVE_AVWAP"
        elif dist_pts < 0:
            position = "BELOW_AVWAP"
        else:
            position = "AT_AVWAP"

        return {
            "available": True,
            "avwap": round(avwap_val, 4),
            "distance_points": round(dist_pts, 4),
            "distance_pct": round(dist_pct, 4),
            "slope": round(slope, 6),
            "position": position,
        }

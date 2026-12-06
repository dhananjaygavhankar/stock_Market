"""
pivots.py
=========
Classical Floor Pivots, Central Pivot Range (CPR), and Fibonacci Pivots.
All calculations use strictly completed previous-session bars to guarantee zero lookahead bias.
Supports Daily and Weekly structural reference levels.
"""

from __future__ import annotations
from typing import Dict, Any, Optional
import pandas as pd
import numpy as np


class PivotEngine:
    """
    Computes floor pivots, CPR, and Fibonacci structural price boundaries.
    """

    @staticmethod
    def calculate_floor_pivots(high: float, low: float, close: float) -> Dict[str, float]:
        """
        Computes Standard Classical Floor Pivots (P, R1, R2, R3, S1, S2, S3).
        """
        p = (high + low + close) / 3.0
        r1 = (2.0 * p) - low
        s1 = (2.0 * p) - high
        r2 = p + (high - low)
        s2 = p - (high - low)
        r3 = high + 2.0 * (p - low)
        s3 = low - 2.0 * (high - p)

        return {
            "p": round(p, 4),
            "r1": round(r1, 4),
            "s1": round(s1, 4),
            "r2": round(r2, 4),
            "s2": round(s2, 4),
            "r3": round(r3, 4),
            "s3": round(s3, 4),
        }

    @staticmethod
    def calculate_cpr(high: float, low: float, close: float) -> Dict[str, Any]:
        """
        Computes Central Pivot Range (Pivot, TC, BC, Width, Width %).
        """
        pivot = (high + low + close) / 3.0
        bc = (high + low) / 2.0
        tc = (2.0 * pivot) - bc
        
        # Ensure tc and bc relationship (TC can be above or below BC depending on close)
        top = max(tc, bc)
        bottom = min(tc, bc)
        cpr_width = abs(tc - bc)
        cpr_width_pct = (cpr_width / pivot) * 100.0 if pivot > 0 else 0.0

        # Regime classification based on CPR width
        if cpr_width_pct < 0.05:
            regime = "NARROW_CPR_TRENDING"
        elif cpr_width_pct > 0.15:
            regime = "WIDE_CPR_RANGEBOUND"
        else:
            regime = "AVERAGE_CPR_NORMAL"

        return {
            "pivot": round(pivot, 4),
            "tc": round(top, 4),
            "bc": round(bottom, 4),
            "cpr_width": round(cpr_width, 4),
            "cpr_width_pct": round(cpr_width_pct, 4),
            "cpr_regime": regime,
        }

    @staticmethod
    def calculate_fibonacci_pivots(high: float, low: float, close: float) -> Dict[str, float]:
        """
        Computes Fibonacci Pivot levels.
        """
        p = (high + low + close) / 3.0
        rng = high - low
        r1 = p + (0.382 * rng)
        s1 = p - (0.382 * rng)
        r2 = p + (0.618 * rng)
        s2 = p - (0.618 * rng)
        r3 = p + (1.000 * rng)
        s3 = p - (1.000 * rng)

        return {
            "fib_p": round(p, 4),
            "fib_r1": round(r1, 4),
            "fib_s1": round(s1, 4),
            "fib_r2": round(r2, 4),
            "fib_s2": round(s2, 4),
            "fib_r3": round(r3, 4),
            "fib_s3": round(s3, 4),
        }

    @classmethod
    def get_latest_pivots(
        cls,
        daily_df: pd.DataFrame,
        weekly_df: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """
        Extracts the most recent completed Daily and Weekly pivots.
        Uses completed previous session (iloc[-1] of completed bars).
        """
        if daily_df is None or daily_df.empty:
            return {}

        prev_daily = daily_df.iloc[-1]
        dh = float(prev_daily["high"])
        dl = float(prev_daily["low"])
        dc = float(prev_daily["close"])

        daily_floor = cls.calculate_floor_pivots(dh, dl, dc)
        daily_cpr = cls.calculate_cpr(dh, dl, dc)
        daily_fib = cls.calculate_fibonacci_pivots(dh, dl, dc)

        result: Dict[str, Any] = {
            "daily_date": str(daily_df.index[-1].date()),
            "daily_high": dh,
            "daily_low": dl,
            "daily_close": dc,
            "daily_floor": daily_floor,
            "daily_cpr": daily_cpr,
            "daily_fib": daily_fib,
        }

        if weekly_df is not None and not weekly_df.empty:
            prev_weekly = weekly_df.iloc[-1]
            wh = float(prev_weekly["high"])
            wl = float(prev_weekly["low"])
            wc = float(prev_weekly["close"])
            result["weekly_date"] = str(weekly_df.index[-1].date())
            result["weekly_floor"] = cls.calculate_floor_pivots(wh, wl, wc)
            result["weekly_cpr"] = cls.calculate_cpr(wh, wl, wc)

        return result

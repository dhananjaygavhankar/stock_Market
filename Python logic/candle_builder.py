"""
candle_builder.py
=================
Multi-timeframe OHLCV resampling engine adhering strictly to Asia/Kolkata
exchange sessions without cross-session leakage or lookahead bias.
Supports standard timeframes:
  - 15M (Entry refinement)
  - 1H  (Setup confirmation)
  - 4H  (Positional trend & market structure)
  - 1D  (Major trend & structural context)
"""

from __future__ import annotations
import logging
from typing import Dict, Optional, List
from zoneinfo import ZoneInfo
import pandas as pd
import numpy as np

try:
    from .data_validation import DataValidator, IST_TZ
except ImportError:
    from data_validation import DataValidator, IST_TZ

logger = logging.getLogger("AnalyticsEngine.CandleBuilder")


class CandleBuilder:
    """
    Constructs multi-timeframe candle bundles from granular 1-minute or raw base bars.
    """

    TIMEFRAME_MAP = {
        "15m": "15min",
        "15M": "15min",
        "1h": "1h",
        "1H": "1h",
        "4h": "4h",
        "4H": "4h",
        "1d": "1D",
        "1D": "1D",
        "D": "1D",
    }

    TIMEFRAME_MINUTES = {
        "15m": 15,
        "15M": 15,
        "1h": 60,
        "1H": 60,
        "4h": 240,
        "4H": 240,
        "1d": 480,  # CDS session is 8 hours = 480 min
        "1D": 480,
    }

    def __init__(self, instrument_type: str = "CDS"):
        self.validator = DataValidator(instrument_type=instrument_type)
        self.instrument_type = instrument_type

    def resample_to_timeframe(
        self,
        df_1m: pd.DataFrame,
        timeframe: str,
        complete_only: bool = True,
        current_time: Optional[pd.Timestamp] = None,
    ) -> pd.DataFrame:
        """
        Resamples validated base 1-minute data into the target timeframe.
        Aggregates within each calendar date to prevent overnight blending.
        """
        if df_1m is None or df_1m.empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "is_complete"])

        # Ensure index is sorted and timezone-aware IST
        clean_df, _ = self.validator.validate_ohlcv(
            df_1m,
            drop_incomplete=False,
            enforce_session=True
        )
        if clean_df.empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "is_complete"])

        tf_rule = self.TIMEFRAME_MAP.get(timeframe)
        if not tf_rule:
            raise ValueError(f"Unsupported timeframe: {timeframe}. Supported: {list(self.TIMEFRAME_MAP.keys())}")

        # For 1D candles, group directly by date
        s_start = self.validator.session_info["start"]
        s_end = self.validator.session_info["end"]

        if tf_rule == "1D":
            grouped = clean_df.groupby(clean_df.index.date)
            agg_dict = {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }
            if "oi" in clean_df.columns:
                agg_dict["oi"] = "last"

            daily_df = grouped.agg(agg_dict)
            # Create timestamp at session open (e.g., 09:00 IST) and track exact session close
            dates_list = list(daily_df.index)
            daily_df.index = [
                pd.Timestamp.combine(d, s_start).tz_localize(IST_TZ) for d in dates_list
            ]
            daily_df["close_timestamp"] = [
                pd.Timestamp.combine(d, s_end).tz_localize(IST_TZ) for d in dates_list
            ]
            now_ist = current_time or pd.Timestamp.now(tz=IST_TZ)
            if now_ist.tzinfo is None:
                now_ist = now_ist.tz_localize(IST_TZ)
            else:
                now_ist = now_ist.tz_convert(IST_TZ)

            daily_df["is_complete"] = now_ist >= daily_df["close_timestamp"]

            if complete_only:
                daily_df = daily_df[daily_df["is_complete"]]

            return daily_df

        # Intraday resampling (15m, 1h, 4h)
        # Anchor each day's resampling origin to session start so 4H/1H/15M align to exchange hours
        tf_mins = self.TIMEFRAME_MINUTES.get(timeframe, 15)
        days = []
        for date_val, day_group in clean_df.groupby(clean_df.index.date):
            day_origin = pd.Timestamp.combine(date_val, s_start).tz_localize(IST_TZ)
            day_end = pd.Timestamp.combine(date_val, s_end).tz_localize(IST_TZ)
            resampler = day_group.resample(tf_rule, closed="left", label="left", origin=day_origin)
            agg_dict = {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }
            if "oi" in day_group.columns:
                agg_dict["oi"] = "last"

            resampled = resampler.agg(agg_dict).dropna(subset=["open", "close"])
            if not resampled.empty:
                # Bar closes at min(open + tf_mins, exchange session end)
                expected_close = resampled.index + pd.Timedelta(minutes=tf_mins)
                resampled["close_timestamp"] = expected_close.where(expected_close <= day_end, day_end)
                days.append(resampled)

        if not days:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "close_timestamp", "is_complete"])

        resampled_df = pd.concat(days).sort_index()

        # Mark completeness
        now_ist = current_time or pd.Timestamp.now(tz=IST_TZ)
        if now_ist.tzinfo is None:
            now_ist = now_ist.tz_localize(IST_TZ)
        else:
            now_ist = now_ist.tz_convert(IST_TZ)

        resampled_df["is_complete"] = now_ist >= resampled_df["close_timestamp"]

        if complete_only:
            resampled_df = resampled_df[resampled_df["is_complete"]]

        return resampled_df

    def build_multitimeframe_bundle(
        self,
        df_1m: pd.DataFrame,
        current_time: Optional[pd.Timestamp] = None,
        complete_only: bool = True,
    ) -> Dict[str, pd.DataFrame]:
        """
        Builds synchronized multi-timeframe dictionary:
        {
            "1D": Daily DataFrame (Major trend context),
            "4H": 4-Hour DataFrame (Positional trend),
            "1H": 1-Hour DataFrame (Setup confirmation),
            "15M": 15-Minute DataFrame (Entry refinement)
        }
        """
        bundle: Dict[str, pd.DataFrame] = {}
        for tf in ["1D", "4H", "1H", "15M"]:
            bundle[tf] = self.resample_to_timeframe(
                df_1m=df_1m,
                timeframe=tf,
                complete_only=complete_only,
                current_time=current_time,
            )
            logger.info("Constructed %s candle dataset with %d bars.", tf, len(bundle[tf]))
        return bundle

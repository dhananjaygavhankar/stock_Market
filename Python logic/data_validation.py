"""
data_validation.py
==================
Robust OHLCV data validation and sanitization engine.
Enforces:
  - Timezone-aware 'Asia/Kolkata' timestamps.
  - Exchange session bounds (e.g., CDS 09:00 - 17:00 IST; Equity 09:15 - 15:30 IST).
  - Mathematical integrity (high >= low, high >= open/close, low <= open/close, volume >= 0).
  - Detection and handling of incomplete (unclosed) candles.
  - Strict monotonic time ordering, deduplication, and gap identification.
  - Complete prevention of lookahead bias.
"""

from __future__ import annotations
import logging
from datetime import datetime, time
from typing import Optional, Tuple, Dict, Any, List
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

logger = logging.getLogger("AnalyticsEngine.DataValidation")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

IST_TZ = ZoneInfo("Asia/Kolkata")

# Standard Exchange Session Timings (Asia/Kolkata)
SESSION_TIMINGS: Dict[str, Dict[str, time]] = {
    "CDS": {"start": time(9, 0), "end": time(17, 0)},       # Currency Derivatives (USDINR)
    "NSE_EQUITY": {"start": time(9, 15), "end": time(15, 30)},
    "MCX": {"start": time(9, 0), "end": time(23, 30)},
}

REQUIRED_COLUMNS = ["open", "high", "low", "close", "volume"]


class DataValidationError(Exception):
    """Raised when critical data validation fails."""
    pass


class DataValidator:
    """
    Validates, sanitizes, and prepares raw market data for downstream quantitative processing.
    """

    def __init__(self, instrument_type: str = "CDS", enforce_session: bool = True):
        self.instrument_type = instrument_type.upper()
        self.enforce_session = enforce_session
        self.session_info = SESSION_TIMINGS.get(self.instrument_type, SESSION_TIMINGS["CDS"])

    @staticmethod
    def ensure_ist_timestamp(ts: Any) -> pd.Timestamp:
        """
        Converts any timestamp representation into a timezone-aware Asia/Kolkata pd.Timestamp.
        """
        if pd.isna(ts):
            raise DataValidationError("Timestamp cannot be null/NaN.")
        
        parsed = pd.to_datetime(ts)
        if parsed.tzinfo is None:
            # Localize naive timestamp to IST
            parsed = parsed.tz_localize(IST_TZ)
        else:
            # Convert existing timezone to IST
            parsed = parsed.tz_convert(IST_TZ)
        return parsed

    def validate_ohlcv(
        self,
        df: pd.DataFrame,
        current_time: Optional[datetime] = None,
        drop_incomplete: bool = True,
        expected_timeframe_minutes: Optional[int] = None,
        enforce_session: Optional[bool] = None,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Full validation pipeline for OHLCV DataFrame.

        Returns:
            Tuple of (sanitized_dataframe, validation_report_dict)
        """
        if df is None or df.empty:
            raise DataValidationError("Input DataFrame is empty or None.")

        session_check = self.enforce_session if enforce_session is None else enforce_session

        report: Dict[str, Any] = {
            "initial_rows": len(df),
            "final_rows": 0,
            "dropped_duplicates": 0,
            "dropped_session_outliers": 0,
            "dropped_incomplete": 0,
            "detected_price_anomalies": 0,
            "is_valid": True,
            "warnings": [],
        }

        clean_df = df.copy()

        # 1. Normalize column names to lowercase
        clean_df.columns = [str(c).strip().lower() for c in clean_df.columns]

        # 2. Check and establish datetime index / timestamp column
        if "timestamp" in clean_df.columns:
            clean_df["timestamp"] = clean_df["timestamp"].apply(self.ensure_ist_timestamp)
            clean_df = clean_df.set_index("timestamp")
        elif isinstance(clean_df.index, pd.DatetimeIndex):
            if clean_df.index.tz is None:
                clean_df.index = clean_df.index.tz_localize(IST_TZ)
            else:
                clean_df.index = clean_df.index.tz_convert(IST_TZ)
        else:
            raise DataValidationError("DataFrame must contain a 'timestamp' column or DatetimeIndex.")

        # 3. Verify essential OHLCV columns exist
        missing_cols = [c for c in REQUIRED_COLUMNS if c not in clean_df.columns]
        if missing_cols:
            raise DataValidationError(f"Missing required columns: {missing_cols}")

        # 4. Cast to float64 and handle non-numeric data
        for c in REQUIRED_COLUMNS:
            clean_df[c] = pd.to_numeric(clean_df[c], errors="coerce")
            null_count = clean_df[c].isna().sum()
            if null_count > 0:
                report["warnings"].append(f"Dropped {null_count} rows with NaN values in {c}.")
                clean_df = clean_df.dropna(subset=[c])

        if clean_df.empty:
            raise DataValidationError("DataFrame became empty after dropping NaNs.")

        # 5. Deduplicate timestamps (keep the latest/last updated)
        orig_len = len(clean_df)
        clean_df = clean_df[~clean_df.index.duplicated(keep="last")]
        report["dropped_duplicates"] = orig_len - len(clean_df)

        # 6. Sort strictly ascending by timestamp (no lookahead / time travel)
        clean_df = clean_df.sort_index()

        # 7. Mathematical Price Consistency Checks
        # High must be >= Open, Close, Low
        # Low must be <= Open, Close, High
        # Prices must be strictly positive (> 0)
        # Volume must be >= 0
        invalid_high = (clean_df["high"] < clean_df["low"]) | \
                       (clean_df["high"] < clean_df["open"]) | \
                       (clean_df["high"] < clean_df["close"])
        invalid_low = (clean_df["low"] > clean_df["open"]) | \
                      (clean_df["low"] > clean_df["close"])
        invalid_price = (clean_df["open"] <= 0) | (clean_df["close"] <= 0)
        invalid_volume = clean_df["volume"] < 0

        anomaly_mask = invalid_high | invalid_low | invalid_price | invalid_volume
        anomaly_count = int(anomaly_mask.sum())
        report["detected_price_anomalies"] = anomaly_count

        if anomaly_count > 0:
            report["warnings"].append(f"Found {anomaly_count} rows violating mathematical OHLC rules. Pruning anomalies.")
            clean_df = clean_df[~anomaly_mask]

        if clean_df.empty:
            raise DataValidationError("DataFrame empty after removing price anomalies.")

        # 8. Exchange Session Filter (if enforced)
        if session_check:
            s_start = self.session_info["start"]
            s_end = self.session_info["end"]

            # Keep only Monday(0) through Friday(4)
            weekday_mask = clean_df.index.day_of_week < 5

            # Daily bars often carry 00:00:00 timestamps; bypass intraday clock bounds for daily equity series
            times = clean_df.index.time
            is_daily_midnight = bool((pd.Series(times) == time(0, 0)).all())
            if is_daily_midnight and self.instrument_type == "NSE_EQUITY":
                session_mask = weekday_mask
            else:
                time_mask = (times >= s_start) & (times <= s_end)
                session_mask = weekday_mask & time_mask
            
            outliers = int((~session_mask).sum())
            if outliers > 0:
                report["dropped_session_outliers"] = outliers
                report["warnings"].append(f"Filtered {outliers} bars outside {self.instrument_type} session ({s_start}-{s_end} Mon-Fri).")
                clean_df = clean_df[session_mask]

        # 9. Incomplete Candle Handling
        if drop_incomplete and expected_timeframe_minutes is not None and not clean_df.empty:
            now_ist = current_time or datetime.now(IST_TZ)
            if now_ist.tzinfo is None:
                now_ist = now_ist.replace(tzinfo=IST_TZ)
            else:
                now_ist = now_ist.astimezone(IST_TZ)

            latest_candle_time = clean_df.index[-1]
            candle_close_time = latest_candle_time + pd.Timedelta(minutes=expected_timeframe_minutes)

            # If current time has not yet passed candle close time, bar is incomplete
            if now_ist < candle_close_time:
                clean_df = clean_df.iloc[:-1]
                report["dropped_incomplete"] = 1
                report["warnings"].append(
                    f"Dropped active unclosed candle at {latest_candle_time} (Current: {now_ist}, Closes: {candle_close_time})."
                )

        report["final_rows"] = len(clean_df)
        if clean_df.empty:
            report["is_valid"] = False
            report["warnings"].append("No valid bars remain after all validation stages.")
            return clean_df, report

        return clean_df, report

    @staticmethod
    def identify_gaps(df: pd.DataFrame, expected_delta: pd.Timedelta) -> List[Dict[str, Any]]:
        """
        Identifies missing bars or abnormal timestamp jumps.
        """
        if len(df) < 2:
            return []
        
        diffs = df.index.to_series().diff()
        gaps = diffs[diffs > expected_delta]
        
        gap_records = []
        for ts, delta in gaps.items():
            gap_records.append({
                "gap_end": ts,
                "duration": str(delta),
                "multiplier": delta / expected_delta,
            })
        return gap_records

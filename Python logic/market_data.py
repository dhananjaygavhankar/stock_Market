"""
market_data.py
==============
Central market data store and access layer.
Enforces:
  - Strict analytical separation: Read-only data access (cannot authorize or submit live orders).
  - Temporal consistency: Point-in-time filtering (as_of timestamp prevents lookahead bias).
  - Multi-timeframe retrieval: 1D, 4H, 1H, 15M candles.
  - Multi-source ingestion: CSV, SQLite (market_data.db), or direct DataFrame.
"""

from __future__ import annotations
import logging
import sqlite3
from typing import Dict, Optional, Any, List
from zoneinfo import ZoneInfo
import pandas as pd

try:
    from .data_validation import DataValidator, IST_TZ
    from .candle_builder import CandleBuilder
except ImportError:
    from data_validation import DataValidator, IST_TZ
    from candle_builder import CandleBuilder

logger = logging.getLogger("AnalyticsEngine.MarketData")


class MarketDataStore:
    """
    In-memory and persistent market data manager.
    Guarantees no future-looking data leakage during backtesting and live observation.
    """

    def __init__(self, instrument: str = "USDINR26DECFUT", instrument_type: str = "CDS"):
        self.instrument = instrument
        self.instrument_type = instrument_type
        self.validator = DataValidator(instrument_type=instrument_type)
        self.candle_builder = CandleBuilder(instrument_type=instrument_type)
        
        # Raw 1-minute historical data cache
        self._raw_1m: Optional[pd.DataFrame] = None
        # Multi-timeframe processed bars
        self._tf_bundle: Dict[str, pd.DataFrame] = {
            "1D": pd.DataFrame(),
            "4H": pd.DataFrame(),
            "1H": pd.DataFrame(),
            "15M": pd.DataFrame(),
        }
        self._latest_quote: Dict[str, Any] = {}

    def load_from_dataframe(self, df_1m: pd.DataFrame, complete_only: bool = True) -> None:
        """
        Loads raw 1m data and generates multi-timeframe bundle.
        """
        validated_df, report = self.validator.validate_ohlcv(
            df_1m,
            drop_incomplete=False,
            enforce_session=True
        )
        if not report["is_valid"] or validated_df.empty:
            raise ValueError(f"Invalid market data provided: {report['warnings']}")

        self._raw_1m = validated_df
        self._tf_bundle = self.candle_builder.build_multitimeframe_bundle(
            self._raw_1m,
            complete_only=complete_only
        )
        if not self._raw_1m.empty:
            latest_bar = self._raw_1m.iloc[-1]
            self._latest_quote = {
                "instrument": self.instrument,
                "timestamp": self._raw_1m.index[-1].isoformat(),
                "ltp": float(latest_bar["close"]),
                "open": float(latest_bar["open"]),
                "high": float(latest_bar["high"]),
                "low": float(latest_bar["low"]),
                "close": float(latest_bar["close"]),
                "volume": int(latest_bar["volume"]),
            }
        logger.info("Successfully ingested %d 1-min bars for %s.", len(self._raw_1m), self.instrument)

    def load_from_csv(self, file_path: str, complete_only: bool = True) -> None:
        """
        Reads CSV file containing timestamp, open, high, low, close, volume.
        """
        df = pd.read_csv(file_path)
        self.load_from_dataframe(df, complete_only=complete_only)

    def load_from_sqlite(
        self,
        db_path: str,
        table_name: str = "ohlcv_1m",
        complete_only: bool = True,
        symbol: Optional[str] = None,
        timeframe: Optional[str] = None,
    ) -> None:
        """
        Loads data from an SQLite database (`ohlcv_1m` or Dashboard's `candles` table).
        """
        with sqlite3.connect(db_path) as conn:
            tables = {
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            target_table = table_name if table_name in tables else ("candles" if "candles" in tables else table_name)
            clauses = []
            params: List[Any] = []
            if symbol and target_table == "candles":
                clauses.append("symbol = ?")
                params.append(symbol)
            if timeframe and target_table == "candles":
                clauses.append("timeframe = ?")
                params.append(timeframe)
            where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
            query = f"SELECT * FROM {target_table}{where_sql} ORDER BY timestamp ASC"
            df = pd.read_sql_query(query, conn, params=params)
        self.load_from_dataframe(df, complete_only=complete_only)

    def update_quote(self, quote_data: Dict[str, Any]) -> None:
        """
        Updates the latest active market quote (e.g., from Kite tick / quote).
        """
        self._latest_quote = {
            "instrument": quote_data.get("instrument", self.instrument),
            "timestamp": quote_data.get("timestamp", pd.Timestamp.now(tz=IST_TZ).isoformat()),
            "ltp": float(quote_data.get("ltp", quote_data.get("last_price", 0.0))),
            "open": float(quote_data.get("open", 0.0)),
            "high": float(quote_data.get("high", 0.0)),
            "low": float(quote_data.get("low", 0.0)),
            "close": float(quote_data.get("close", quote_data.get("ltp", 0.0))),
            "volume": int(quote_data.get("volume", 0)),
            "buy_quantity": int(quote_data.get("buy_quantity", 0)),
            "sell_quantity": int(quote_data.get("sell_quantity", 0)),
        }

    def get_bars(
        self,
        timeframe: str,
        as_of: Optional[pd.Timestamp] = None,
        count: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Retrieves historical bars for a timeframe up to an exact point-in-time (as_of).
        Prevents lookahead bias by strictly filtering out bars whose timestamp > as_of.
        """
        norm_tf = self.candle_builder.TIMEFRAME_MAP.get(timeframe, timeframe)
        # Find matching key in bundle
        target_df = None
        for k in ["1D", "4H", "1H", "15M"]:
            if self.candle_builder.TIMEFRAME_MAP.get(k) == norm_tf or k.upper() == timeframe.upper():
                target_df = self._tf_bundle.get(k)
                break

        if target_df is None or target_df.empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "is_complete"])

        # Apply point-in-time constraint (only bars fully closed by as_of)
        if as_of is not None:
            as_of_ist = self.validator.ensure_ist_timestamp(as_of)
            if "close_timestamp" in target_df.columns:
                filtered = target_df[target_df["close_timestamp"] <= as_of_ist]
            else:
                filtered = target_df[target_df.index <= as_of_ist]
        else:
            filtered = target_df

        if count is not None and count > 0:
            return filtered.tail(count).copy()
        return filtered.copy()

    def get_multitimeframe_snapshot(
        self,
        as_of: Optional[pd.Timestamp] = None,
        counts: Optional[Dict[str, int]] = None,
    ) -> Dict[str, pd.DataFrame]:
        """
        Retrieves synchronized point-in-time snapshot for all timeframes: 1D, 4H, 1H, 15M.
        """
        default_counts = {"1D": 100, "4H": 100, "1H": 120, "15M": 150}
        req_counts = counts or default_counts

        snapshot = {}
        for tf in ["1D", "4H", "1H", "15M"]:
            snapshot[tf] = self.get_bars(
                timeframe=tf,
                as_of=as_of,
                count=req_counts.get(tf, 100),
            )
        return snapshot

    def get_latest_quote(self) -> Dict[str, Any]:
        """
        Returns the latest recorded quote data.
        """
        return self._latest_quote.copy()

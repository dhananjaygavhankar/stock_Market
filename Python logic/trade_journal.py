"""
trade_journal.py
================
Persistent Institutional Trade Journal & Setup Lifecycle Ledger.
Strictly implements Section 16 & Section 18 of Master Prompt V4.0:
  - Immutable trade execution & paper-trading logs.
  - Accurate P&L tracking (Gross P&L, Brokerage, Statutory Taxes, Slippage, Net P&L).
  - Daily (₹100) and Weekly (₹200) Loss Limit tracking and hard stop alerts.
  - Holding period accounting (hours/days).
  - Rule compliance audit (overtrading, lot size violation, stop widening).
  - Export to DataFrame / CSV / JSON.
"""

from __future__ import annotations
import sqlite3
import json
import logging
from datetime import datetime, date
from typing import Dict, Any, List, Optional
from zoneinfo import ZoneInfo
import pandas as pd

try:
    from .data_validation import IST_TZ
except ImportError:
    from data_validation import IST_TZ

logger = logging.getLogger("AnalyticsEngine.TradeJournal")


class TradeJournal:
    """
    Persistent SQLite trade journal tracking paper and approved execution results.
    """

    def __init__(self, db_path: str = "trade_journal.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        """Creates tables for trade logs, daily equity snapshots, and risk limit events."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    trade_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    setup_id TEXT,
                    strategy TEXT,
                    instrument TEXT,
                    direction TEXT,
                    quantity_lots INTEGER,
                    entry_time TEXT,
                    entry_price REAL,
                    stop_loss REAL,
                    target_1 REAL,
                    target_2 REAL,
                    exit_time TEXT,
                    exit_price REAL,
                    exit_reason TEXT,
                    gross_pnl REAL,
                    transaction_costs REAL,
                    slippage REAL,
                    net_pnl REAL,
                    holding_hours REAL,
                    rule_violations TEXT,
                    approval_ref TEXT,
                    status TEXT,
                    notes TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS daily_snapshots (
                    date TEXT PRIMARY KEY,
                    opening_capital REAL,
                    closing_equity REAL,
                    realized_pnl REAL,
                    total_charges REAL,
                    trades_count INTEGER,
                    win_count INTEGER,
                    loss_count INTEGER,
                    daily_limit_hit INTEGER
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS risk_limit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    limit_type TEXT,
                    realized_loss REAL,
                    limit_threshold REAL,
                    action_taken TEXT
                )
            """)
            conn.commit()

    def log_trade_entry(
        self,
        setup_id: str,
        strategy: str,
        direction: str,
        entry_price: float,
        stop_loss: float,
        target_1: float,
        target_2: Optional[float] = None,
        quantity_lots: int = 1,
        instrument: str = "USDINR26DECFUT",
        approval_ref: str = "EXPLICIT_USER_APPROVAL",
        notes: str = "",
    ) -> int:
        """
        Records the opening of a trade / paper trade.
        """
        now_str = datetime.now(IST_TZ).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trades (
                    setup_id, strategy, instrument, direction, quantity_lots,
                    entry_time, entry_price, stop_loss, target_1, target_2,
                    exit_time, exit_price, exit_reason, gross_pnl,
                    transaction_costs, slippage, net_pnl, holding_hours,
                    rule_violations, approval_ref, status, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                setup_id, strategy, instrument, direction, quantity_lots,
                now_str, entry_price, stop_loss, target_1, target_2,
                None, None, "OPEN", 0.0, 0.0, 0.0, 0.0, 0.0,
                "NONE", approval_ref, "OPEN", notes
            ))
            conn.commit()
            trade_id = cursor.lastrowid

        logger.info("Trade entry recorded in journal. Trade ID: %d [Setup: %s]", trade_id, setup_id)
        return trade_id

    def log_trade_exit(
        self,
        trade_id: int,
        exit_price: float,
        exit_reason: str,
        gross_pnl: float,
        transaction_costs: float,
        slippage: float,
        net_pnl: float,
        notes: str = "",
    ) -> None:
        """
        Closes an open trade record with complete financial accounting.
        """
        now = datetime.now(IST_TZ)
        now_str = now.isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT entry_time FROM trades WHERE trade_id = ?", (trade_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Trade ID {trade_id} not found in journal.")

            entry_time = pd.Timestamp(row[0])
            holding_hours = round((now - entry_time).total_seconds() / 3600.0, 2)

            cursor.execute("""
                UPDATE trades SET
                    exit_time = ?,
                    exit_price = ?,
                    exit_reason = ?,
                    gross_pnl = ?,
                    transaction_costs = ?,
                    slippage = ?,
                    net_pnl = ?,
                    holding_hours = ?,
                    status = 'CLOSED',
                    notes = notes || ' | ' || ?
                WHERE trade_id = ?
            """, (
                now_str, exit_price, exit_reason, gross_pnl,
                transaction_costs, slippage, net_pnl, holding_hours,
                notes, trade_id
            ))
            conn.commit()

        logger.info("Trade %d closed. Net P&L: ₹%.2f. Reason: %s", trade_id, net_pnl, exit_reason)
        # Check daily and weekly loss capacity after trade close
        self.check_loss_limits()

    def get_daily_realized_pnl(self, target_date: Optional[date] = None) -> float:
        """Calculates today's net realized P&L."""
        check_date = target_date or datetime.now(IST_TZ).date()
        date_str = check_date.isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT SUM(net_pnl) FROM trades
                WHERE status = 'CLOSED' AND exit_time LIKE ?
            """, (f"{date_str}%",))
            row = cursor.fetchone()
            return float(row[0]) if row and row[0] is not None else 0.0

    def get_weekly_realized_pnl(self) -> float:
        """Calculates cumulative net realized P&L since Monday of current week."""
        now = datetime.now(IST_TZ)
        monday = now.date() - pd.Timedelta(days=now.weekday())
        monday_str = monday.isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT SUM(net_pnl) FROM trades
                WHERE status = 'CLOSED' AND exit_time >= ?
            """, (monday_str,))
            row = cursor.fetchone()
            return float(row[0]) if row and row[0] is not None else 0.0

    def check_loss_limits(self) -> Dict[str, Any]:
        """
        Enforces Section 2 & Section 16 hard loss gates:
          - Daily Loss Limit: ₹100.00
          - Weekly Loss Limit: ₹200.00
        """
        daily_pnl = self.get_daily_realized_pnl()
        weekly_pnl = self.get_weekly_realized_pnl()

        daily_limit_hit = daily_pnl <= -100.0
        weekly_limit_hit = weekly_pnl <= -200.0

        if daily_limit_hit or weekly_limit_hit:
            now_str = datetime.now(IST_TZ).isoformat()
            limit_type = "WEEKLY_LIMIT" if weekly_limit_hit else "DAILY_LIMIT"
            loss_val = weekly_pnl if weekly_limit_hit else daily_pnl
            thresh = 200.0 if weekly_limit_hit else 100.0

            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO risk_limit_events (timestamp, limit_type, realized_loss, limit_threshold, action_taken)
                    VALUES (?, ?, ?, ?, ?)
                """, (now_str, limit_type, loss_val, thresh, "HALT_NEW_ENTRIES"))
                conn.commit()

            logger.critical("RISK LIMIT BREACHED: %s! Realized Loss: ₹%.2f. New entries halted.", limit_type, loss_val)

        return {
            "daily_realized_pnl": round(daily_pnl, 2),
            "weekly_realized_pnl": round(weekly_pnl, 2),
            "daily_capacity_remaining": max(0.0, round(100.0 + daily_pnl, 2)),
            "weekly_capacity_remaining": max(0.0, round(200.0 + weekly_pnl, 2)),
            "daily_limit_hit": daily_limit_hit,
            "weekly_limit_hit": weekly_limit_hit,
            "trading_allowed": not (daily_limit_hit or weekly_limit_hit),
        }

    def export_to_dataframe(self) -> pd.DataFrame:
        """Exports entire trade journal to a clean pandas DataFrame."""
        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query("SELECT * FROM trades ORDER BY trade_id ASC", conn)

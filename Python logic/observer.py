"""
observer.py
===========
Continuous Market Observer Engine & Recommendation Versioning Tracker.
Strictly implements Section 11 of Master Prompt V4.0:
  - Unique Setup ID tracking.
  - Full Setup Lifecycle State Machine:
    DETECTED -> UNDER_OBSERVATION -> DEVELOPING -> CONFIRMATION_PENDING ->
    ENTRY_READY -> APPROVAL_REQUESTED -> APPROVED -> ORDER_SUBMITTED ->
    PARTIALLY_FILLED -> POSITION_OPEN -> TARGET_1_REACHED -> TARGET_2_REACHED ->
    STOP_LOSS_HIT -> EXIT_RECOMMENDED -> SETUP_INVALIDATED -> EXPIRED -> CLOSED.
  - Strict Version Control: Never overwrites a recommendation without creating an immutable version record.
  - Persistent SQLite storage for observer states and recommendations.
  - Alert Categorization: CRITICAL, HIGH, MEDIUM, LOW.
"""

from __future__ import annotations
import sqlite3
import json
import logging
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional
from zoneinfo import ZoneInfo
import pandas as pd

try:
    from .data_validation import IST_TZ
except ImportError:
    from data_validation import IST_TZ

logger = logging.getLogger("AnalyticsEngine.Observer")


class SetupStatus(str, Enum):
    DETECTED = "DETECTED"
    UNDER_OBSERVATION = "UNDER_OBSERVATION"
    DEVELOPING = "DEVELOPING"
    CONFIRMATION_PENDING = "CONFIRMATION_PENDING"
    ENTRY_READY = "ENTRY_READY"
    APPROVAL_REQUESTED = "APPROVAL_REQUESTED"
    APPROVED = "APPROVED"
    ORDER_SUBMITTED = "ORDER_SUBMITTED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    POSITION_OPEN = "POSITION_OPEN"
    TARGET_1_REACHED = "TARGET_1_REACHED"
    TARGET_2_REACHED = "TARGET_2_REACHED"
    STOP_LOSS_HIT = "STOP_LOSS_HIT"
    EXIT_RECOMMENDED = "EXIT_RECOMMENDED"
    SETUP_INVALIDATED = "SETUP_INVALIDATED"
    EXPIRED = "EXPIRED"
    CLOSED = "CLOSED"


class AlertLevel(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ObserverEngine:
    """
    Maintains an active observation register and version-controlled recommendation history.
    """

    def __init__(self, db_path: str = "observer_state.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initializes tables for observer setups, recommendation versions, and alerts."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            # Active Setups Register
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS setups (
                    setup_id TEXT PRIMARY KEY,
                    instrument TEXT,
                    expiry TEXT,
                    strategy TEXT,
                    direction TEXT,
                    detection_time TEXT,
                    detection_price REAL,
                    current_price REAL,
                    status TEXT,
                    score REAL,
                    entry REAL,
                    stop_loss REAL,
                    target_1 REAL,
                    target_2 REAL,
                    reward_risk REAL,
                    current_version INTEGER,
                    created_at TEXT,
                    updated_at TEXT
                )
            """)
            # Versioned Recommendation History (Immutable Ledger)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS recommendation_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    setup_id TEXT,
                    version INTEGER,
                    timestamp TEXT,
                    status TEXT,
                    score REAL,
                    entry REAL,
                    stop_loss REAL,
                    target_1 REAL,
                    target_2 REAL,
                    reward_risk REAL,
                    supporting_evidence TEXT,
                    contradictory_evidence TEXT,
                    invalidation TEXT,
                    change_summary TEXT,
                    FOREIGN KEY(setup_id) REFERENCES setups(setup_id)
                )
            """)
            # Alerts Log
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    setup_id TEXT,
                    level TEXT,
                    message TEXT
                )
            """)
            conn.commit()

    @staticmethod
    def generate_setup_id(strategy_name: str) -> str:
        """Generates deterministic unique setup ID in IST: SETUP-YYYYMMDD-HHMMSS-STRAT"""
        now = datetime.now(IST_TZ)
        clean_strat = strategy_name.split("–")[-1].strip().replace(" ", "_").upper()[:8]
        return f"SETUP-{now.strftime('%Y%m%d-%H%M%S')}-{clean_strat}"

    def register_new_setup(
        self,
        strategy_eval: Dict[str, Any],
        instrument: str = "USDINR26DECFUT",
        expiry: str = "2026-12-29",
    ) -> str:
        """
        Creates a new setup in the register and records Version 1.
        """
        setup_id = self.generate_setup_id(strategy_eval.get("strategy", "GENERIC"))
        now_str = datetime.now(IST_TZ).isoformat()
        initial_status = SetupStatus.ENTRY_READY.value if strategy_eval.get("status") in ["STRONG_CANDIDATE", "QUALIFIED"] else SetupStatus.DETECTED.value

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO setups (
                    setup_id, instrument, expiry, strategy, direction,
                    detection_time, detection_price, current_price, status,
                    score, entry, stop_loss, target_1, target_2, reward_risk,
                    current_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                setup_id,
                instrument,
                expiry,
                strategy_eval.get("strategy"),
                strategy_eval.get("direction"),
                now_str,
                strategy_eval.get("entry", 0.0),
                strategy_eval.get("entry", 0.0),
                initial_status,
                strategy_eval.get("score"),
                strategy_eval.get("entry"),
                strategy_eval.get("stop_loss"),
                strategy_eval.get("target_1"),
                strategy_eval.get("target_2"),
                strategy_eval.get("reward_risk"),
                1,  # Version 1
                now_str,
                now_str,
            ))

            # Record Version 1 in recommendation history
            cursor.execute("""
                INSERT INTO recommendation_versions (
                    setup_id, version, timestamp, status, score,
                    entry, stop_loss, target_1, target_2, reward_risk,
                    supporting_evidence, contradictory_evidence, invalidation,
                    change_summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                setup_id,
                1,
                now_str,
                initial_status,
                strategy_eval.get("score"),
                strategy_eval.get("entry"),
                strategy_eval.get("stop_loss"),
                strategy_eval.get("target_1"),
                strategy_eval.get("target_2"),
                strategy_eval.get("reward_risk"),
                json.dumps(strategy_eval.get("supporting_evidence", [])),
                json.dumps(strategy_eval.get("contradictory_evidence", [])),
                strategy_eval.get("invalidation"),
                "Initial setup detected and version 1 created.",
            ))

            conn.commit()

        self.log_alert(setup_id, AlertLevel.HIGH, f"New Setup registered: {setup_id} [{strategy_eval.get('strategy')}]")
        return setup_id

    def update_setup_version(
        self,
        setup_id: str,
        updated_eval: Dict[str, Any],
        current_ltp: float,
        change_summary: str,
    ) -> int:
        """
        Increments recommendation version and archives previous state.
        Never overwrites previous recommendations.
        """
        now_str = datetime.now(IST_TZ).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT current_version FROM setups WHERE setup_id = ?", (setup_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Setup ID {setup_id} not found in register.")

            curr_ver = row[0]
            new_ver = curr_ver + 1

            new_status = updated_eval.get("status", SetupStatus.UNDER_OBSERVATION.value)

            # Update master setup record
            cursor.execute("""
                UPDATE setups SET
                    current_price = ?,
                    status = ?,
                    score = ?,
                    entry = ?,
                    stop_loss = ?,
                    target_1 = ?,
                    target_2 = ?,
                    reward_risk = ?,
                    current_version = ?,
                    updated_at = ?
                WHERE setup_id = ?
            """, (
                current_ltp,
                new_status,
                updated_eval.get("score"),
                updated_eval.get("entry"),
                updated_eval.get("stop_loss"),
                updated_eval.get("target_1"),
                updated_eval.get("target_2"),
                updated_eval.get("reward_risk"),
                new_ver,
                now_str,
                setup_id,
            ))

            # Insert immutable new version row
            cursor.execute("""
                INSERT INTO recommendation_versions (
                    setup_id, version, timestamp, status, score,
                    entry, stop_loss, target_1, target_2, reward_risk,
                    supporting_evidence, contradictory_evidence, invalidation,
                    change_summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                setup_id,
                new_ver,
                now_str,
                new_status,
                updated_eval.get("score"),
                updated_eval.get("entry"),
                updated_eval.get("stop_loss"),
                updated_eval.get("target_1"),
                updated_eval.get("target_2"),
                updated_eval.get("reward_risk"),
                json.dumps(updated_eval.get("supporting_evidence", [])),
                json.dumps(updated_eval.get("contradictory_evidence", [])),
                updated_eval.get("invalidation"),
                change_summary,
            ))

            conn.commit()

        self.log_alert(setup_id, AlertLevel.MEDIUM, f"Setup {setup_id} bumped to Version {new_ver}: {change_summary}")
        return new_ver

    def transition_state(self, setup_id: str, new_status: SetupStatus, reason: str) -> None:
        """Transitions state machine of an active setup."""
        now_str = datetime.now(IST_TZ).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE setups SET status = ?, updated_at = ? WHERE setup_id = ?", (new_status.value, now_str, setup_id))
            conn.commit()

        alert_lvl = AlertLevel.CRITICAL if new_status in [SetupStatus.STOP_LOSS_HIT, SetupStatus.SETUP_INVALIDATED] else AlertLevel.HIGH
        self.log_alert(setup_id, alert_lvl, f"State transitioned to {new_status.value}. Reason: {reason}")

    def log_alert(self, setup_id: str, level: AlertLevel, message: str) -> None:
        """Stores alert in SQLite."""
        now_str = datetime.now(IST_TZ).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO alerts (timestamp, setup_id, level, message) VALUES (?, ?, ?, ?)", (now_str, setup_id, level.value, message))
            conn.commit()
        logger.info("[%s] [%s] %s", level.value, setup_id, message)

    def get_active_setups(self) -> List[Dict[str, Any]]:
        """Retrieves all setups that are not CLOSED or EXPIRED."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM setups WHERE status NOT IN ('CLOSED', 'EXPIRED') ORDER BY updated_at DESC")
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    def get_setup_history(self, setup_id: str) -> List[Dict[str, Any]]:
        """Retrieves complete version history for a given setup."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM recommendation_versions WHERE setup_id = ? ORDER BY version ASC", (setup_id,))
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

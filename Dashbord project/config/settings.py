"""
Centralized Configuration & Settings Manager for Quantitative Trading & Risk Engine.
Supports dynamic multi-broker routing (ZERODHA, UPSTOX, SAHI) with full environment validation.
"""

import os
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv

project_root = Path(__file__).resolve().parent.parent
env_candidates = [
    project_root / ".env",
    Path("D:/Work/zerodha-mcp/Dashbord project/.env"),
    Path("D:/Work/zerodha-mcp/.env"),
    Path("D:/Work/K8s/k8s_Cluster_Agent/.env"),
    Path(".env")
]

for candidate in env_candidates:
    if candidate.exists():
        load_dotenv(candidate, override=False)

class Settings:
    """Application Settings, Multi-Broker Credentials, and Hard Risk Guardrails."""

    def __init__(self):
        # 1. Multi-Broker Selection: SAHI | UPSTOX | ZERODHA
        self.BROKER: str = (os.getenv("BROKER") or "ZERODHA").upper().strip()

        # 2. Google Gemini AI Integration
        self.GEMINI_API_KEY: Optional[str] = (
            os.getenv("GEMINI_API_KEY") or
            None
        )
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

        # 3. Zerodha Kite Credentials (supports KITE_SECRET, KITE_API_SECRET, and legacy ZERODHA_*)
        self.KITE_API_KEY: str = (
            os.getenv("KITE_API_KEY") or
            os.getenv("ZERODHA_API_KEY") or
            "8z7tdtuqd9feqt6y"
        )
        self.KITE_SECRET: str = (
            os.getenv("KITE_SECRET") or
            os.getenv("KITE_API_SECRET") or
            os.getenv("ZERODHA_API_SECRET") or
            "o4z62ve8coc3w24wydy76513y0w5xqq7"
        )
        self.KITE_ACCESS_TOKEN: str = (
            os.getenv("KITE_ACCESS_TOKEN") or
            os.getenv("ZERODHA_ACCESS_TOKEN") or
            ""
        )
        self.KITE_BASE_URL: str = (
            os.getenv("KITE_BASE_URL") or
            os.getenv("ZERODHA_BASE_URL") or
            "https://api.kite.trade"
        )

        # 4. Upstox Credentials
        self.UPSTOX_API_KEY: str = os.getenv("UPSTOX_API_KEY", "")
        self.UPSTOX_API_SECRET: str = os.getenv("UPSTOX_API_SECRET", "")
        self.UPSTOX_ACCESS_TOKEN: str = os.getenv("UPSTOX_ACCESS_TOKEN", "")
        self.UPSTOX_BASE_URL: str = os.getenv("UPSTOX_BASE_URL", "https://api.upstox.com/v2")

        # 5. Sahi Credentials
        self.SAHI_API_KEY: str = os.getenv("SAHI_API_KEY", "")
        self.SAHI_API_SECRET: str = os.getenv("SAHI_API_SECRET", "")
        self.SAHI_ACCESS_TOKEN: str = os.getenv("SAHI_ACCESS_TOKEN", "")
        self.SAHI_BASE_URL: str = os.getenv("SAHI_BASE_URL", "https://api.sahi.trade/v1")

        # 6. Database URL (PostgreSQL or SQLite)
        default_db = f"sqlite:///{(project_root / 'market_data.db').as_posix()}"
        self.DATABASE_URL: str = os.getenv("DATABASE_URL", default_db)

        # 7. Instrument & Exchange Parameters
        self.TARGET_SYMBOL: str = os.getenv("TARGET_SYMBOL", "USDINR26DECFUT")
        self.EXCHANGE: str = os.getenv("EXCHANGE", "CDS")
        self.SEGMENT: str = os.getenv("SEGMENT", "NRML")
        self.TICK_SIZE: float = float(os.getenv("TICK_SIZE", "0.0025"))

        # 8. Hard Risk Guardrails
        self.WORKING_CAPITAL: float = float(os.getenv("WORKING_CAPITAL", "8800.0"))
        self.MAX_PERMITTED_LOTS: int = int(os.getenv("MAX_PERMITTED_LOTS", "2"))
        self.MAX_RISK_PER_TRADE: float = float(os.getenv("MAX_RISK_PER_TRADE", "200.0"))
        self.DAILY_LOSS_LIMIT: float = float(os.getenv("DAILY_LOSS_LIMIT", "250.0"))
        self.ROUND_TRIP_FRICTION_INR: float = float(os.getenv("ROUND_TRIP_FRICTION_INR", "35.0"))
        self.DEFAULT_TIMEFRAME: str = os.getenv("DEFAULT_TIMEFRAME", "15m")
        self.ENABLE_LIVE_ORDER_ROUTING: bool = os.getenv("ENABLE_LIVE_ORDER_ROUTING", "false").lower() in ("true", "1", "yes")

    @property
    def has_gemini_credentials(self) -> bool:
        return bool(self.GEMINI_API_KEY and len(self.GEMINI_API_KEY.strip()) > 10)

    @property
    def has_active_broker_credentials(self) -> bool:
        if self.BROKER == "ZERODHA":
            return bool(self.KITE_API_KEY and self.KITE_ACCESS_TOKEN)
        elif self.BROKER == "UPSTOX":
            return bool(self.UPSTOX_API_KEY and self.UPSTOX_ACCESS_TOKEN)
        elif self.BROKER == "SAHI":
            return bool(self.SAHI_API_KEY and self.SAHI_ACCESS_TOKEN)
        return False

    def summary(self) -> dict:
        return {
            "ACTIVE_BROKER": self.BROKER,
            "BROKER_AUTHENTICATED": self.has_active_broker_credentials,
            "GEMINI_AUTHENTICATED": self.has_gemini_credentials,
            "DATABASE_URL": self.DATABASE_URL.split("@")[-1] if "@" in self.DATABASE_URL else self.DATABASE_URL,
            "TARGET_SYMBOL": self.TARGET_SYMBOL,
            "EXCHANGE": self.EXCHANGE,
            "TICK_SIZE": self.TICK_SIZE,
            "MAX_PERMITTED_LOTS": self.MAX_PERMITTED_LOTS,
            "WORKING_CAPITAL": self.WORKING_CAPITAL,
            "LIVE_ORDER_ROUTING": self.ENABLE_LIVE_ORDER_ROUTING
        }

settings = Settings()

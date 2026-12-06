"""
Stock AI & Multi-Backend LLM Settings.
Isolated from broker credential defaults so equity AI configuration never alters Kite settings.
"""

import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv

_dash_root = Path(__file__).resolve().parent.parent
for _cand in [_dash_root / ".env", _dash_root.parent / ".env", Path(".env")]:
    if _cand.exists():
        load_dotenv(_cand, override=False)


class StockAISettings:
    """Configuration for NSE Stock ML Prediction and Gemini/Ollama Analyst Agent."""

    def __init__(self):
        self.GEMINI_API_KEY: str = (os.getenv("GEMINI_API_KEY") or "").strip()
        env_gemini_model = (os.getenv("GEMINI_MODEL") or "").strip()
        self.GEMINI_MODEL: str = (
            "gemini-3.5-flash-lite"
            if (not env_gemini_model or env_gemini_model == "gemini-2.5-flash")
            else env_gemini_model
        )
        self.GEMINI_FALLBACK_MODELS: List[str] = [
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash",
            "gemini-3.5-flash",
        ]

        self.OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        self.OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:7b").strip()

        # auto | gemini | ollama | deterministic
        self.AI_BACKEND: str = os.getenv("STOCK_AI_BACKEND", "auto").lower().strip()

        self.DEFAULT_HORIZONS: List[int] = [5, 10, 20]
        self.DEFAULT_HISTORY_PERIOD: str = os.getenv("STOCK_HISTORY_PERIOD", "5y")
        self.EQUITY_DEFAULT_CAPITAL: float = float(os.getenv("EQUITY_CAPITAL", "100000.0"))
        self.EQUITY_RISK_PCT: float = float(os.getenv("EQUITY_RISK_PCT", "0.015"))
        self.EQUITY_TICK_SIZE: float = float(os.getenv("EQUITY_TICK_SIZE", "0.05"))

        self.MODEL_CACHE_DIR: Path = _dash_root / "stock_ai" / "models_cache"
        self.MODEL_CACHE_DIR.mkdir(parents=True, exist_ok=True)

        self.SCREENER_UNIVERSE: List[str] = [
            "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY",
            "SBIN", "BHARTIARTL", "ITC", "LT", "HINDUNILVR",
            "AXISBANK", "KOTAKBANK", "BAJFINANCE", "MARUTI", "SUNPHARMA",
            "TITAN", "NTPC", "ONGC", "POWERGRID", "WIPRO",
            "TECHM", "HCLTECH", "ASIANPAINT", "ADANIPORTS", "COALINDIA",
        ]


stock_ai_settings = StockAISettings()

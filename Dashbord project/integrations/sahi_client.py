"""
Sahi Broker Gateway Integration Client.
Implements BaseBroker interface for Sahi trading gateway with full REST API contract.
Explicitly surfaces errors rather than masking live failures with fake quotes.
"""

import hashlib
import logging
from typing import Dict, Any, List, Optional
import requests
from config.settings import settings
from core.tick_engine import round_to_tick
from integrations.base_broker import BaseBroker
from integrations.kite_client import _yfinance_fallback_quote

logger = logging.getLogger(__name__)


class SahiClient(BaseBroker):
    """Sahi Trading Gateway API Client."""

    def __init__(self, api_key: str = None, api_secret: str = None, access_token: str = None):
        self.api_key = api_key if api_key is not None else settings.SAHI_API_KEY
        self.api_secret = api_secret if api_secret is not None else settings.SAHI_API_SECRET
        self.access_token = access_token if access_token is not None else settings.SAHI_ACCESS_TOKEN
        self.base_url = settings.SAHI_BASE_URL
        self.last_error: Optional[str] = None

    @property
    def headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Sahi-Api-Key": self.api_key,
            "Authorization": f"Bearer {self.access_token}",
        }

    def get_last_error(self) -> Optional[str]:
        return self.last_error

    def get_login_url(self) -> str:
        return f"{self.base_url}/auth/login?api_key={self.api_key}"

    def generate_session(self, request_token: str) -> Dict[str, Any]:
        resp = requests.post(
            f"{self.base_url}/auth/session",
            json={
                "api_key": self.api_key,
                "api_secret": self.api_secret,
                "request_token": request_token,
            },
            timeout=10,
        )
        data = resp.json()
        if "token" in data:
            self.access_token = data["token"]
            self.last_error = None
            return data
        raise RuntimeError(f"Sahi session generation failed: {data}")

    def get_profile(self) -> Dict[str, Any]:
        if not self.access_token:
            return {"user_id": "SIM_SAHI_TRADER", "user_name": "Sahi Paper Account", "broker": "SAHI", "is_simulated": True, "is_error": False}
        try:
            resp = requests.get(f"{self.base_url}/user/profile", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                res = resp.json().get("data", {})
                res["broker"] = "SAHI"
                res["is_simulated"] = False
                res["is_error"] = False
                self.last_error = None
                return res
            err = f"Sahi profile HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Sahi profile failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"user_id": "AUTH_ERROR", "user_name": "Sahi Connection Failed", "broker": "SAHI", "is_simulated": False, "is_error": True, "error": err}

    def get_margins(self) -> Dict[str, Any]:
        if not self.access_token:
            return {
                "equity": {
                    "net": settings.WORKING_CAPITAL,
                    "available": {"cash": settings.WORKING_CAPITAL, "live_balance": settings.WORKING_CAPITAL},
                    "utilised": {"debits": 0.0},
                },
                "is_simulated": True,
                "is_error": False,
            }
        try:
            resp = requests.get(f"{self.base_url}/user/margins", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                data = resp.json().get("data", {})
                data["is_simulated"] = False
                data["is_error"] = False
                self.last_error = None
                return data
            err = f"Sahi margins HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Sahi margins failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"equity": {"net": 0.0, "available": {"cash": 0.0}}, "is_simulated": False, "is_error": True, "error": err}

    def get_positions(self) -> Dict[str, List[Dict[str, Any]]]:
        if not self.access_token:
            return {"net": [], "day": []}
        try:
            resp = requests.get(f"{self.base_url}/positions", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", {"net": [], "day": []})
            err = f"Sahi positions HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Sahi positions failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"net": [], "day": [], "is_error": True, "error": err}

    def get_orders(self) -> List[Dict[str, Any]]:
        if not self.access_token:
            return []
        try:
            resp = requests.get(f"{self.base_url}/orders", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", [])
            err = f"Sahi orders HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Sahi orders failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return []

    def get_holdings(self) -> List[Dict[str, Any]]:
        if not self.access_token:
            return []
        try:
            resp = requests.get(f"{self.base_url}/holdings", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", [])
            err = f"Sahi holdings HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Sahi holdings failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return []

    def get_quote(self, symbol: str, exchange: str = "CDS") -> Dict[str, Any]:
        if not self.access_token:
            if exchange.upper() in ("NSE", "BSE"):
                yf_q = _yfinance_fallback_quote(symbol, exchange)
                if yf_q:
                    return yf_q
                return {"last_price": None, "ohlc": {}, "volume": 0, "depth": {"buy": [], "sell": []}, "is_simulated": True, "is_error": True, "error": f"No Sahi token and yfinance quote unavailable for {exchange}:{symbol}."}
            return {
                "instrument_token": 345678,
                "last_price": 93.4500,
                "ohlc": {"open": 93.4200, "high": 93.5200, "low": 93.3800, "close": 93.4100},
                "volume": 840000,
                "average_price": 93.4425,
                "depth": {
                    "buy": [{"price": 93.4500, "quantity": 115, "orders": 7}],
                    "sell": [{"price": 93.4525, "quantity": 92, "orders": 5}],
                },
                "is_simulated": True,
                "is_error": False,
                "sim_reason": "No Sahi access token configured",
            }
        try:
            resp = requests.get(f"{self.base_url}/quote/{exchange}/{symbol}", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                q_data = resp.json().get("data", {})
                q_data["is_simulated"] = False
                q_data["is_error"] = False
                self.last_error = None
                return q_data
            err = f"Sahi quote HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Sahi quote failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"last_price": None, "ohlc": {}, "volume": 0, "depth": {"buy": [], "sell": []}, "is_simulated": False, "is_error": True, "error": err}

    def place_order(
        self,
        variety: str = "regular",
        exchange: str = "CDS",
        tradingsymbol: str = "USDINR26DECFUT",
        transaction_type: str = "BUY",
        quantity: int = 1,
        product: str = "NRML",
        order_type: str = "LIMIT",
        price: float = 0.0,
        trigger_price: float = 0.0,
        tick_size: Optional[float] = None,
    ) -> Dict[str, Any]:
        resolved_tick = tick_size or (0.05 if exchange.upper() in ("NSE", "BSE", "NFO", "BFO") else settings.TICK_SIZE)
        price = round_to_tick(price, resolved_tick) if price > 0 else 0.0
        trigger_price = round_to_tick(trigger_price, resolved_tick) if trigger_price > 0 else 0.0

        payload = {
            "exchange": exchange,
            "tradingsymbol": tradingsymbol,
            "transaction_type": transaction_type.upper(),
            "quantity": int(quantity),
            "product": product,
            "order_type": order_type.upper(),
            "price": price,
            "trigger_price": trigger_price,
        }

        if not self.access_token or not settings.ENABLE_LIVE_ORDER_ROUTING:
            sim_id = f"SAHI_SIM_{hashlib.md5(str(payload).encode()).hexdigest()[:10].upper()}"
            return {
                "order_id": sim_id,
                "status": "TRIGGER PENDING" if order_type in ("SL", "SL-M") else "COMPLETE",
                "message": "Order simulated successfully in Sahi sandbox mode.",
                "is_simulated": True,
                "data": payload,
            }

        try:
            resp = requests.post(f"{self.base_url}/orders", headers=self.headers, json=payload, timeout=8)
            data = resp.json()
            if resp.status_code != 200:
                err = f"Sahi place_order error ({resp.status_code}): {resp.text[:200]}"
                logger.error(err)
                self.last_error = err
                return {"status": "ERROR", "message": err, "is_error": True, "raw": data}
            self.last_error = None
            return data
        except Exception as exc:
            err = f"Sahi place_order failed: {exc}"
            logger.error(err)
            self.last_error = err
            return {"status": "ERROR", "message": err, "is_error": True}


sahi_client = SahiClient()

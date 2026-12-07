"""
Upstox API v2 Integration Client.
Implements BaseBroker interface for Upstox broker gateway with token auth, holdings, and order placement.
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


class UpstoxClient(BaseBroker):
    """Upstox API v2 Gateway Client."""

    def __init__(self, api_key: str = None, api_secret: str = None, access_token: str = None):
        self.api_key = api_key if api_key is not None else settings.UPSTOX_API_KEY
        self.api_secret = api_secret if api_secret is not None else settings.UPSTOX_API_SECRET
        self.access_token = access_token if access_token is not None else settings.UPSTOX_ACCESS_TOKEN
        self.base_url = settings.UPSTOX_BASE_URL
        self.last_error: Optional[str] = None

    @property
    def headers(self) -> Dict[str, str]:
        return {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.access_token}",
        }

    def get_last_error(self) -> Optional[str]:
        return self.last_error

    @staticmethod
    def _instrument_key(symbol: str, exchange: str) -> str:
        ex = exchange.upper()
        if ex in ("NSE", "BSE"):
            return f"{ex}_EQ|{symbol}"
        return f"{ex}_FO|{symbol}"

    def get_login_url(self) -> str:
        redirect_uri = "http://127.0.0.1:8501"
        return f"{self.base_url}/login/authorization/dialog?response_type=code&client_id={self.api_key}&redirect_uri={redirect_uri}"

    def generate_session(self, code: str) -> Dict[str, Any]:
        resp = requests.post(
            f"{self.base_url}/login/authorization/token",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "code": code,
                "client_id": self.api_key,
                "client_secret": self.api_secret,
                "redirect_uri": "http://127.0.0.1:8501",
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        data = resp.json()
        if "access_token" in data:
            self.access_token = data["access_token"]
            self.last_error = None
            return data
        raise RuntimeError(f"Upstox session failed: {data}")

    def get_profile(self) -> Dict[str, Any]:
        if not self.access_token:
            return {
                "user_id": "SIM_UPSTOX_TRADER",
                "user_name": "Upstox Paper Account",
                "broker": "UPSTOX",
                "is_simulated": True,
                "is_error": False,
            }
        try:
            resp = requests.get(f"{self.base_url}/user/profile", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                res = resp.json().get("data", {})
                res["broker"] = "UPSTOX"
                res["is_simulated"] = False
                res["is_error"] = False
                self.last_error = None
                return res
            err = f"Upstox profile HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Upstox profile failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"user_id": "AUTH_ERROR", "user_name": "Upstox Connection Failed", "broker": "UPSTOX", "is_simulated": False, "is_error": True, "error": err}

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
            resp = requests.get(f"{self.base_url}/user/get-funds-and-margin", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                data = resp.json().get("data", {}).get("equity", {})
                avail = data.get("available_margin", 0.0)
                self.last_error = None
                return {"equity": {"net": avail, "available": {"cash": avail}}, "is_simulated": False, "is_error": False}
            err = f"Upstox margins HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Upstox margins failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"equity": {"net": 0.0, "available": {"cash": 0.0}}, "is_simulated": False, "is_error": True, "error": err}

    def get_positions(self) -> Dict[str, List[Dict[str, Any]]]:
        if not self.access_token:
            return {"net": [], "day": []}
        try:
            resp = requests.get(f"{self.base_url}/portfolio/short-term-positions", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                pos_list = resp.json().get("data", [])
                self.last_error = None
                return {"net": pos_list, "day": pos_list}
            err = f"Upstox positions HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Upstox positions failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"net": [], "day": [], "is_error": True, "error": err}

    def get_orders(self) -> List[Dict[str, Any]]:
        if not self.access_token:
            return []
        try:
            resp = requests.get(f"{self.base_url}/order/retrieve-all", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", [])
            err = f"Upstox orders HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Upstox orders failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return []

    def get_holdings(self) -> List[Dict[str, Any]]:
        if not self.access_token:
            return []
        try:
            resp = requests.get(f"{self.base_url}/portfolio/long-term-holdings", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", [])
            err = f"Upstox holdings HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Upstox holdings failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return []

    def get_quote(self, symbol: str, exchange: str = "CDS") -> Dict[str, Any]:
        if not self.access_token:
            if exchange.upper() in ("NSE", "BSE"):
                yf_q = _yfinance_fallback_quote(symbol, exchange)
                if yf_q:
                    return yf_q
                return {"last_price": None, "ohlc": {}, "volume": 0, "depth": {"buy": [], "sell": []}, "is_simulated": True, "is_error": True, "error": f"No Upstox token and yfinance quote unavailable for {exchange}:{symbol}."}
            return {
                "instrument_token": 789101,
                "last_price": 93.4500,
                "ohlc": {"open": 93.4200, "high": 93.5200, "low": 93.3800, "close": 93.4100},
                "volume": 820000,
                "average_price": 93.4425,
                "depth": {
                    "buy": [{"price": 93.4500, "quantity": 110, "orders": 5}],
                    "sell": [{"price": 93.4525, "quantity": 90, "orders": 4}],
                },
                "is_simulated": True,
                "is_error": False,
                "sim_reason": "No Upstox access token configured",
            }
        try:
            instrument_key = self._instrument_key(symbol, exchange)
            resp = requests.get(f"{self.base_url}/market-quote/quotes", headers=self.headers, params={"instrument_key": instrument_key}, timeout=5)
            if resp.status_code == 200:
                raw_data = resp.json().get("data", {})
                # Upstox returns a dict keyed by symbol/instrument_key
                quote_entry = raw_data.get(instrument_key) or (next(iter(raw_data.values())) if isinstance(raw_data, dict) and raw_data else None)
                if quote_entry:
                    quote_entry["is_simulated"] = False
                    quote_entry["is_error"] = False
                    self.last_error = None
                    return quote_entry
                err = f"Upstox quote empty for {instrument_key}"
            else:
                err = f"Upstox quote HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Upstox quote failed: {exc}"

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
            "quantity": int(quantity),
            "product": "D" if product in ("NRML", "CNC") else "I",
            "validity": "DAY",
            "price": price,
            "tag": "quant_pilot",
            "instrument_token": self._instrument_key(tradingsymbol, exchange),
            "order_type": order_type.upper(),
            "transaction_type": transaction_type.upper(),
            "disclosed_quantity": 0,
            "trigger_price": trigger_price,
            "is_amo": False,
        }

        if not self.access_token or not settings.ENABLE_LIVE_ORDER_ROUTING:
            sim_id = f"UPSTOX_SIM_{hashlib.md5(str(payload).encode()).hexdigest()[:10].upper()}"
            return {
                "order_id": sim_id,
                "status": "TRIGGER PENDING" if order_type in ("SL", "SL-M") else "COMPLETE",
                "message": "Order simulated successfully in Upstox sandbox mode.",
                "is_simulated": True,
                "data": payload,
            }

        try:
            resp = requests.post(f"{self.base_url}/order/place", headers=self.headers, json=payload, timeout=8)
            data = resp.json()
            if resp.status_code != 200 or data.get("status") == "error":
                err = f"Upstox place_order error ({resp.status_code}): {resp.text[:200]}"
                logger.error(err)
                self.last_error = err
                return {"status": "ERROR", "message": err, "is_error": True, "raw": data}
            self.last_error = None
            return data
        except Exception as exc:
            err = f"Upstox place_order failed: {exc}"
            logger.error(err)
            self.last_error = err
            return {"status": "ERROR", "message": err, "is_error": True}


upstox_client = UpstoxClient()

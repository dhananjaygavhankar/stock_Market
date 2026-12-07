"""
Zerodha Kite Connect REST Client & Session Automation.
Implements BaseBroker interface with session token exchange, live quotes, positions, holdings, and order routing.
Explicitly distinguishes sandbox simulation from live API failures (never masks live errors with fake quotes).
"""

import hashlib
import logging
from typing import Dict, Any, List, Optional
import requests
from config.settings import settings
from core.tick_engine import round_to_tick
from integrations.base_broker import BaseBroker

logger = logging.getLogger(__name__)


def _yfinance_fallback_quote(symbol: str, exchange: str) -> Optional[Dict[str, Any]]:
    """Fetches a free delayed quote via yfinance for NSE/BSE stocks when broker token is absent."""
    try:
        import yfinance as yf
        suffix = ".BO" if exchange.upper() == "BSE" else ".NS"
        clean = symbol.upper().replace("NSE:", "").replace("BSE:", "").strip()
        ticker_sym = clean if (clean.endswith(".NS") or clean.endswith(".BO") or clean.startswith("^")) else f"{clean}{suffix}"
        hist = yf.Ticker(ticker_sym).history(period="5d", interval="1d")
        if hist is None or hist.empty:
            return None
        last = hist.iloc[-1]
        prev_close = float(hist.iloc[-2]["Close"]) if len(hist) >= 2 else float(last["Close"])
        return {
            "instrument_token": 0,
            "last_price": round(float(last["Close"]), 2),
            "ohlc": {
                "open": round(float(last["Open"]), 2),
                "high": round(float(last["High"]), 2),
                "low": round(float(last["Low"]), 2),
                "close": round(prev_close, 2),
            },
            "volume": int(last.get("Volume", 0) or 0),
            "average_price": round(float(last["Close"]), 2),
            "depth": {"buy": [], "sell": []},
            "is_simulated": False,
            "is_error": False,
            "data_source": "yfinance_delayed",
        }
    except Exception as exc:
        logger.debug("yfinance fallback quote failed for %s:%s: %s", exchange, symbol, exc)
        return None


class KiteClient(BaseBroker):
    """Zerodha Kite Connect v3 API Client."""

    def __init__(self, api_key: str = None, api_secret: str = None, access_token: str = None):
        self.api_key = api_key if api_key is not None else settings.KITE_API_KEY
        self.api_secret = api_secret if api_secret is not None else settings.KITE_SECRET
        self.access_token = access_token if access_token is not None else settings.KITE_ACCESS_TOKEN
        self.base_url = settings.KITE_BASE_URL
        self.last_error: Optional[str] = None

    @property
    def headers(self) -> Dict[str, str]:
        return {
            "X-Kite-Version": "3",
            "Authorization": f"token {self.api_key}:{self.access_token}",
        }

    def get_last_error(self) -> Optional[str]:
        return self.last_error

    def get_login_url(self) -> str:
        """Returns browser login URL to generate daily request token."""
        return f"https://kite.zerodha.com/connect/login?v=3&api_key={self.api_key}"

    def generate_session(self, request_token: str) -> Dict[str, Any]:
        """Exchanges request_token for access_token using SHA-256 checksum."""
        raw = f"{self.api_key}{request_token}{self.api_secret}"
        checksum = hashlib.sha256(raw.encode("utf-8")).hexdigest()

        resp = requests.post(
            f"{self.base_url}/session/token",
            headers={"X-Kite-Version": "3"},
            data={
                "api_key": self.api_key,
                "request_token": request_token,
                "checksum": checksum,
            },
            timeout=10,
        )
        data = resp.json()
        if data.get("status") == "success":
            self.access_token = data["data"]["access_token"]
            self.last_error = None
            return data["data"]
        raise RuntimeError(f"Kite session generation failed: {data.get('message')}")

    def get_profile(self) -> Dict[str, Any]:
        """Fetches user profile details."""
        if not self.access_token:
            return {
                "user_id": "SIM_KITE_TRADER",
                "user_name": "Zerodha Paper Account",
                "broker": "ZERODHA",
                "is_simulated": True,
                "is_error": False,
            }
        try:
            resp = requests.get(f"{self.base_url}/user/profile", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                res = resp.json().get("data", {})
                res["broker"] = "ZERODHA"
                res["is_simulated"] = False
                res["is_error"] = False
                self.last_error = None
                return res
            err = f"Kite profile HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Kite profile request failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {
            "user_id": "AUTH_ERROR",
            "user_name": "Zerodha Connection Failed",
            "broker": "ZERODHA",
            "is_simulated": False,
            "is_error": True,
            "error": err,
        }

    def get_margins(self) -> Dict[str, Any]:
        """Fetches trading margins."""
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
            err = f"Kite margins HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Kite margins request failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {
            "equity": {
                "net": 0.0,
                "available": {"cash": 0.0, "live_balance": 0.0},
                "utilised": {"debits": 0.0},
            },
            "is_simulated": False,
            "is_error": True,
            "error": err,
        }

    def get_positions(self) -> Dict[str, List[Dict[str, Any]]]:
        """Fetches current positions."""
        if not self.access_token:
            return {"net": [], "day": []}
        try:
            resp = requests.get(f"{self.base_url}/portfolio/positions", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", {"net": [], "day": []})
            err = f"Kite positions HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Kite positions request failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return {"net": [], "day": [], "is_error": True, "error": err}

    def get_orders(self) -> List[Dict[str, Any]]:
        """Fetches today's orders."""
        if not self.access_token:
            return []
        try:
            resp = requests.get(f"{self.base_url}/orders", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", [])
            err = f"Kite orders HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Kite orders request failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return []

    def get_holdings(self) -> List[Dict[str, Any]]:
        """Fetches long-term equity holdings from demat account."""
        if not self.access_token:
            return []
        try:
            resp = requests.get(f"{self.base_url}/portfolio/holdings", headers=self.headers, timeout=5)
            if resp.status_code == 200:
                self.last_error = None
                return resp.json().get("data", [])
            err = f"Kite holdings HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Kite holdings request failed: {exc}"

        logger.warning(err)
        self.last_error = err
        return []

    def get_quote(self, symbol: str, exchange: str = "CDS") -> Dict[str, Any]:
        """Fetches Level-2 market quote. Never silently masks live failures with fake prices."""
        instrument = f"{exchange}:{symbol}"
        if not self.access_token:
            if exchange.upper() in ("NSE", "BSE"):
                yf_q = _yfinance_fallback_quote(symbol, exchange)
                if yf_q:
                    return yf_q
                return {
                    "instrument_token": 0,
                    "last_price": None,
                    "ohlc": {},
                    "volume": 0,
                    "depth": {"buy": [], "sell": []},
                    "is_simulated": True,
                    "is_error": True,
                    "error": f"No live Kite token and yfinance quote unavailable for {instrument}.",
                }
            return {
                "instrument_token": 123456,
                "last_price": 93.4500,
                "ohlc": {"open": 93.4200, "high": 93.5200, "low": 93.3800, "close": 93.4100},
                "volume": 850000,
                "average_price": 93.4425,
                "depth": {
                    "buy": [{"price": 93.4500, "quantity": 120, "orders": 8}],
                    "sell": [{"price": 93.4525, "quantity": 95, "orders": 6}],
                },
                "is_simulated": True,
                "is_error": False,
                "sim_reason": "No Kite access token configured",
            }

        try:
            resp = requests.get(f"{self.base_url}/quote", headers=self.headers, params={"i": instrument}, timeout=5)
            if resp.status_code == 200:
                q_data = resp.json().get("data", {}).get(instrument)
                if q_data:
                    q_data["is_simulated"] = False
                    q_data["is_error"] = False
                    self.last_error = None
                    return q_data
                err = f"Kite quote returned empty data for {instrument}"
            else:
                err = f"Kite quote HTTP {resp.status_code}: {resp.text[:200]}"
        except Exception as exc:
            err = f"Kite quote request failed for {instrument}: {exc}"

        logger.warning(err)
        self.last_error = err
        return {
            "instrument_token": 0,
            "last_price": None,
            "ohlc": {},
            "volume": 0,
            "depth": {"buy": [], "sell": []},
            "is_simulated": False,
            "is_error": True,
            "error": err,
        }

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
        """Places an order with exchange-appropriate tick rounding."""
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
            "validity": "DAY",
        }

        if not self.access_token or not settings.ENABLE_LIVE_ORDER_ROUTING:
            sim_id = f"KITE_SIM_{hashlib.md5(str(payload).encode()).hexdigest()[:10].upper()}"
            return {
                "order_id": sim_id,
                "status": "TRIGGER PENDING" if order_type in ("SL", "SL-M") else "COMPLETE",
                "message": "Order simulated successfully in sandbox mode.",
                "is_simulated": True,
                "data": payload,
            }

        try:
            resp = requests.post(f"{self.base_url}/orders/{variety}", headers=self.headers, data=payload, timeout=8)
            data = resp.json()
            if resp.status_code != 200 or data.get("status") == "error":
                err = f"Kite place_order error ({resp.status_code}): {data.get('message', resp.text[:200])}"
                logger.error(err)
                self.last_error = err
                return {"status": "ERROR", "message": err, "is_error": True, "raw": data}
            self.last_error = None
            result = data.get("data", data)
            if isinstance(result, dict):
                result["status"] = result.get("status", "SUBMITTED")
                result["is_simulated"] = False
            return result
        except Exception as exc:
            err = f"Kite place_order failed: {exc}"
            logger.error(err)
            self.last_error = err
            return {"status": "ERROR", "message": err, "is_error": True}


kite_client = KiteClient()

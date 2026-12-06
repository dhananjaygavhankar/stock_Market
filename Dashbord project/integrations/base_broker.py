"""
Abstract Base Broker Interface for Quantitative Trading System.
Defines standard contracts for Zerodha, Upstox, and Sahi broker implementations.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List

class BaseBroker(ABC):
    """Abstract Base Class for Broker Gateways."""

    @abstractmethod
    def get_login_url(self) -> str:
        """Returns OAuth / API authentication login URL."""
        pass

    @abstractmethod
    def generate_session(self, request_token: str) -> Dict[str, Any]:
        """Exchanges authorization code / request token for active session token."""
        pass

    @abstractmethod
    def get_profile(self) -> Dict[str, Any]:
        """Retrieves user profile and account details."""
        pass

    @abstractmethod
    def get_margins(self) -> Dict[str, Any]:
        """Retrieves cash balances and margin availability."""
        pass

    @abstractmethod
    def get_positions(self) -> Dict[str, List[Dict[str, Any]]]:
        """Retrieves active positions."""
        pass

    @abstractmethod
    def get_orders(self) -> List[Dict[str, Any]]:
        """Retrieves today's order log."""
        pass

    @abstractmethod
    def get_holdings(self) -> List[Dict[str, Any]]:
        """Retrieves long-term equity holdings from demat portfolio."""
        pass

    @abstractmethod
    def get_quote(self, symbol: str, exchange: str = "CDS") -> Dict[str, Any]:
        """Retrieves live Level-2 market quote and depth."""
        pass

    @abstractmethod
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
        trigger_price: float = 0.0
    ) -> Dict[str, Any]:
        """Places an order with exchange tick compliance."""
        pass

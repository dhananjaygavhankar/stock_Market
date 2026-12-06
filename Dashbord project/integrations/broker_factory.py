"""
Broker Factory & Routing Engine.
Dynamically resolves and supplies active broker instance (ZERODHA, UPSTOX, SAHI)
based on settings.BROKER or runtime user selection.
"""

from typing import Dict, Type
from config.settings import settings
from integrations.base_broker import BaseBroker
from integrations.kite_client import kite_client, KiteClient
from integrations.upstox_client import upstox_client, UpstoxClient
from integrations.sahi_client import sahi_client, SahiClient

BROKER_REGISTRY: Dict[str, BaseBroker] = {
    "ZERODHA": kite_client,
    "UPSTOX": upstox_client,
    "SAHI": sahi_client
}

def get_active_broker(broker_name: str = None) -> BaseBroker:
    """
    Returns configured or requested broker instance:
    Defaults to settings.BROKER (default: ZERODHA).
    """
    name = (broker_name or settings.BROKER).upper().strip()
    broker = BROKER_REGISTRY.get(name)
    if not broker:
        # Fallback to Zerodha Kite
        return kite_client
    return broker

def list_supported_brokers() -> list:
    """Returns list of supported broker identifiers."""
    return list(BROKER_REGISTRY.keys())

"""
Tick Engine & Pricing Precision Rules for Indian Markets.
Guarantees 100% exchange compliance with CDS (0.0025) and NSE (0.05) tick boundaries.
"""

from typing import Tuple

TICK_CDS = 0.0025  # 0.25 paise for Currency Derivatives
TICK_NSE = 0.05    # 5 paise for Equity / Futures

def round_to_tick(price: float, tick_size: float = TICK_CDS) -> float:
    """
    Rounds a given price or trigger price to the nearest allowable exchange tick size.
    Prevents Kite error 16283: 'Order price is not a multiple of tick size'.
    """
    if price is None or price <= 0:
        return 0.0
    steps = round(float(price) / tick_size)
    rounded = steps * tick_size
    # Currency derivatives use 4 decimals (e.g. 93.4525), equity uses 2 decimals
    decimals = 4 if tick_size < 0.01 else 2
    return round(rounded, decimals)

def format_paise_delta(pnl_paise: float) -> str:
    """Formats a paise delta with sign."""
    sign = "+" if pnl_paise >= 0 else ""
    return f"{sign}{pnl_paise:.2f}p"

def calculate_cds_pnl(
    entry_price: float,
    exit_price: float,
    quantity: int,
    direction: str,
    friction: float = 35.0
) -> Tuple[float, float, float, float]:
    """
    Calculates CDS gross and net PnL for Currency Futures (1 Lot = 1,000 Units).
    Returns (gross_pnl_inr, net_pnl_inr, delta_paise, return_pct).
    """
    entry = float(entry_price)
    exit_p = float(exit_price)
    qty = int(quantity)

    if direction.upper() in ("LONG", "BUY"):
        price_diff = exit_p - entry
    else:
        price_diff = entry - exit_p

    delta_paise = price_diff * 100.0
    gross_pnl = price_diff * qty
    net_pnl = gross_pnl - float(friction)
    invested_margin = (entry * qty) * 0.03  # Approximate ~3% margin for CDS NRML
    return_pct = (net_pnl / invested_margin * 100.0) if invested_margin > 0 else 0.0

    return round(gross_pnl, 2), round(net_pnl, 2), round(delta_paise, 4), round(return_pct, 4)

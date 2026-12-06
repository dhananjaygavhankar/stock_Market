"""
Order Flow & Spot Basis Analysis Engine.
Analyzes Level-2 order book depth, buyer vs seller imbalance, and futures-to-spot basis.
"""

from typing import Dict, Any, List

def analyze_order_book_depth(depth_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parses Kite Level-2 market depth (buy/sell 5 best bids/asks).
    Computes total buy qty, total sell qty, imbalance ratio, and spread.
    """
    buy_entries: List[Dict[str, Any]] = depth_data.get("buy", [])
    sell_entries: List[Dict[str, Any]] = depth_data.get("sell", [])

    total_buy_qty = sum(entry.get("quantity", 0) for entry in buy_entries)
    total_sell_qty = sum(entry.get("quantity", 0) for entry in sell_entries)

    best_bid = buy_entries[0].get("price", 0.0) if buy_entries else 0.0
    best_ask = sell_entries[0].get("price", 0.0) if sell_entries else 0.0
    spread = round(best_ask - best_bid, 4) if (best_ask and best_bid) else 0.0025

    total_vol = total_buy_qty + total_sell_qty
    buy_ratio = round((total_buy_qty / total_vol) * 100.0, 1) if total_vol > 0 else 50.0
    sell_ratio = round((total_sell_qty / total_vol) * 100.0, 1) if total_vol > 0 else 50.0

    if buy_ratio >= 60.0:
        flow_verdict = "AGGRESSIVE_BUYERS_DOMINATING"
    elif sell_ratio >= 60.0:
        flow_verdict = "AGGRESSIVE_SELLERS_DOMINATING"
    else:
        flow_verdict = "BALANCED_ORDER_FLOW"

    return {
        "total_buy_qty": total_buy_qty,
        "total_sell_qty": total_sell_qty,
        "buy_ratio_pct": buy_ratio,
        "sell_ratio_pct": sell_ratio,
        "best_bid": best_bid,
        "best_ask": best_ask,
        "bid_ask_spread": spread,
        "verdict": flow_verdict
    }

def calculate_futures_basis(futures_ltp: float, spot_price: float) -> Dict[str, Any]:
    """
    Computes currency futures basis (Futures LTP - Spot USDINR=X).
    Basis is typically positive (forward premium in INR).
    """
    basis_inr = round(float(futures_ltp) - float(spot_price), 4)
    basis_paise = round(basis_inr * 100.0, 2)

    return {
        "futures_ltp": futures_ltp,
        "spot_price": spot_price,
        "basis_inr": basis_inr,
        "basis_paise": basis_paise,
        "status": "NORMAL_CONTANGO" if basis_inr >= 0 else "BACKWARDATION_INVERSION"
    }

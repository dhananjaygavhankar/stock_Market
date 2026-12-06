"""
risk_engine.py
==============
Institutional Capital Protection, Contract Specification & Monetary Risk Engine.
Strictly implements Section 2, Section 6, and Section 10 of Master Prompt V4.0:
  - Account Baseline: Initial Capital ₹6,000, Max Simultaneous Positions: 1, Max Lots: 1.
  - Preferred Risk per Trade: ₹30.00.
  - Absolute Maximum Risk per Trade: ₹60.00 (all inclusive).
  - Maximum Daily Loss: ₹100.00 | Maximum Weekly Loss: ₹200.00.
  - Full Statutory Cost Modeling: Brokerage, STT, Exchange Turnover, GST, SEBI Fee, Stamp Duty.
  - Realistic Slippage Simulation (1 tick entry + 1 tick exit).
  - Hard Gates: Immediate rejection if net risk > ₹60 or margin insufficient.
  - Strict Prohibition: Never artificially tighten stop-loss or scale up lots.
"""

from __future__ import annotations
import math
from typing import Dict, Any, Optional, Tuple
import logging

logger = logging.getLogger("AnalyticsEngine.RiskEngine")


class ContractSpecs:
    """Verified exchange contract specifications."""
    def __init__(
        self,
        symbol: str = "USDINR26DECFUT",
        exchange: str = "CDS",
        lot_size: int = 1000,
        contract_multiplier: float = 1000.0,
        tick_size: float = 0.0025,
        approx_margin_per_lot: float = 2300.0,
    ):
        self.symbol = symbol
        self.exchange = exchange
        self.lot_size = lot_size
        self.contract_multiplier = contract_multiplier
        self.tick_size = tick_size
        self.approx_margin_per_lot = approx_margin_per_lot


class RiskEngine:
    """
    Calculates exact gross and net monetary risk, validates hard risk gates,
    and enforces capital preservation rules.
    """

    DEFAULT_ACCOUNT_CAPITAL = 6000.0
    PREFERRED_RISK_LIMIT = 30.0
    ABSOLUTE_MAX_RISK_LIMIT = 60.0
    MAX_DAILY_LOSS = 100.0
    MAX_WEEKLY_LOSS = 200.0
    MAX_PERMITTED_LOTS = 1

    def __init__(self, specs: Optional[ContractSpecs] = None):
        self.specs = specs or ContractSpecs()

    def round_to_tick(self, price: float) -> float:
        """Enforces 0.0025 tick-size compliance."""
        ts = self.specs.tick_size
        return round(round(price / ts) * ts, 4)

    def calculate_transaction_costs(
        self,
        entry_price: float,
        exit_price: float,
        quantity_lots: int = 1,
        brokerage_per_order: float = 12.50,
    ) -> Dict[str, float]:
        """
        Calculates round-trip brokerage and statutory exchange charges.
        Adheres to Master Prompt specification: Estimated brokerage and charges (~₹35 round trip for CDS 1-lot).
        """
        units = quantity_lots * self.specs.lot_size
        turnover_buy = entry_price * units
        turnover_sell = exit_price * units
        total_turnover = turnover_buy + turnover_sell

        # 1. Brokerage (buy + sell, ~₹25 round-trip for 1 lot currency)
        brokerage = brokerage_per_order * 2.0

        # 2. Exchange turnover charge
        exchange_charges = total_turnover * 0.000009

        # 3. GST (18%)
        gst = (brokerage + exchange_charges) * 0.18

        # 4. SEBI turnover fee
        sebi_charges = total_turnover * 0.000001

        # 5. Stamp Duty (on buy turnover only)
        stamp_duty = turnover_buy * 0.00002

        statutory_total = exchange_charges + gst + sebi_charges + stamp_duty
        total_costs = brokerage + statutory_total

        return {
            "brokerage": round(brokerage, 2),
            "exchange_charges": round(exchange_charges, 2),
            "gst": round(gst, 2),
            "sebi_charges": round(sebi_charges, 2),
            "stamp_duty": round(stamp_duty, 2),
            "total_statutory": round(statutory_total, 2),
            "total_transaction_costs": round(total_costs, 2),
        }

    def calculate_estimated_slippage(
        self,
        quantity_lots: int = 1,
        slippage_ticks_per_leg: int = 1,
    ) -> float:
        """
        Models market impact/slippage:
        1 tick slippage on entry + 1 tick on exit = 2 ticks total.
        For USDINR: 2 ticks = 0.0050 per unit * 1000 = ₹5.00 per lot.
        """
        units = quantity_lots * self.specs.lot_size
        total_ticks = slippage_ticks_per_leg * 2
        price_impact = total_ticks * self.specs.tick_size
        return round(price_impact * units, 2)

    def audit_trade_risk(
        self,
        direction: str,
        entry_price: float,
        stop_loss_price: float,
        target_1_price: float,
        target_2_price: Optional[float] = None,
        account_equity: float = DEFAULT_ACCOUNT_CAPITAL,
        available_margin: float = DEFAULT_ACCOUNT_CAPITAL,
        realized_daily_pnl: float = 0.0,
        realized_weekly_pnl: float = 0.0,
        quantity_lots: int = 1,
    ) -> Dict[str, Any]:
        """
        Full risk and capital affordability audit against mandatory hard gates.
        """
        report: Dict[str, Any] = {
            "approved": False,
            "verdict": "REJECTED",
            "reason": "",
            "contract": self.specs.symbol,
            "quantity_lots": quantity_lots,
            "units": quantity_lots * self.specs.lot_size,
            "entry": self.round_to_tick(entry_price),
            "stop_loss": self.round_to_tick(stop_loss_price),
            "target_1": self.round_to_tick(target_1_price),
            "target_2": self.round_to_tick(target_2_price) if target_2_price else None,
            "gross_risk": 0.0,
            "transaction_costs": 0.0,
            "slippage": 0.0,
            "net_risk": 0.0,
            "net_reward_1": 0.0,
            "net_rr_1": 0.0,
            "required_margin": 0.0,
            "risk_pct_of_capital": 0.0,
            "hard_gate_failures": [],
        }

        # Validate basic direction & prices
        if direction not in ["BUY", "SELL"]:
            report["reason"] = f"Invalid direction '{direction}'."
            return report

        if quantity_lots > self.MAX_PERMITTED_LOTS:
            report["hard_gate_failures"].append(
                f"Lot quantity {quantity_lots} exceeds maximum permitted lots ({self.MAX_PERMITTED_LOTS})."
            )

        # Calculate stop-loss distance
        if direction == "BUY":
            stop_dist = report["entry"] - report["stop_loss"]
            reward_dist_1 = report["target_1"] - report["entry"]
        else:
            stop_dist = report["stop_loss"] - report["entry"]
            reward_dist_1 = report["entry"] - report["target_1"]

        if stop_dist <= 0:
            report["reason"] = "Stop loss must be placed on the opposite side of entry."
            report["hard_gate_failures"].append(report["reason"])
            return report

        units = quantity_lots * self.specs.lot_size
        gross_risk = round(stop_dist * units, 2)
        gross_reward_1 = round(reward_dist_1 * units, 2)

        costs = self.calculate_transaction_costs(report["entry"], report["stop_loss"], quantity_lots)
        slippage = self.calculate_estimated_slippage(quantity_lots)
        total_friction = costs["total_transaction_costs"] + slippage

        net_risk = round(gross_risk + total_friction, 2)
        net_reward_1 = round(gross_reward_1 - total_friction, 2)
        net_rr = round(net_reward_1 / net_risk, 2) if net_risk > 0 else 0.0

        required_margin = self.specs.approx_margin_per_lot * quantity_lots
        risk_pct = round((net_risk / account_equity) * 100.0, 2) if account_equity > 0 else 0.0

        report.update({
            "gross_risk": gross_risk,
            "transaction_costs": costs["total_transaction_costs"],
            "slippage": slippage,
            "net_risk": net_risk,
            "net_reward_1": net_reward_1,
            "net_rr_1": net_rr,
            "required_margin": required_margin,
            "risk_pct_of_capital": risk_pct,
            "cost_breakdown": costs,
        })

        # --- MANDATORY HARD GATES ---
        # 1. Absolute Maximum Risk per Trade <= ₹60.00
        if net_risk > self.ABSOLUTE_MAX_RISK_LIMIT:
            report["hard_gate_failures"].append(
                f"Net Risk ₹{net_risk:.2f} exceeds absolute ceiling of ₹{self.ABSOLUTE_MAX_RISK_LIMIT:.2f}."
            )

        # 2. Margin Affordability Check
        if available_margin < required_margin:
            report["hard_gate_failures"].append(
                f"Available margin (₹{available_margin:.2f}) < required margin (₹{required_margin:.2f})."
            )

        # 3. Daily Loss Capacity Check (Max ₹100 daily realized loss)
        if realized_daily_pnl <= -self.MAX_DAILY_LOSS:
            report["hard_gate_failures"].append(
                f"Daily loss limit reached (Realized: ₹{realized_daily_pnl:.2f} <= -₹{self.MAX_DAILY_LOSS:.2f})."
            )
        elif (realized_daily_pnl - net_risk) < -self.MAX_DAILY_LOSS:
            report["hard_gate_failures"].append(
                f"Taking this trade could exceed daily loss limit (Capacity left: ₹{self.MAX_DAILY_LOSS + realized_daily_pnl:.2f})."
            )

        # 4. Weekly Loss Capacity Check (Max ₹200 weekly realized loss)
        if realized_weekly_pnl <= -self.MAX_WEEKLY_LOSS:
            report["hard_gate_failures"].append(
                f"Weekly loss limit reached (Realized: ₹{realized_weekly_pnl:.2f} <= -₹{self.MAX_WEEKLY_LOSS:.2f})."
            )

        # Final Approval Determination
        if report["hard_gate_failures"]:
            report["approved"] = False
            report["verdict"] = "CAPITAL_INSUFFICIENT_FOR_CONTRACT_RISK"
            report["reason"] = "; ".join(report["hard_gate_failures"])
        else:
            report["approved"] = True
            report["verdict"] = "RISK_VALIDATED_APPROVED"
            report["reason"] = "All capital affordability, risk limits, and margin gates passed."

        return report


class EquitySpecs:
    """Exchange specifications for Indian Equities (NSE/BSE cash & swing)."""

    def __init__(
        self,
        symbol: str = "RELIANCE",
        exchange: str = "NSE",
        tick_size: float = 0.05,
        lot_size: int = 1,
        product: str = "CNC",
    ):
        self.symbol = symbol
        self.exchange = exchange.upper()
        self.tick_size = tick_size
        self.lot_size = lot_size
        self.product = product.upper()


class EquityRiskEngine:
    """
    Position sizing, statutory equity fee modeling (CNC / MIS), and stop-loss risk auditing for NSE/BSE stocks.
    """

    def __init__(self, specs: Optional[EquitySpecs] = None):
        self.specs = specs or EquitySpecs()

    def round_to_tick(self, price: float) -> float:
        ts = self.specs.tick_size
        return round(round(float(price) / ts) * ts, 2)

    def calculate_equity_costs(
        self,
        entry_price: float,
        exit_price: float,
        shares: int,
        product: Optional[str] = None,
    ) -> Dict[str, float]:
        """Models Indian equity CNC (delivery) or MIS (intraday) statutory costs & Zerodha brokerage."""
        prod = (product or self.specs.product).upper()
        buy_val = entry_price * shares
        sell_val = exit_price * shares
        turnover = buy_val + sell_val

        if prod == "CNC":
            brokerage = 0.0
            stt = turnover * 0.001  # 0.1% on both buy & sell delivery
            stamp_duty = buy_val * 0.00015  # 0.015%
            dp_charge = 15.93  # CDSL DP charge on sell
        else:
            brokerage = min(20.0, buy_val * 0.0003) + min(20.0, sell_val * 0.0003)
            stt = sell_val * 0.00025  # 0.025% on sell side intraday
            stamp_duty = buy_val * 0.00003  # 0.003%
            dp_charge = 0.0

        exchange_txn = turnover * 0.0000297  # NSE equity txn fee
        sebi_fee = turnover * 0.000001
        gst = (brokerage + exchange_txn + sebi_fee) * 0.18
        total_costs = brokerage + stt + stamp_duty + exchange_txn + sebi_fee + gst + dp_charge

        return {
            "brokerage": round(brokerage, 2),
            "stt": round(stt, 2),
            "stamp_duty": round(stamp_duty, 2),
            "exchange_txn": round(exchange_txn, 2),
            "gst": round(gst, 2),
            "dp_charge": round(dp_charge, 2),
            "total_transaction_costs": round(total_costs, 2),
        }

    def calculate_position_sizing(
        self,
        capital: float,
        entry_price: float,
        stop_loss_price: float,
        target_price: float,
        risk_pct_of_capital: float = 0.015,
        max_allocation_pct: float = 0.25,
    ) -> Dict[str, Any]:
        """Computes share quantity based on monetary risk budget and max capital allocation."""
        entry = self.round_to_tick(entry_price)
        sl = self.round_to_tick(stop_loss_price)
        target = self.round_to_tick(target_price)

        if entry <= 0 or sl <= 0 or sl >= entry:
            return {
                "approved": False,
                "shares": 0,
                "reason": "For equity long sizing, stop_loss must be > 0 and strictly below entry_price.",
            }

        risk_per_share = entry - sl
        reward_per_share = max(0.0, target - entry)
        max_risk_inr = capital * risk_pct_of_capital
        max_alloc_inr = capital * max_allocation_pct

        shares_by_risk = int(math.floor(max_risk_inr / risk_per_share))
        shares_by_cap = int(math.floor(max_alloc_inr / entry))
        shares = max(0, min(shares_by_risk, shares_by_cap))

        if shares <= 0:
            return {
                "approved": False,
                "shares": 0,
                "entry": entry,
                "stop_loss": sl,
                "target": target,
                "reason": f"Capital ₹{capital:,.0f} / risk budget ₹{max_risk_inr:,.0f} insufficient for 1 share at ₹{entry:,.2f} (SL dist ₹{risk_per_share:.2f}).",
            }

        costs = self.calculate_equity_costs(entry, sl, shares)
        gross_risk = round(risk_per_share * shares, 2)
        net_risk = round(gross_risk + costs["total_transaction_costs"], 2)
        gross_reward = round(reward_per_share * shares, 2)
        rr = round(reward_per_share / risk_per_share, 2) if risk_per_share > 0 else 0.0

        return {
            "approved": True,
            "shares": shares,
            "position_value": round(entry * shares, 2),
            "entry": entry,
            "stop_loss": sl,
            "target": target,
            "gross_risk_inr": gross_risk,
            "estimated_costs_inr": costs["total_transaction_costs"],
            "net_risk_inr": net_risk,
            "gross_reward_inr": gross_reward,
            "reward_risk_ratio": rr,
            "costs_breakdown": costs,
        }


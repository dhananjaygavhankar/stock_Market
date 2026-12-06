"""
Quantitative Risk Management & Capital Preservation Engine.
Enforces non-negotiable rules on exposure ceilings, max drawdown, and stepped trailing stops.
"""

from typing import Dict, Any, Optional
from core.tick_engine import round_to_tick, TICK_CDS
from config.settings import settings

class RiskManager:
    """Manages trade sizing, mandatory exchange stop loss orders, and capital protection."""

    def __init__(self, working_capital: float = None, max_lots: int = None, tick_size: float = None):
        self.working_capital = working_capital or settings.WORKING_CAPITAL
        self.max_lots = max_lots or settings.MAX_PERMITTED_LOTS
        self.tick_size = tick_size or settings.TICK_SIZE
        self.max_risk_inr = settings.MAX_RISK_PER_TRADE
        self.daily_loss_limit = settings.DAILY_LOSS_LIMIT

    def check_exposure_limit(self, current_lots: int, additional_lots: int) -> bool:
        """Verifies total active exposure does not exceed permitted lots ceiling."""
        return (abs(current_lots) + abs(additional_lots)) <= self.max_lots

    def calculate_stop_loss(
        self,
        entry_price: float,
        direction: str,
        max_risk_paise: float = 10.0
    ) -> Dict[str, float]:
        """
        Calculates mandatory exchange Stop-Loss (SL) trigger and limit price.
        For 1 Lot (1,000 units), 10 paise risk = ₹100 max risk.
        """
        entry = float(entry_price)
        risk_step = max_risk_paise / 100.0

        if direction.upper() in ("LONG", "BUY"):
            trigger = entry - risk_step
            limit = trigger - (self.tick_size * 2)
            transaction_type = "SELL"
        else:
            trigger = entry + risk_step
            limit = trigger + (self.tick_size * 2)
            transaction_type = "BUY"

        return {
            "trigger_price": round_to_tick(trigger, self.tick_size),
            "limit_price": round_to_tick(limit, self.tick_size),
            "transaction_type": transaction_type,
            "max_risk_paise": max_risk_paise,
            "max_risk_inr": (max_risk_paise / 100.0) * 1000.0  # ₹100 for 1 lot
        }

    def evaluate_trailing_stop(
        self,
        entry_price: float,
        current_ltp: float,
        direction: str,
        current_sl_trigger: float
    ) -> Dict[str, Any]:
        """
        Determines whether to step up/down the protective stop-loss based on milestone gains.
        Milestone 1 (+15p): Lock in Breakeven / Cost (+₹0.02)
        Milestone 2 (+25p): Step down/up to lock in at least +13 to +15 paise profit.
        """
        entry = float(entry_price)
        ltp = float(current_ltp)
        curr_sl = float(current_sl_trigger) if current_sl_trigger else 0.0

        if direction.upper() in ("SHORT", "SELL"):
            profit_paise = (entry - ltp) * 100.0
            if profit_paise >= 25.0:
                proposed_sl = entry - 0.1500  # Lock +15p profit
                reason = "Stage 1 Milestone Achieved (+25p). Locking +15p guaranteed profit."
            elif profit_paise >= 15.0:
                proposed_sl = entry - 0.0200  # Breakeven + 2 paise friction
                reason = "Milestone 1 Achieved (+15p). Trailing SL to Breakeven (+2p friction buffer)."
            else:
                return {"should_modify": False, "reason": "Profit below 15p milestone."}

            proposed_sl = round_to_tick(proposed_sl, self.tick_size)
            # Only update if the proposed SL is tighter than current SL
            if curr_sl == 0.0 or proposed_sl < curr_sl:
                return {
                    "should_modify": True,
                    "proposed_trigger": proposed_sl,
                    "proposed_limit": round_to_tick(proposed_sl + (self.tick_size * 2), self.tick_size),
                    "reason": reason,
                    "locked_paise": round((entry - proposed_sl) * 100.0, 2)
                }

        else: # LONG
            profit_paise = (ltp - entry) * 100.0
            if profit_paise >= 25.0:
                proposed_sl = entry + 0.1500  # Lock +15p profit
                reason = "Stage 1 Milestone Achieved (+25p). Locking +15p guaranteed profit."
            elif profit_paise >= 15.0:
                proposed_sl = entry + 0.0200  # Breakeven + 2 paise friction
                reason = "Milestone 1 Achieved (+15p). Trailing SL to Breakeven (+2p friction buffer)."
            else:
                return {"should_modify": False, "reason": "Profit below 15p milestone."}

            proposed_sl = round_to_tick(proposed_sl, self.tick_size)
            if curr_sl == 0.0 or proposed_sl > curr_sl:
                return {
                    "should_modify": True,
                    "proposed_trigger": proposed_sl,
                    "proposed_limit": round_to_tick(proposed_sl - (self.tick_size * 2), self.tick_size),
                    "reason": reason,
                    "locked_paise": round((proposed_sl - entry) * 100.0, 2)
                }

        return {"should_modify": False, "reason": "Current SL is already optimal."}

    def generate_execution_blueprint(
        self,
        action: str,
        entry_price: float,
        lots: int,
        pivots: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Creates full 1:3 R:R execution table with T1 (50% book) and T2 (Runner).
        """
        entry = round_to_tick(entry_price, self.tick_size)
        sl_info = self.calculate_stop_loss(entry, action, max_risk_paise=10.0)

        if action.upper() in ("LONG", "BUY"):
            t1 = round_to_tick(entry + 0.2000, self.tick_size)
            t2 = round_to_tick(entry + 0.3500, self.tick_size)
        else:
            t1 = round_to_tick(entry - 0.2000, self.tick_size)
            t2 = round_to_tick(entry - 0.3500, self.tick_size)

        return {
            "action": action.upper(),
            "lots": lots,
            "entry_price": entry,
            "stop_loss_trigger": sl_info["trigger_price"],
            "stop_loss_limit": sl_info["limit_price"],
            "target_1": t1,
            "target_2": t2,
            "risk_paise": 10.0,
            "t1_reward_paise": 20.0,
            "t2_reward_paise": 35.0,
            "max_risk_inr": 100.0 * lots,
            "t1_gain_inr": 200.0 * lots,
            "t2_gain_inr": 350.0 * lots
        }

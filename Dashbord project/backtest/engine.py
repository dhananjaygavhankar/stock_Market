"""
High-Fidelity Quantitative Backtesting Engine.
Simulates realistic execution with zero lookahead bias (signals on bar t close fill at bar t+1 open),
exchange tick compliance, statutory friction, slippage, and stepped trailing stops.
"""

import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime
import pandas as pd
from core.tick_engine import round_to_tick, calculate_cds_pnl, TICK_CDS
from core.regime_engine import classify_market_regime
from core.risk_manager import RiskManager
from backtest.metrics import calculate_performance_metrics


class BacktestEngine:
    """Event-Driven Quantitative Backtester."""

    def __init__(
        self,
        initial_capital: float = 8800.0,
        lots_per_trade: int = 1,
        friction_per_trade: float = 35.0,
        tick_size: float = TICK_CDS,
        slippage_ticks: int = 1,
    ):
        self.initial_capital = initial_capital
        self.lots = lots_per_trade
        self.friction = friction_per_trade
        self.tick_size = tick_size
        self.slippage_paise = (slippage_ticks * tick_size) * 100.0
        self.risk_manager = RiskManager(
            working_capital=initial_capital,
            max_lots=lots_per_trade,
            tick_size=tick_size,
        )

    def run(self, df: pd.DataFrame, strategy) -> Dict[str, Any]:
        """
        Executes backtest of strategy against OHLCV DataFrame without lookahead bias.
        Signals formed on bar t close are executed at bar t+1 open.
        """
        if df.empty or len(df) < 30:
            raise ValueError("Insufficient candle history for backtesting.")

        signals_df = strategy.generate_signals(df.copy())
        trades: List[Dict[str, Any]] = []
        equity = [self.initial_capital]
        equity_dates = [signals_df.iloc[0].get("timestamp", datetime.now())]

        in_trade = False
        current_trade: Dict[str, Any] = {}
        pending_entry: Optional[Dict[str, Any]] = None
        active_capital = self.initial_capital

        stop_loss_paise = strategy.params.get("stop_loss_paise", 10.0)
        target_1_paise = strategy.params.get("target_1_paise", 20.0)
        target_2_paise = strategy.params.get("target_2_paise", strategy.params.get("target_paise", 35.0))

        for i in range(1, len(signals_df)):
            row = signals_df.iloc[i]
            ts = row.get("timestamp", row.name if isinstance(row.name, datetime) else datetime.now())
            high = float(row["high"])
            low = float(row["low"])
            close = float(row["close"])
            open_p = float(row["open"])

            # 0. Execute any pending signal from previous bar's close at current bar's open
            if not in_trade and pending_entry is not None:
                direction = pending_entry["direction"]
                entry_price = round_to_tick(open_p, self.tick_size)
                if direction == "LONG":
                    entry_price = round_to_tick(entry_price + (self.slippage_paise / 100.0), self.tick_size)
                    sl_price = round_to_tick(entry_price - (stop_loss_paise / 100.0), self.tick_size)
                else:
                    entry_price = round_to_tick(entry_price - (self.slippage_paise / 100.0), self.tick_size)
                    sl_price = round_to_tick(entry_price + (stop_loss_paise / 100.0), self.tick_size)

                current_trade = {
                    "trade_id": f"TRD_{uuid.uuid4().hex[:8].upper()}",
                    "strategy_name": strategy.name,
                    "symbol": signals_df.iloc[0].get("symbol", "USDINR26DECFUT"),
                    "direction": direction,
                    "entry_time": ts,
                    "entry_price": entry_price,
                    "sl_price": sl_price,
                    "quantity": self.lots * 1000,
                    "market_regime": pending_entry["regime"],
                    "ai_confidence": pending_entry["heuristic_confidence"],
                    "confidence_source": "heuristic_backtest",
                }
                in_trade = True
                pending_entry = None

            # 1. Manage Active Position (Exits, Stop Loss, Trailing SL, Targets)
            if in_trade:
                entry_p = current_trade["entry_price"]
                direction = current_trade["direction"]
                sl_p = current_trade["sl_price"]
                exit_occurred = False
                exit_price = close
                exit_reason = "END_OF_BAR"

                if direction == "LONG":
                    if low <= sl_p:
                        exit_price = sl_p - (self.slippage_paise / 100.0)
                        exit_reason = "STOP_LOSS"
                        exit_occurred = True
                    elif high >= entry_p + (target_2_paise / 100.0):
                        exit_price = entry_p + (target_2_paise / 100.0)
                        exit_reason = "TARGET_2"
                        exit_occurred = True
                    elif high >= entry_p + (target_1_paise / 100.0):
                        current_trade["sl_price"] = max(current_trade["sl_price"], round_to_tick(entry_p + 0.0200, self.tick_size))
                else:
                    if high >= sl_p:
                        exit_price = sl_p + (self.slippage_paise / 100.0)
                        exit_reason = "STOP_LOSS"
                        exit_occurred = True
                    elif low <= entry_p - (target_2_paise / 100.0):
                        exit_price = entry_p - (target_2_paise / 100.0)
                        exit_reason = "TARGET_2"
                        exit_occurred = True
                    elif low <= entry_p - (target_1_paise / 100.0):
                        current_trade["sl_price"] = min(current_trade["sl_price"], round_to_tick(entry_p - 0.0200, self.tick_size))

                # Exit on prior bar's opposite signal at this bar's open
                prev_sig = signals_df.iloc[i - 1].get("entry_signal", 0)
                if not exit_occurred and ((direction == "LONG" and prev_sig == -1) or (direction == "SHORT" and prev_sig == 1)):
                    exit_price = open_p
                    exit_reason = "SIGNAL_REVERSAL"
                    exit_occurred = True

                if exit_occurred:
                    exit_price = round_to_tick(exit_price, self.tick_size)
                    gross_pnl, net_pnl, delta_paise, ret_pct = calculate_cds_pnl(
                        entry_price=entry_p,
                        exit_price=exit_price,
                        quantity=self.lots * 1000,
                        direction=direction,
                        friction=self.friction,
                    )
                    active_capital += net_pnl
                    equity.append(active_capital)
                    equity_dates.append(ts)

                    current_trade.update({
                        "exit_time": ts,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "pnl_gross": gross_pnl,
                        "pnl_net": net_pnl,
                        "pnl_paise": delta_paise,
                        "return_pct": ret_pct,
                        "friction_costs": self.friction,
                    })
                    trades.append(current_trade)
                    in_trade = False
                    current_trade = {}

            # 2. Evaluate Signal at Close of Bar i (will fill at Bar i+1 Open)
            if not in_trade and i < len(signals_df) - 1:
                sig = row.get("entry_signal", 0)
                if sig != 0:
                    direction = "LONG" if sig == 1 else "SHORT"
                    window_df = signals_df.iloc[max(0, i - 30): i + 1]
                    regime_info = classify_market_regime(window_df)
                    adx_val = float(regime_info.get("adx", 20.0))
                    heur_conf = round(min(0.95, max(0.45, 0.55 + (adx_val / 100.0))), 2)
                    pending_entry = {
                        "direction": direction,
                        "regime": regime_info["regime"],
                        "heuristic_confidence": heur_conf,
                    }

        # Close open position at dataset end
        if in_trade and current_trade:
            last_row = signals_df.iloc[-1]
            last_ts = last_row.get("timestamp", datetime.now())
            exit_price = round_to_tick(float(last_row["close"]), self.tick_size)
            gross_pnl, net_pnl, delta_paise, ret_pct = calculate_cds_pnl(
                entry_price=current_trade["entry_price"],
                exit_price=exit_price,
                quantity=self.lots * 1000,
                direction=current_trade["direction"],
                friction=self.friction,
            )
            active_capital += net_pnl
            equity.append(active_capital)
            equity_dates.append(last_ts)
            current_trade.update({
                "exit_time": last_ts,
                "exit_price": exit_price,
                "exit_reason": "DATASET_END",
                "pnl_gross": gross_pnl,
                "pnl_net": net_pnl,
                "pnl_paise": delta_paise,
                "return_pct": ret_pct,
                "friction_costs": self.friction,
            })
            trades.append(current_trade)

        trades_df = pd.DataFrame(trades)
        equity_df = pd.DataFrame({"timestamp": equity_dates, "equity": equity})

        metrics = calculate_performance_metrics(
            trades_df=trades_df,
            equity_curve=equity_df,
            initial_capital=self.initial_capital,
        )

        return {
            "strategy_name": strategy.name,
            "trades_df": trades_df,
            "equity_curve": equity_df,
            "metrics": metrics,
        }

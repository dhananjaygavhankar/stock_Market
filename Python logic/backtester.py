"""
backtester.py
=============
Institutional Out-of-Sample Backtesting & Walk-Forward Validation Engine.
Adheres strictly to Master Prompt V4.0 Section 9 and Section 17:
  - Chronological train/test split (zero future-leakage).
  - Walk-forward rolling validation folds.
  - Signal evaluation on completed bar close (t), simulated execution at next bar open (t+1).
  - Exact accounting for transaction costs, exchange taxes, and slippage on every trade.
  - Comprehensive metrics: Net expectancy (E), Win rate, Profit Factor, Max Drawdown, Consecutive Losses.
"""

from __future__ import annotations
import logging
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np

try:
    from .strategy_engine import StrategyEngine, evaluate_strategy
    from .risk_engine import RiskEngine, ContractSpecs
    from .market_regime import MarketRegimeEngine
except ImportError:
    from strategy_engine import StrategyEngine, evaluate_strategy
    from risk_engine import RiskEngine, ContractSpecs
    from market_regime import MarketRegimeEngine

logger = logging.getLogger("AnalyticsEngine.Backtester")


class TradeRecord:
    """Represents a simulated executed trade."""
    def __init__(
        self,
        trade_id: int,
        strategy: str,
        direction: str,
        entry_time: pd.Timestamp,
        entry_price: float,
        stop_loss: float,
        target_1: float,
        target_2: Optional[float],
        quantity_lots: int = 1,
        regime: str = "UNKNOWN",
    ):
        self.trade_id = trade_id
        self.strategy = strategy
        self.direction = direction
        self.entry_time = entry_time
        self.entry_price = entry_price
        self.stop_loss = stop_loss
        self.target_1 = target_1
        self.target_2 = target_2
        self.quantity_lots = quantity_lots
        self.regime = regime

        self.exit_time: Optional[pd.Timestamp] = None
        self.exit_price: Optional[float] = None
        self.exit_reason: str = "OPEN"
        self.gross_pnl: float = 0.0
        self.transaction_costs: float = 0.0
        self.slippage: float = 0.0
        self.net_pnl: float = 0.0
        self.holding_bars: int = 0
        self.is_winner: bool = False


class Backtester:
    """
    Simulates sequential trade execution across historical completed candles.
    """

    def __init__(
        self,
        specs: Optional[ContractSpecs] = None,
        strategy_name: str = "STRATEGY_1",
        account_capital: float = 6000.0,
    ):
        self.specs = specs or ContractSpecs()
        self.strategy_name = strategy_name
        self.account_capital = account_capital
        self.risk_engine = RiskEngine(specs=self.specs)
        self.strategy_engine = StrategyEngine()

    def run_backtest(
        self,
        df_1h: pd.DataFrame,
        df_4h: Optional[pd.DataFrame] = None,
        df_1d: Optional[pd.DataFrame] = None,
        train_test_split_ratio: float = 0.7,
    ) -> Dict[str, Any]:
        """
        Executes an out-of-sample backtest with chronological split.
        """
        if df_1h.empty or len(df_1h) < 50:
            return {"error": "Insufficient bars for backtesting."}

        total_bars = len(df_1h)
        split_idx = int(total_bars * train_test_split_ratio)

        in_sample_df = df_1h.iloc[:split_idx]
        out_of_sample_df = df_1h.iloc[split_idx:]

        logger.info("Running In-Sample backtest (%d bars)...", len(in_sample_df))
        in_sample_metrics, in_trades = self._simulate_dataset(in_sample_df, df_4h, df_1d)

        logger.info("Running Out-of-Sample backtest (%d bars)...", len(out_of_sample_df))
        out_sample_metrics, out_trades = self._simulate_dataset(out_of_sample_df, df_4h, df_1d)

        return {
            "strategy": self.strategy_name,
            "total_bars": total_bars,
            "in_sample": {
                "bars": len(in_sample_df),
                "metrics": in_sample_metrics,
                "trades_count": len(in_trades),
            },
            "out_of_sample": {
                "bars": len(out_of_sample_df),
                "metrics": out_sample_metrics,
                "trades_count": len(out_trades),
            },
        }

    def _simulate_dataset(
        self,
        df_1h: pd.DataFrame,
        df_4h: Optional[pd.DataFrame],
        df_1d: Optional[pd.DataFrame],
    ) -> Tuple[Dict[str, Any], List[TradeRecord]]:
        """
        Simulates execution loop bar-by-bar.
        """
        trades: List[TradeRecord] = []
        active_trade: Optional[TradeRecord] = None
        pending_signal: Optional[Dict[str, Any]] = None
        trade_id_counter = 1

        for i in range(30, len(df_1h)):
            curr_slice_1h = df_1h.iloc[: i + 1]
            curr_bar = curr_slice_1h.iloc[-1]
            curr_ts = curr_bar.name
            curr_close_ts = (
                curr_bar["close_timestamp"]
                if "close_timestamp" in curr_bar.index and pd.notna(curr_bar["close_timestamp"])
                else curr_ts + pd.Timedelta(hours=1)
            )

            # 1. Fill pending signal from previous bar's close at current bar's open
            if active_trade is None and pending_signal is not None:
                exec_price = self.risk_engine.round_to_tick(float(curr_bar["open"]))
                # Re-anchor SL and Target relative to actual fill price preserving structural distance
                if pending_signal["direction"] == "BUY":
                    sl_dist = pending_signal["entry"] - pending_signal["stop_loss"]
                    t1_dist = pending_signal["target_1"] - pending_signal["entry"]
                    fill_sl = self.risk_engine.round_to_tick(exec_price - sl_dist)
                    fill_t1 = self.risk_engine.round_to_tick(exec_price + t1_dist)
                else:
                    sl_dist = pending_signal["stop_loss"] - pending_signal["entry"]
                    t1_dist = pending_signal["entry"] - pending_signal["target_1"]
                    fill_sl = self.risk_engine.round_to_tick(exec_price + sl_dist)
                    fill_t1 = self.risk_engine.round_to_tick(exec_price - t1_dist)

                active_trade = TradeRecord(
                    trade_id=trade_id_counter,
                    strategy=pending_signal["strategy"],
                    direction=pending_signal["direction"],
                    entry_time=curr_ts,
                    entry_price=exec_price,
                    stop_loss=fill_sl,
                    target_1=fill_t1,
                    target_2=pending_signal["target_2"],
                    quantity_lots=1,
                )
                trade_id_counter += 1
                pending_signal = None

            # 2. Manage Active Trade on current bar (including entry bar)
            if active_trade is not None:
                active_trade.holding_bars += 1
                bar_high = float(curr_bar["high"])
                bar_low = float(curr_bar["low"])

                # Conservative assumption: check Stop-Loss before Target on intra-bar collisions
                if active_trade.direction == "BUY":
                    if bar_low <= active_trade.stop_loss:
                        self._close_trade(active_trade, curr_ts, active_trade.stop_loss, "STOP_LOSS_HIT")
                        trades.append(active_trade)
                        active_trade = None
                    elif bar_high >= active_trade.target_1:
                        self._close_trade(active_trade, curr_ts, active_trade.target_1, "TARGET_1_HIT")
                        trades.append(active_trade)
                        active_trade = None
                else:  # SELL
                    if bar_high >= active_trade.stop_loss:
                        self._close_trade(active_trade, curr_ts, active_trade.stop_loss, "STOP_LOSS_HIT")
                        trades.append(active_trade)
                        active_trade = None
                    elif bar_low <= active_trade.target_1:
                        self._close_trade(active_trade, curr_ts, active_trade.target_1, "TARGET_1_HIT")
                        trades.append(active_trade)
                        active_trade = None

                continue  # Wait until next bar close before evaluating new entry

            # 3. Evaluate Strategy Signal at bar close (only if next bar exists to fill)
            if i >= len(df_1h) - 1:
                continue

            # Point-in-time slices strictly completed on or before curr_close_ts (zero lookahead)
            if df_4h is not None and not df_4h.empty:
                if "close_timestamp" in df_4h.columns:
                    slice_4h = df_4h[df_4h["close_timestamp"] <= curr_close_ts]
                else:
                    slice_4h = df_4h[df_4h.index <= curr_ts]
            else:
                slice_4h = curr_slice_1h

            if df_1d is not None and not df_1d.empty:
                if "close_timestamp" in df_1d.columns:
                    slice_1d = df_1d[df_1d["close_timestamp"] <= curr_close_ts]
                else:
                    slice_1d = df_1d[df_1d.index <= curr_ts]
            else:
                slice_1d = curr_slice_1h

            mdata = {
                "1H": curr_slice_1h,
                "4H": slice_4h,
                "1D": slice_1d,
            }
            indicators_map = mdata

            config = {
                "strategy_name": self.strategy_name,
                "tick_size": self.specs.tick_size,
            }

            res = evaluate_strategy(mdata, indicators_map, self.specs.symbol, config)

            if res.get("status") in ["STRONG_CANDIDATE", "QUALIFIED"] and res.get("direction") in ["BUY", "SELL"]:
                audit = self.risk_engine.audit_trade_risk(
                    direction=res["direction"],
                    entry_price=res["entry"],
                    stop_loss_price=res["stop_loss"],
                    target_1_price=res["target_1"],
                    target_2_price=res["target_2"],
                    account_equity=self.account_capital,
                    available_margin=self.account_capital,
                )

                if audit["approved"]:
                    pending_signal = res

        # Close any lingering trade at end of dataset
        if active_trade is not None:
            last_bar = df_1h.iloc[-1]
            self._close_trade(active_trade, last_bar.name, float(last_bar["close"]), "DATASET_END")
            trades.append(active_trade)

        metrics = self._calculate_metrics(trades)
        return metrics, trades

    def _close_trade(self, trade: TradeRecord, exit_time: pd.Timestamp, exit_price: float, reason: str) -> None:
        trade.exit_time = exit_time
        trade.exit_price = exit_price
        trade.exit_reason = reason

        units = trade.quantity_lots * self.specs.lot_size
        if trade.direction == "BUY":
            price_diff = trade.exit_price - trade.entry_price
        else:
            price_diff = trade.entry_price - trade.exit_price

        trade.gross_pnl = round(price_diff * units, 2)
        costs = self.risk_engine.calculate_transaction_costs(trade.entry_price, trade.exit_price, trade.quantity_lots)
        slippage = self.risk_engine.calculate_estimated_slippage(trade.quantity_lots)

        trade.transaction_costs = costs["total_transaction_costs"]
        trade.slippage = slippage
        trade.net_pnl = round(trade.gross_pnl - trade.transaction_costs - trade.slippage, 2)
        trade.is_winner = trade.net_pnl > 0

    def _calculate_metrics(self, trades: List[TradeRecord]) -> Dict[str, Any]:
        """Computes institutional backtest performance metrics."""
        if not trades:
            return {
                "total_trades": 0,
                "win_rate_pct": 0.0,
                "net_pnl": 0.0,
                "profit_factor": 0.0,
                "net_expectancy": 0.0,
                "max_drawdown": 0.0,
                "max_drawdown_pct": 0.0,
                "max_consecutive_losses": 0,
            }

        pnls = [t.net_pnl for t in trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]

        total_trades = len(trades)
        win_count = len(wins)
        loss_count = len(losses)
        win_rate = (win_count / total_trades) * 100.0

        avg_win = float(np.mean(wins)) if wins else 0.0
        avg_loss = float(np.mean(losses)) if losses else 0.0
        gross_profit = float(sum(wins))
        gross_loss = abs(float(sum(losses)))

        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_profit > 0 else 0.0)
        net_pnl = round(sum(pnls), 2)
        expectancy = round(net_pnl / total_trades, 2)

        # Drawdown calculation
        equity_curve = [self.account_capital]
        for p in pnls:
            equity_curve.append(equity_curve[-1] + p)

        peak = equity_curve[0]
        max_dd = 0.0
        max_dd_pct = 0.0

        for eq in equity_curve:
            if eq > peak:
                peak = eq
            dd = peak - eq
            dd_pct = (dd / peak) * 100.0 if peak > 0 else 0.0
            if dd > max_dd:
                max_dd = dd
                max_dd_pct = dd_pct

        # Max consecutive losses
        max_consec = 0
        curr_consec = 0
        for p in pnls:
            if p <= 0:
                curr_consec += 1
                if curr_consec > max_consec:
                    max_consec = curr_consec
            else:
                curr_consec = 0

        avg_bars = float(np.mean([t.holding_bars for t in trades]))

        return {
            "total_trades": total_trades,
            "winning_trades": win_count,
            "losing_trades": loss_count,
            "win_rate_pct": round(win_rate, 2),
            "avg_winner": round(avg_win, 2),
            "avg_loser": round(avg_loss, 2),
            "win_loss_ratio": round(abs(avg_win / avg_loss), 2) if avg_loss != 0 else 0.0,
            "profit_factor": profit_factor,
            "net_expectancy_per_trade": expectancy,
            "net_pnl": net_pnl,
            "max_drawdown": round(max_dd, 2),
            "max_drawdown_pct": round(max_dd_pct, 2),
            "max_consecutive_losses": max_consec,
            "avg_holding_bars": round(avg_bars, 1),
        }


class WalkForwardValidator:
    """
    Executes walk-forward cross-validation across rolling time windows.
    """

    def __init__(self, backtester: Backtester, train_bars: int = 150, test_bars: int = 50):
        self.backtester = backtester
        self.train_bars = train_bars
        self.test_bars = test_bars

    def validate(
        self,
        df_1h: pd.DataFrame,
        df_4h: Optional[pd.DataFrame] = None,
        df_1d: Optional[pd.DataFrame] = None,
    ) -> List[Dict[str, Any]]:
        """
        Rolls through dataset in windows of (train_bars + test_bars).
        Uses supplied df_4h / df_1d or auto-resamples from df_1h when datetime-indexed.
        """
        if df_4h is None and isinstance(df_1h.index, pd.DatetimeIndex):
            try:
                from .indicators import calculate_all_indicators
            except ImportError:
                from indicators import calculate_all_indicators
            ohlcv_agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
            df_4h = calculate_all_indicators(df_1h.resample("4h").agg(ohlcv_agg).dropna())
        if df_1d is None and isinstance(df_1h.index, pd.DatetimeIndex):
            try:
                from .indicators import calculate_all_indicators
            except ImportError:
                from indicators import calculate_all_indicators
            ohlcv_agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
            df_1d = calculate_all_indicators(df_1h.resample("1D").agg(ohlcv_agg).dropna())

        results = []
        total_len = len(df_1h)
        step = self.test_bars
        fold = 1

        for start in range(0, total_len - (self.train_bars + self.test_bars), step):
            train_end = start + self.train_bars
            test_end = train_end + self.test_bars

            train_slice = df_1h.iloc[start:train_end]
            test_slice = df_1h.iloc[train_end:test_end]

            train_end_ts = train_slice.index[-1]
            test_end_ts = test_slice.index[-1]
            tr_4h = df_4h[df_4h.index <= train_end_ts] if df_4h is not None else None
            tr_1d = df_1d[df_1d.index <= train_end_ts] if df_1d is not None else None
            te_4h = df_4h[df_4h.index <= test_end_ts] if df_4h is not None else None
            te_1d = df_1d[df_1d.index <= test_end_ts] if df_1d is not None else None

            train_metrics, _ = self.backtester._simulate_dataset(train_slice, tr_4h, tr_1d)
            test_metrics, _ = self.backtester._simulate_dataset(test_slice, te_4h, te_1d)

            results.append({
                "fold": fold,
                "train_period": f"{train_slice.index[0]} to {train_slice.index[-1]}",
                "test_period": f"{test_slice.index[0]} to {test_slice.index[-1]}",
                "train_win_rate": train_metrics.get("win_rate_pct"),
                "test_win_rate": test_metrics.get("win_rate_pct"),
                "train_pnl": train_metrics.get("net_pnl"),
                "test_pnl": test_metrics.get("net_pnl"),
                "test_profit_factor": test_metrics.get("profit_factor"),
            })
            fold += 1

        return results

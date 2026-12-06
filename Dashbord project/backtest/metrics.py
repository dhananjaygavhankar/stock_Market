"""
Quantitative Metrics & Statistical Analysis Engine.
Computes risk-adjusted performance statistics: Sharpe, Sortino, Max Drawdown,
Monthly Returns Heatmap, Market Regime Breakdown, and AI Confidence Calibration.
"""

from typing import Dict, Any, List
import numpy as np
import pandas as pd

def calculate_performance_metrics(
    trades_df: pd.DataFrame,
    equity_curve: pd.DataFrame,
    initial_capital: float = 8800.0,
    risk_free_rate: float = 0.065
) -> Dict[str, Any]:
    """
    Computes professional quantitative performance statistics.
    """
    if trades_df.empty:
        return {
            "total_trades": 0,
            "winning_trades": 0,
            "losing_trades": 0,
            "win_rate": 0.0,
            "net_profit": 0.0,
            "total_return_pct": 0.0,
            "profit_factor": 0.0,
            "sharpe_ratio": 0.0,
            "sortino_ratio": 0.0,
            "max_drawdown_inr": 0.0,
            "max_drawdown_pct": 0.0,
            "expectancy": 0.0,
            "avg_trade_pnl": 0.0,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "cagr_pct": 0.0
        }

    total_trades = len(trades_df)
    net_pnls = trades_df["pnl_net"]
    wins = net_pnls[net_pnls > 0]
    losses = net_pnls[net_pnls < 0]

    winning_trades = len(wins)
    losing_trades = len(losses)
    win_rate = round((winning_trades / total_trades) * 100.0, 2) if total_trades > 0 else 0.0

    total_net_profit = round(float(net_pnls.sum()), 2)
    final_equity = initial_capital + total_net_profit
    total_return_pct = round((total_net_profit / initial_capital) * 100.0, 2)

    gross_profit = float(wins.sum()) if not wins.empty else 0.0
    gross_loss = abs(float(losses.sum())) if not losses.empty else 0.0
    profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else 99.0

    avg_win = round(float(wins.mean()), 2) if not wins.empty else 0.0
    avg_loss = round(float(losses.mean()), 2) if not losses.empty else 0.0
    avg_trade_pnl = round(float(net_pnls.mean()), 2)

    # Expectancy in INR
    win_prob = winning_trades / total_trades if total_trades > 0 else 0.0
    loss_prob = losing_trades / total_trades if total_trades > 0 else 0.0
    expectancy = round((win_prob * avg_win) + (loss_prob * avg_loss), 2)

    # Drawdown calculation
    equity_series = equity_curve["equity"]
    peak = equity_series.cummax()
    drawdown_series = equity_series - peak
    drawdown_pct_series = (drawdown_series / peak) * 100.0

    max_dd_inr = round(abs(float(drawdown_series.min())), 2)
    max_dd_pct = round(abs(float(drawdown_pct_series.min())), 2)

    # Daily Returns for Sharpe / Sortino
    eq_df = equity_curve.copy()
    eq_df["date"] = pd.to_datetime(eq_df["timestamp"]).dt.date
    daily_eq = eq_df.groupby("date")["equity"].last()
    daily_returns = daily_eq.pct_change().dropna()

    trading_days = 252
    if len(daily_returns) > 5 and daily_returns.std() > 0:
        daily_rf = (1.0 + risk_free_rate) ** (1.0 / trading_days) - 1.0
        excess_returns = daily_returns - daily_rf
        sharpe = float(np.sqrt(trading_days) * (excess_returns.mean() / daily_returns.std()))
        # Downside risk for Sortino
        neg_returns = daily_returns[daily_returns < 0]
        downside_std = float(neg_returns.std()) if not neg_returns.empty and neg_returns.std() > 0 else daily_returns.std()
        sortino = float(np.sqrt(trading_days) * (excess_returns.mean() / downside_std)) if downside_std > 0 else 0.0
    else:
        sharpe = 0.0  # Insufficient daily return observations for reliable Sharpe/Sortino
        sortino = 0.0

    return {
        "total_trades": total_trades,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate": win_rate,
        "net_profit": total_net_profit,
        "total_return_pct": total_return_pct,
        "profit_factor": profit_factor,
        "sharpe_ratio": round(sharpe, 2),
        "sortino_ratio": round(sortino, 2),
        "max_drawdown_inr": max_dd_inr,
        "max_drawdown_pct": max_dd_pct,
        "expectancy": expectancy,
        "avg_trade_pnl": avg_trade_pnl,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "initial_capital": initial_capital,
        "final_capital": final_equity
    }

def generate_monthly_heatmap_data(trades_df: pd.DataFrame, initial_capital: float = 8800.0) -> pd.DataFrame:
    """
    Transforms trades list into Year x Month percentage return matrix for heatmap visualization.
    """
    if trades_df.empty:
        return pd.DataFrame()

    df = trades_df.copy()
    df["exit_time"] = pd.to_datetime(df["exit_time"])
    df["year"] = df["exit_time"].dt.year
    df["month"] = df["exit_time"].dt.month

    # Group net profit by Year and Month
    monthly_pnl = df.groupby(["year", "month"])["pnl_net"].sum().reset_index()
    monthly_pnl["return_pct"] = (monthly_pnl["pnl_net"] / initial_capital) * 100.0

    month_names = {
        1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
        7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"
    }
    monthly_pnl["month_name"] = monthly_pnl["month"].map(month_names)

    pivot = monthly_pnl.pivot(index="year", columns="month_name", values="return_pct")

    # Order columns properly
    cols = [month_names[i] for i in range(1, 13) if month_names[i] in pivot.columns]
    pivot = pivot.reindex(columns=cols).fillna(0.0)
    pivot["Year_Total"] = pivot.sum(axis=1).round(2)
    return pivot.round(2)

def generate_market_regime_distribution(trades_df: pd.DataFrame) -> pd.DataFrame:
    """
    Computes trades, win rates, and total net PnL segmented by market regime.
    """
    if trades_df.empty or "market_regime" not in trades_df.columns:
        return pd.DataFrame()

    summary = trades_df.groupby("market_regime").agg(
        total_trades=("trade_id", "count"),
        net_pnl=("pnl_net", "sum"),
        win_rate=("pnl_net", lambda x: round((x > 0).mean() * 100.0, 1)),
        avg_trade_pnl=("pnl_net", "mean")
    ).reset_index()

    summary["net_pnl"] = summary["net_pnl"].round(2)
    summary["avg_trade_pnl"] = summary["avg_trade_pnl"].round(2)
    return summary

def generate_confidence_distribution_data(trades_df: pd.DataFrame) -> pd.DataFrame:
    """
    Groups trades by AI confidence bins (e.g. 50-60%, 60-70%, 70-80%, 80-90%, 90-100%)
    to evaluate model calibration against actual realized win rates.
    """
    if trades_df.empty or "ai_confidence" not in trades_df.columns:
        return pd.DataFrame()

    df = trades_df.copy()
    bins = [0.4, 0.6, 0.7, 0.8, 0.9, 1.01]
    labels = ["50-60%", "60-70%", "70-80%", "80-90%", "90-100%"]
    df["confidence_bin"] = pd.cut(df["ai_confidence"], bins=bins, labels=labels, right=False)

    calib = df.groupby("confidence_bin", observed=False).agg(
        trades_count=("trade_id", "count"),
        win_rate=("pnl_net", lambda x: round((x > 0).mean() * 100.0, 1) if len(x) > 0 else 0.0),
        total_pnl=("pnl_net", "sum")
    ).reset_index()

    calib["total_pnl"] = calib["total_pnl"].round(2)
    return calib

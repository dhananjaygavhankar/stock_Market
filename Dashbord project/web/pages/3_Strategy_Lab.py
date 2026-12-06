"""
Strategy Comparison & Quantitative Optimization Laboratory.
Benchmarks multiple strategies simultaneously, runs Monte Carlo simulations, and ranks risk-adjusted alpha.
"""

import sys
from pathlib import Path
root_path = Path(__file__).resolve().parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))

import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from config.settings import settings
from database.connection import get_session
from database.schema import CandleModel
from strategies.dmi_trend_strategy import DMITrendStrategy
from strategies.pivot_reversal import PivotReversalStrategy
from strategies.volatility_breakout import VolatilityBreakoutStrategy
from backtest.engine import BacktestEngine
from web.components.strategy_comparison import render_strategy_equity_comparison, render_strategy_metrics_radar

st.set_page_config(page_title="Strategy Lab & Comparison", page_icon="⚖️", layout="wide")

st.title("⚖️ Strategy Comparison & Portfolio Alpha Lab")
st.caption("Cross-strategy benchmark, radar risk profiling, and Monte Carlo drawdown modeling")

# Load candles
with get_session() as session:
    candles = session.query(CandleModel).order_by(CandleModel.timestamp.asc()).all()
    candles_data = [c.to_dict() for c in candles] if candles else []

if not candles_data:
    st.error("No historical candles found in database. Please seed data from the main page.")
    st.stop()

df_candles = pd.DataFrame(candles_data)
df_candles["timestamp"] = pd.to_datetime(df_candles["timestamp"])

# Run backtests for all three strategies
strategies = [
    DMITrendStrategy(),
    PivotReversalStrategy(),
    VolatilityBreakoutStrategy()
]

engine = BacktestEngine(
    initial_capital=settings.WORKING_CAPITAL,
    lots_per_trade=1,
    friction_per_trade=settings.ROUND_TRIP_FRICTION_INR,
    tick_size=settings.TICK_SIZE,
    slippage_ticks=1
)

results = []
for strat in strategies:
    res = engine.run(df_candles, strat)
    results.append(res)

# Strategy Comparison Overview
st.subheader("1. Multi-Strategy Performance Comparison Scorecard")

comparison_rows = []
for res in results:
    m = res["metrics"]
    comparison_rows.append({
        "Strategy": res["strategy_name"],
        "Net Profit (₹)": f"₹{m['net_profit']:+,.2f}",
        "Return (%)": f"{m['total_return_pct']:+.1f}%",
        "Win Rate (%)": f"{m['win_rate']:.1f}%",
        "Profit Factor": f"{m['profit_factor']:.2f}",
        "Sharpe Ratio": f"{m['sharpe_ratio']:.2f}",
        "Sortino Ratio": f"{m['sortino_ratio']:.2f}",
        "Max Drawdown (%)": f"{m['max_drawdown_pct']:.2f}%",
        "Expectancy (₹)": f"₹{m['expectancy']:.2f}",
        "Total Trades": m["total_trades"]
    })

st.dataframe(pd.DataFrame(comparison_rows), use_container_width=True, hide_index=True)

st.divider()

# Dual charts: Equity curve comparison & Radar profile
col1, col2 = st.columns([3, 2])
with col1:
    st.plotly_chart(render_strategy_equity_comparison(results), use_container_width=True)
with col2:
    st.plotly_chart(render_strategy_metrics_radar(results), use_container_width=True)

st.divider()

# Monte Carlo Simulation
st.subheader("2. Monte Carlo Portfolio Simulation (500 Projected Paths)")
st.caption("Random reshuffling of realized trade returns to stress-test sequence risk and drawdown depth")

primary_trades = results[0]["trades_df"]
if not primary_trades.empty and len(primary_trades) >= 10:
    returns = primary_trades["pnl_net"].values
    n_sims = 500
    n_trades = len(returns)

    mc_fig = go.Figure()
    final_balances = []

    for _ in range(n_sims):
        sampled = np.random.choice(returns, size=n_trades, replace=True)
        sim_equity = settings.WORKING_CAPITAL + np.cumsum(sampled)
        final_balances.append(sim_equity[-1])
        mc_fig.add_trace(go.Scatter(
            y=sim_equity,
            mode="lines",
            line=dict(color="#38bdf8", width=0.5),
            opacity=0.08,
            showlegend=False,
            hoverinfo="skip"
        ))

    # Add Median Path
    final_arr = np.array(final_balances)
    median_val = np.median(final_arr)
    p5_val = np.percentile(final_arr, 5)
    p95_val = np.percentile(final_arr, 95)

    mc_fig.update_layout(
        title=f"<b>Monte Carlo Equity Projections: Median ₹{median_val:,.0f} | 5th-95th Percentile: ₹{p5_val:,.0f} - ₹{p95_val:,.0f}</b>",
        xaxis=dict(title="Trade Number", gridcolor="#334155"),
        yaxis=dict(title="Simulated Portfolio Equity (₹)", gridcolor="#334155"),
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0)",
        plot_bgcolor="rgba(15, 23, 42, 0)",
        height=380
    )
    st.plotly_chart(mc_fig, use_container_width=True)
else:
    st.info("Insufficient trades for Monte Carlo simulation.")

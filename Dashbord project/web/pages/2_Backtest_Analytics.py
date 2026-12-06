"""
Backtesting Analytics & Quantitative Strategy Optimization Suite.
Provides backtesting controls, performance statistics, and visual analytics.
"""

import sys
from pathlib import Path
root_path = Path(__file__).resolve().parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))

import streamlit as st
import pandas as pd
from config.settings import settings
from database.connection import get_session
from database.schema import CandleModel
from strategies.dmi_trend_strategy import DMITrendStrategy
from strategies.pivot_reversal import PivotReversalStrategy
from strategies.volatility_breakout import VolatilityBreakoutStrategy
from backtest.engine import BacktestEngine
from web.components.monthly_heatmap import render_monthly_heatmap
from web.components.strategy_comparison import render_strategy_equity_comparison
from web.components.regime_charts import render_market_regime_distribution
from web.components.trade_distribution import render_trade_distribution
from web.components.confidence_analysis import render_confidence_distribution

st.set_page_config(page_title="Backtest Analytics", page_icon="🔬", layout="wide")

st.title("🔬 Quantitative Backtesting & Statistical Diagnostics")
st.caption("Zero-lookahead simulation with tick precision, friction deduction, and heuristic confidence breakdown")

# Query available symbols & timeframes
with get_session() as session:
    sym_tf_pairs = session.query(CandleModel.symbol, CandleModel.timeframe).distinct().all()

if not sym_tf_pairs:
    st.error("No historical candles found in database. Please seed data from the main page.")
    st.stop()

available_symbols = sorted({s for s, _ in sym_tf_pairs})
available_tfs = sorted({tf for _, tf in sym_tf_pairs})

# Sidebar Parameters
with st.sidebar:
    st.header("Simulation Settings")
    selected_symbol = st.selectbox(
        "Symbol",
        available_symbols,
        index=available_symbols.index(settings.TARGET_SYMBOL) if settings.TARGET_SYMBOL in available_symbols else 0,
    )
    selected_tf = st.selectbox(
        "Timeframe",
        available_tfs,
        index=available_tfs.index(settings.DEFAULT_TIMEFRAME) if settings.DEFAULT_TIMEFRAME in available_tfs else 0,
    )
    selected_strat_name = st.selectbox(
        "Trading Strategy",
        ["DMI_ADX_Trend_System", "Pivot_Mean_Reversion", "Volatility_Breakout_System"],
    )
    initial_cap = st.number_input("Starting Capital (₹)", value=settings.WORKING_CAPITAL, step=1000.0)
    sim_lots = st.slider("Lots per Trade", min_value=1, max_value=settings.MAX_PERMITTED_LOTS, value=1)
    friction_cost = st.number_input("Statutory Friction / Trade (₹)", value=settings.ROUND_TRIP_FRICTION_INR, step=5.0)
    slippage_ticks = st.number_input("Slippage (Ticks)", value=1, min_value=0, max_value=4)

# Load filtered historical candles from database
with get_session() as session:
    candles = (
        session.query(CandleModel)
        .filter(CandleModel.symbol == selected_symbol, CandleModel.timeframe == selected_tf)
        .order_by(CandleModel.timestamp.asc())
        .all()
    )
    candles_data = [c.to_dict() for c in candles] if candles else []

if len(candles_data) < 30:
    st.error(f"Insufficient candles ({len(candles_data)}) for {selected_symbol} ({selected_tf}). Need at least 30 bars.")
    st.stop()

df_candles = pd.DataFrame(candles_data)
df_candles["timestamp"] = pd.to_datetime(df_candles["timestamp"])

strategy_map = {
    "DMI_ADX_Trend_System": DMITrendStrategy(),
    "Pivot_Mean_Reversion": PivotReversalStrategy(),
    "Volatility_Breakout_System": VolatilityBreakoutStrategy(),
}
active_strategy = strategy_map[selected_strat_name]

engine = BacktestEngine(
    initial_capital=initial_cap,
    lots_per_trade=sim_lots,
    friction_per_trade=friction_cost,
    tick_size=settings.TICK_SIZE,
    slippage_ticks=slippage_ticks,
)

backtest_res = engine.run(df_candles, active_strategy)
trades_df = backtest_res["trades_df"]
metrics = backtest_res["metrics"]

# KPI Metrics Row
k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    st.metric("Net Profit", f"₹{metrics['net_profit']:+,.2f}", f"{metrics['total_return_pct']:+.1f}%")
with k2:
    st.metric("Win Rate", f"{metrics['win_rate']:.1f}%", f"{metrics['winning_trades']}W / {metrics['losing_trades']}L")
with k3:
    st.metric("Sharpe Ratio", f"{metrics['sharpe_ratio']:.2f}", "Rf: 6.5%")
with k4:
    st.metric("Sortino Ratio", f"{metrics['sortino_ratio']:.2f}")
with k5:
    st.metric("Max Drawdown", f"{metrics['max_drawdown_pct']:.2f}%", f"-₹{metrics['max_drawdown_inr']:,.2f}")
with k6:
    st.metric("Profit Factor", f"{metrics['profit_factor']:.2f}", f"Exp: ₹{metrics['expectancy']}")

st.divider()

t1, t2, t3, t4, t5 = st.tabs([
    "📅 Monthly Heatmap",
    "⚖️ Strategy Equity Curve",
    "🌐 Market Regime Distribution",
    "🎯 Trade Distribution",
    "🧠 Heuristic Confidence Calibration",
])

with t1:
    st.subheader("Monthly Returns Heatmap (%)")
    st.plotly_chart(render_monthly_heatmap(trades_df, initial_cap), use_container_width=True)

with t2:
    st.subheader("Cumulative Portfolio Equity (₹)")
    st.plotly_chart(render_strategy_equity_comparison([backtest_res]), use_container_width=True)

with t3:
    st.subheader("Performance Segmented by Market Regime")
    st.plotly_chart(render_market_regime_distribution(trades_df), use_container_width=True)

with t4:
    st.subheader("Statistical Trade Returns & Duration Distribution")
    st.plotly_chart(render_trade_distribution(trades_df), use_container_width=True)

with t5:
    st.subheader("Heuristic Backtest Confidence vs Realized Win Rate")
    st.caption("Note: Historical backtest confidence is derived from deterministic ADX/regime heuristics, not live Gemini API calls.")
    st.plotly_chart(render_confidence_distribution(trades_df), use_container_width=True)

st.divider()

st.subheader(f"Trade Execution Ledger ({len(trades_df)} Trades)")
if not trades_df.empty:
    st.dataframe(
        trades_df[[
            "trade_id", "direction", "entry_time", "entry_price", "exit_time",
            "exit_price", "pnl_paise", "pnl_net", "exit_reason", "market_regime", "ai_confidence",
        ]],
        use_container_width=True,
        hide_index=True,
    )
    csv = trades_df.to_csv(index=False).encode("utf-8")
    st.download_button("📥 Export Trade Log as CSV", csv, "backtest_trades.csv", "text/csv")

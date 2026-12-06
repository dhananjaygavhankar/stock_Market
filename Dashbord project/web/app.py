"""
Main Streamlit Application Entrypoint.
Quantitative Trading Risk Analyst, Backtesting Suite, & Autonomous Co-Pilot Dashboard.
"""

import sys
from pathlib import Path
root_path = Path(__file__).resolve().parent.parent
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))

import streamlit as st
import pandas as pd
from config.settings import settings
from database.connection import init_db, get_session
from database.schema import TradeModel, CandleModel, MarketRegimeModel
from database.seed_data import seed_database
from web.components.monthly_heatmap import render_monthly_heatmap
from web.components.strategy_comparison import render_strategy_equity_comparison
from web.components.regime_charts import render_market_regime_distribution
from web.components.trade_distribution import render_trade_distribution
from web.components.confidence_analysis import render_confidence_distribution

# Configure Page
st.set_page_config(
    page_title="Quantitative Risk Pilot & Copilot",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for modern dark financial styling
st.markdown("""
<style>
    .metric-card {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .metric-title {
        font-size: 0.85rem;
        color: #94a3b8;
        font-weight: 500;
        margin-bottom: 4px;
    }
    .metric-value {
        font-size: 1.6rem;
        color: #f8fafc;
        font-weight: 700;
    }
    .status-badge {
        display: inline-block;
        padding: 3px 8px;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .status-active { background: #064e3b; color: #34d399; }
    .status-inactive { background: #450a0a; color: #f87171; }
</style>
""", unsafe_allow_html=True)

# Initialize Database
init_db()

# Top Navigation Bar & Sidebar
with st.sidebar:
    st.title("🛡️ Quantitative Pilot")
    st.caption("v5.0 Enterprise Architecture")
    st.divider()

    st.subheader("System Status")
    broker_status = "Connected" if settings.has_active_broker_credentials else "Simulated Mode"
    broker_class = "status-active" if settings.has_active_broker_credentials else "status-inactive"
    st.markdown(f"**Broker ({settings.BROKER})**: <span class='status-badge {broker_class}'>{broker_status}</span>", unsafe_allow_html=True)

    gemini_status = "Online" if settings.has_gemini_credentials else "Heuristic Fallback"
    gemini_class = "status-active" if settings.has_gemini_credentials else "status-inactive"
    st.markdown(f"**Gemini AI**: <span class='status-badge {gemini_class}'>{gemini_status}</span>", unsafe_allow_html=True)

    st.markdown(f"**Target**: `{settings.TARGET_SYMBOL}` ({settings.EXCHANGE})")
    st.markdown(f"**Max Exposure**: `{settings.MAX_PERMITTED_LOTS} Lots` (Tick: {settings.TICK_SIZE})")

    st.divider()
    if st.button("🔄 Reseed Sample Data", help="Populates database with 180 days of realistic history"):
        seed_database()
        st.success("Database seeded with sample candles & trades!")
        st.rerun()

# Fetch latest stats from database
with get_session() as session:
    trades_count = session.query(TradeModel).count()
    candles_count = session.query(CandleModel).count()
    recent_trades = session.query(TradeModel).order_by(TradeModel.entry_time.desc()).limit(200).all()
    trades_data = [t.to_dict() for t in recent_trades]
    trades_df = pd.DataFrame(trades_data) if trades_data else pd.DataFrame()

# If empty, prompt seed
if trades_count == 0:
    st.warning("Database contains no trade records yet. Click 'Reseed Sample Data' in the sidebar or run seed script.")
    if st.button("Generate Demo Trades & Candles Now"):
        seed_database()
        st.rerun()

# Header Metrics Row
col1, col2, col3, col4, col5 = st.columns(5)
net_pnl_val = trades_df["pnl_net"].sum() if not trades_df.empty else 0.0
win_rate_val = (trades_df["pnl_net"] > 0).mean() * 100.0 if not trades_df.empty else 0.0

with col1:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Working Capital</div>
        <div class="metric-value">₹{settings.WORKING_CAPITAL:,.0f}</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    pnl_color = "#10b981" if net_pnl_val >= 0 else "#ef4444"
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Realized Net Profit</div>
        <div class="metric-value" style="color: {pnl_color};">₹{net_pnl_val:+,.2f}</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Win Rate</div>
        <div class="metric-value">{win_rate_val:.1f}%</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Total Trades Recorded</div>
        <div class="metric-value">{trades_count}</div>
    </div>
    """, unsafe_allow_html=True)

with col5:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Max Exposure Limit</div>
        <div class="metric-value">{settings.MAX_PERMITTED_LOTS} Lots</div>
    </div>
    """, unsafe_allow_html=True)

st.write("")

# Main Dashboard View Tabs
tab1, tab2, tab3 = st.tabs(["📊 Performance & Visualizations", "🧭 Architecture & Guidelines", "📜 Recent Trade Ledger"])

with tab1:
    st.subheader("Core Statistical Distributions & Visual Analytics")

    # 1. Monthly Heatmap
    st.plotly_chart(render_monthly_heatmap(trades_df, settings.WORKING_CAPITAL), use_container_width=True)

    # 2. Market Regime Distribution & Trade Distribution side-by-side
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(render_market_regime_distribution(trades_df), use_container_width=True)
    with col_b:
        st.plotly_chart(render_trade_distribution(trades_df), use_container_width=True)

    # 3. AI Confidence Distribution & Calibration
    st.plotly_chart(render_confidence_distribution(trades_df), use_container_width=True)

with tab2:
    st.subheader("Deterministic Execution & Double-Confirmation Mandate")
    st.markdown(r"""
    - **Instrument**: USDINR Currency Futures (CDS Segment, NRML Positional).
    - **Exposure Guardrail**: Strictly <= 2 lots (2,000 units) maximum total active exposure.
    - **Risk per Trade**: Strictly ₹100 to ₹200 (10 paise Stop-Loss on 2 lots; 10–20 paise on 1 lot).
    - **Tick Size Rule**: Guaranteed 0.0025 tick-boundary rounding to prevent Kite error `16283`.
    - **Gate 1**: 4-Pillar Technical & Order Flow Audit (DMI/ADX, Pivots, Volume, Market Depth).
    - **Gate 2**: Immediate exchange execution upon user confirmation.
    """)

with tab3:
    st.subheader("Executed Trade History")
    if not trades_df.empty:
        st.dataframe(
            trades_df[[
                "trade_id", "strategy_name", "direction", "entry_time", "entry_price",
                "exit_time", "exit_price", "pnl_net", "pnl_paise", "exit_reason",
                "market_regime", "ai_confidence"
            ]],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No trades executed yet.")

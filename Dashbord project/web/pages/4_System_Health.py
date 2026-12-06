"""
System Diagnostics & Configuration Health Page.
Audits broker connectivity (Zerodha, Upstox, Sahi), Gemini AI model latency, database health, and environment guardrails.
"""

import sys
import time
from pathlib import Path
root_path = Path(__file__).resolve().parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))

import streamlit as st
import pandas as pd
from config.settings import settings
from database.connection import get_session
from database.schema import CandleModel, OrderModel, TradeModel, MarketRegimeModel, BacktestRunModel, CopilotAuditLogModel
from integrations.broker_factory import get_active_broker, BROKER_REGISTRY
from integrations.gemini_copilot import gemini_copilot
from stock_ai.ai_agent import check_ollama_status
from config.stock_ai_settings import stock_ai_settings

st.set_page_config(page_title="System Health & Diagnostics", page_icon="🩺", layout="wide")

st.title("🩺 System Health & Connectivity Diagnostics")
st.caption("Real-time inspection of API keys, multi-broker connectivity, database integrity, and risk guardrails")

col1, col2, col3 = st.columns(3)

# 1. Multi-Broker Connection Status
with col1:
    st.subheader(f"1. Broker Gateway ({settings.BROKER})")
    active_broker = get_active_broker()
    profile = active_broker.get_profile()

    if settings.has_active_broker_credentials:
        st.success(f"Active Broker: {settings.BROKER} (Connected)")
    else:
        st.warning(f"Active Broker: {settings.BROKER} (Sandbox Mode)")

    st.write(f"- **User ID**: `{profile.get('user_id', 'SIM_TRADER')}`")
    st.write(f"- **User Name**: `{profile.get('user_name', 'Simulation Account')}`")
    st.write(f"- **Supported Gateways**: `ZERODHA`, `UPSTOX`, `SAHI`")
    st.write(f"- **Login URL**: [Generate Daily Session]({active_broker.get_login_url()})")

# 2. Google Gemini & Local Ollama AI Connection
with col2:
    st.subheader("2. AI Reasoning Backends")
    if settings.has_gemini_credentials:
        st.success(f"Gemini Connected ({settings.GEMINI_MODEL})")
    else:
        st.info("Gemini Heuristic Fallback Active")

    ollama_info = check_ollama_status(stock_ai_settings.OLLAMA_BASE_URL)
    if ollama_info["available"]:
        st.success(f"Ollama Online ({len(ollama_info['models'])} local models)")
    else:
        st.info("Ollama Offline (optional local LLM)")

    st.write(f"- **Configured Gemini Model**: `{settings.GEMINI_MODEL}`")
    st.write(f"- **Configured Ollama Model**: `{stock_ai_settings.OLLAMA_MODEL}`")
    if st.button("Ping Gemini AI Endpoint"):
        start_t = time.time()
        res = gemini_copilot.audit_trade_setup(
            symbol="USDINR26DECFUT",
            regime_data={"regime": "TRENDING_BEARISH", "adx": 30.0, "di_spread": 12.0, "plus_di": 15.0, "minus_di": 27.0},
            pivots={"P": 93.45, "S1": 93.35, "S2": 93.25, "R1": 93.55, "R2": 93.65},
            depth_data={"verdict": "AGGRESSIVE_SELLERS_DOMINATING", "buy_ratio_pct": 35.0, "total_buy_qty": 500, "total_sell_qty": 900},
            spot_basis={"spot_price": 93.38, "basis_paise": 7.0},
            current_ltp=93.45,
            proposed_action="SHORT"
        )
        elapsed = time.time() - start_t
        st.success(f"Response Received in {elapsed:.2f}s | Verdict: {res.get('verdict')} | Confidence: {res.get('confidence_score')*100:.0f}%")

# 3. Database Table Record Counts
with col3:
    st.subheader("3. Database Engine")
    st.success("Connected to Storage")
    db_type = "SQLite" if "sqlite" in settings.DATABASE_URL else "PostgreSQL"
    st.write(f"- **Type**: `{db_type}`")
    st.write(f"- **Target**: `{settings.DATABASE_URL.split('///')[-1]}`")

    with get_session() as session:
        c_count = session.query(CandleModel).count()
        t_count = session.query(TradeModel).count()
        o_count = session.query(OrderModel).count()
        r_count = session.query(MarketRegimeModel).count()
        b_count = session.query(BacktestRunModel).count()
        a_count = session.query(CopilotAuditLogModel).count()

    st.write(f"- **Candles Stored**: `{c_count:,}`")
    st.write(f"- **Trades Recorded**: `{t_count:,}`")
    st.write(f"- **Orders Processed**: `{o_count:,}`")
    st.write(f"- **Regime Snapshots**: `{r_count:,}`")
    st.write(f"- **Backtest Runs**: `{b_count:,}`")
    st.write(f"- **AI Audit Logs**: `{a_count:,}`")

st.divider()

# Configuration Inspector
st.subheader("4. Active Risk Guardrails & Configuration Parameters")
cfg_summary = settings.summary()
df_cfg = pd.DataFrame(list(cfg_summary.items()), columns=["Parameter", "Active Value"])
st.dataframe(df_cfg, use_container_width=True, hide_index=True)

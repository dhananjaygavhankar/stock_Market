"""
Stock AI Rise/Fall Predictor, Portfolio Analyzer & Opportunity Screener.
Combines local Walk-Forward ML (LightGBM + HistGB + LogisticRegression),
Nifty 50 relative strength, fundamentals, news, equity sizing, and Gemini / Ollama synthesis.
"""

import sys
from pathlib import Path
root_path = Path(__file__).resolve().parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config.stock_ai_settings import stock_ai_settings
from stock_ai.ai_agent import StockAnalystAgent, check_ollama_status
from stock_ai.data_provider import StockDataProvider
from stock_ai.feature_engine import StockFeatureEngine

st.set_page_config(page_title="Stock AI Predictor & Agent", page_icon="🧠", layout="wide")


@st.cache_resource
def get_agent(gemini_model: str, ollama_url: str, ollama_model: str) -> StockAnalystAgent:
    return StockAnalystAgent(
        gemini_model=gemini_model,
        ollama_base_url=ollama_url,
        ollama_model=ollama_model,
    )


def render_price_chart(symbol: str, provider: StockDataProvider) -> go.Figure:
    """Renders 180-day candlestick + EMA 20/50/200 + RSI chart."""
    df = provider.fetch_daily_ohlcv(symbol, period="2y")
    if df.empty:
        return go.Figure()
    ctx = provider.fetch_market_context(period="2y")
    feat = StockFeatureEngine.build_features(df, ctx["nifty"], ctx["vix"]).tail(180)

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.72, 0.28],
        subplot_titles=(f"<b>{symbol} Daily Price & EMA Structure</b>", "<b>RSI (14)</b>"),
    )
    fig.add_trace(
        go.Candlestick(
            x=feat.index, open=feat["open"], high=feat["high"], low=feat["low"], close=feat["close"],
            name="Price",
        ),
        row=1, col=1,
    )
    for col, color, label in [
        ("ema_20", "#38bdf8", "EMA 20"),
        ("ema_50", "#f59e0b", "EMA 50"),
        ("ema_200", "#a855f7", "EMA 200"),
    ]:
        if col in feat.columns:
            fig.add_trace(
                go.Scatter(x=feat.index, y=feat[col], mode="lines", name=label, line=dict(color=color, width=1.6)),
                row=1, col=1,
            )

    if "rsi_14" in feat.columns:
        fig.add_trace(
            go.Scatter(x=feat.index, y=feat["rsi_14"], mode="lines", name="RSI 14", line=dict(color="#10b981", width=1.6)),
            row=2, col=1,
        )
        fig.add_hline(y=70, line_dash="dash", line_color="#ef4444", row=2, col=1)
        fig.add_hline(y=30, line_dash="dash", line_color="#22c55e", row=2, col=1)

    fig.update_layout(
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        paper_bgcolor="rgba(15, 23, 42, 0)",
        plot_bgcolor="rgba(15, 23, 42, 0)",
        height=520,
        margin=dict(l=30, r=30, t=45, b=30),
    )
    return fig


# Sidebar Configuration
with st.sidebar:
    st.header("🤖 AI Agent & Model Settings")
    backend_choice = st.selectbox(
        "AI Reasoning Backend",
        ["auto", "gemini", "ollama", "deterministic"],
        index=0,
        help="auto tries Gemini first, then local Ollama, then deterministic quant synthesis.",
    )
    gemini_model = st.text_input("Gemini Model", value=stock_ai_settings.GEMINI_MODEL)
    ollama_url = st.text_input("Ollama URL", value=stock_ai_settings.OLLAMA_BASE_URL)
    ollama_status = check_ollama_status(ollama_url)
    ollama_models = ollama_status.get("models") or [stock_ai_settings.OLLAMA_MODEL]
    ollama_model = st.selectbox("Ollama Model", ollama_models, index=0)

    st.divider()
    st.subheader("Backend Connectivity")
    if stock_ai_settings.GEMINI_API_KEY:
        st.success("Gemini API: Key Configured")
    else:
        st.warning("Gemini API: Missing GEMINI_API_KEY")

    if ollama_status["available"]:
        st.success(f"Ollama: Online ({len(ollama_status['models'])} models)")
    else:
        st.info("Ollama: Offline (install/start Ollama for 100% local LLM)")

    st.divider()
    capital_inr = st.number_input(
        "Equity Capital Budget (₹)",
        min_value=5000.0,
        value=float(stock_ai_settings.EQUITY_DEFAULT_CAPITAL),
        step=10000.0,
    )
    broker_name = st.selectbox("Portfolio Broker Source", ["ZERODHA", "UPSTOX", "SAHI"], index=0)

agent = get_agent(gemini_model, ollama_url, ollama_model)

st.title("🧠 AI Stock Rise/Fall Predictor & Research Agent")
st.caption("Advisory-Only Swing & Positional Equity Intelligence (5d / 10d / 20d Walk-Forward ML + Fundamentals + Gemini/Ollama)")

tab1, tab2, tab3 = st.tabs([
    "🎯 Single Stock Predictor",
    "💼 Portfolio Holdings Analyzer",
    "🔍 NSE Opportunity Screener",
])

# ------------------------------------------------------------------
# TAB 1: SINGLE STOCK PREDICTOR
# ------------------------------------------------------------------
with tab1:
    c_in1, c_in2, c_in3 = st.columns([2, 2, 3])
    with c_in1:
        ticker_input = st.text_input("NSE/BSE Symbol", value="RELIANCE", help="Examples: RELIANCE, TCS, HDFCBANK, SBIN, INFY, BSE:TCS")
    with c_in2:
        selected_horizons = st.multiselect("Forecast Horizons (Trading Days)", [5, 10, 20], default=[5, 10, 20])
    with c_in3:
        custom_question = st.text_input("Optional Question for AI Analyst", placeholder="e.g. Should I enter swing long or wait for pullback?")

    if st.button("🚀 Analyze & Predict Stock", type="primary"):
        horizons = sorted(selected_horizons) if selected_horizons else [5, 10, 20]
        with st.spinner(f"Fetching 5y history, training walk-forward ML models, and consulting {backend_choice} AI..."):
            res = agent.analyze_stock_with_ai(
                symbol=ticker_input,
                horizons=horizons,
                capital=capital_inr,
                preferred_backend=backend_choice,
                user_question=custom_question or None,
            )
            st.session_state["single_stock_res"] = res
            st.session_state["single_stock_sym"] = ticker_input

    if "single_stock_res" in st.session_state:
        res = st.session_state["single_stock_res"]
        bundle = res["bundle"]
        synthesis = res["synthesis"]

        if bundle.get("error"):
            st.error(bundle["error"])
        else:
            tech = bundle.get("technical_state", {})
            fund = bundle.get("fundamentals", {})
            forecasts = bundle.get("forecasts", {})

            # Top metrics
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Stock", f"{bundle['symbol']}", fund.get("sector", ""))
            m2.metric("Last Close", f"₹{tech.get('last_close', 0):,.2f}", f"5d: {tech.get('ret_5d_pct', 0):+.2f}%")
            m3.metric("Regime", tech.get("regime", "UNKNOWN"), f"ADX: {tech.get('adx_14', 0)}")
            m4.metric("RSI (14) / ATR%", f"{tech.get('rsi_14', 0)} / {tech.get('atr_pct', 0)}%", f"RS20d: {tech.get('rs_20d_vs_nifty_pct', 0):+.2f}%")
            m5.metric("PE / ROE%", f"{fund.get('trailing_pe') or 'N/A'} / {fund.get('roe_pct') or 'N/A'}%")

            st.subheader("📊 Walk-Forward ML Forecasts (5d / 10d / 20d)")
            cols = st.columns(max(1, len(forecasts)))
            for idx, (hk, f) in enumerate(forecasts.items()):
                with cols[idx]:
                    if f.get("error"):
                        st.warning(f"{hk}: {f['error']}")
                        continue
                    sig = f["predicted_signal"]
                    color = "#10b981" if "RISE" in sig else ("#ef4444" if "FALL" in sig else "#f59e0b")
                    wf = f["walk_forward_metrics"]
                    rng = f["expected_range"]
                    st.markdown(f"""
                    <div style="background:#1e293b; border:2px solid {color}; border-radius:8px; padding:14px;">
                        <div style="color:#94a3b8; font-size:0.85rem;">HORIZON: {hk.upper()} (±{f['move_threshold_pct']}% Band)</div>
                        <div style="color:{color}; font-size:1.3rem; font-weight:700; margin:4px 0;">{sig}</div>
                        <div>🟢 Rise: <b>{f['prob_rise_pct']}%</b> | ⚪ Neutral: <b>{f['prob_neutral_pct']}%</b> | 🔴 Fall: <b>{f['prob_fall_pct']}%</b></div>
                        <div style="margin-top:6px; font-size:0.9rem;">Range: ₹{rng['low']:,.2f} – ₹{rng['high']:,.2f}</div>
                        <div style="font-size:0.85rem; color:#cbd5e1;">WF Dir Acc: <b>{wf['directional_accuracy']}%</b> | AUC: <b>{wf['rise_vs_fall_auc']}</b> | OOS Ret: <b>{wf['oos_strategy_return_pct']:+.1f}%</b></div>
                    </div>
                    """, unsafe_allow_html=True)

            # Equity Sizing + Top Drivers
            first_f = next((v for v in forecasts.values() if not v.get("error")), None)
            if first_f:
                c_drv, c_plan = st.columns(2)
                with c_drv:
                    st.markdown("#### 🔍 Top Predictive ML Drivers")
                    st.dataframe(pd.DataFrame(first_f.get("top_drivers", [])), use_container_width=True, hide_index=True)
                with c_plan:
                    st.markdown("#### 🛡️ Equity Risk & Position Sizing Plan (CNC)")
                    plan = first_f.get("equity_trade_plan", {})
                    if plan.get("approved"):
                        st.write(
                            f"- **Suggested Qty**: `{plan['shares']} shares` (Value: `₹{plan['position_value']:,.2f}`)\n"
                            f"- **Entry / Stop-Loss / Target**: `₹{plan['entry']}` / `₹{plan['stop_loss']}` / `₹{plan['target']}`\n"
                            f"- **Net Risk (incl. STT/Stamp/DP)**: `₹{plan['net_risk_inr']:,.2f}` | **R:R**: `{plan['reward_risk_ratio']}:1`"
                        )
                    else:
                        st.info(plan.get("reason", "Position sizing unavailable."))

            # Chart
            st.plotly_chart(render_price_chart(bundle["symbol"], agent.data_provider), use_container_width=True)

            # AI Analyst Report
            st.subheader(f"🤖 AI Analyst Synthesis (Backend: `{synthesis.get('backend_used')}`)")
            if synthesis.get("errors"):
                st.caption(f"Fallback notices: {'; '.join(synthesis['errors'])}")
            st.markdown(synthesis.get("report_markdown", ""))

            # Recent News
            news = bundle.get("recent_news", [])
            if news:
                with st.expander(f"📰 Recent News Headlines ({len(news)})"):
                    for n in news:
                        st.markdown(f"- **{n['title']}** ({n.get('publisher', '')}) — {n.get('published_at', '')}")

# ------------------------------------------------------------------
# TAB 2: PORTFOLIO HOLDINGS ANALYZER
# ------------------------------------------------------------------
with tab2:
    st.subheader("Analyze Your Demat Holdings or Custom Portfolio")
    p_col1, p_col2 = st.columns([3, 1])
    with p_col1:
        custom_port_text = st.text_input(
            "Fallback Portfolio Tickers (used if broker has 0 holdings or is in sandbox)",
            value="RELIANCE, TCS, HDFCBANK, INFY, SBIN",
        )
    with p_col2:
        port_horizon = st.selectbox("Horizon (Days)", [5, 10, 20], index=1, key="port_h")

    if st.button("📥 Analyze Portfolio Rise/Fall Risk", type="primary"):
        fallback_list = [s.strip() for s in custom_port_text.split(",") if s.strip()]
        with st.spinner("Auditing portfolio holdings across walk-forward ML models..."):
            port_res = agent.tool_analyze_portfolio(
                broker_name=broker_name,
                fallback_symbols=fallback_list,
                horizon_days=port_horizon,
                capital=capital_inr,
            )
            port_syn = agent.synthesize_report(port_res, preferred_backend=backend_choice)
            st.session_state["port_res"] = (port_res, port_syn)

    if "port_res" in st.session_state:
        port_res, port_syn = st.session_state["port_res"]
        st.caption(f"Source: `{port_res['source']}` | Horizon: `{port_res['horizon_days']}d`")
        if port_res.get("broker_error"):
            st.warning(f"Broker note: {port_res['broker_error']}")
        stocks_list = port_res.get("stocks", [])
        if stocks_list:
            st.dataframe(pd.DataFrame(stocks_list), use_container_width=True, hide_index=True)
        st.markdown(port_syn.get("report_markdown", ""))

# ------------------------------------------------------------------
# TAB 3: NSE OPPORTUNITY SCREENER
# ------------------------------------------------------------------
with tab3:
    st.subheader("Screen NSE Stocks Meeting ML & Fundamental Criteria")
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        scr_bias = st.selectbox("Direction Bias", ["RISE", "FALL"], index=0)
        scr_horizon = st.selectbox("Horizon (Days)", [5, 10, 20], index=1, key="scr_h")
    with s2:
        min_prob = st.slider("Min Probability (%)", 30, 75, 42)
        min_wf = st.slider("Min Walk-Forward Acc (%)", 40, 70, 50)
    with s3:
        use_pe = st.checkbox("Filter Max Trailing PE", value=False)
        max_pe_val = st.number_input("Max PE", value=40.0, step=5.0) if use_pe else None
    with s4:
        use_roe = st.checkbox("Filter Min ROE (%)", value=False)
        min_roe_val = st.number_input("Min ROE (%)", value=12.0, step=2.0) if use_roe else None

    custom_universe_text = st.text_area(
        "Universe to Screen (comma-separated NSE symbols)",
        value=", ".join(stock_ai_settings.SCREENER_UNIVERSE[:15]),
        height=68,
    )

    if st.button("🔎 Scan & Recommend Opportunities", type="primary"):
        universe_list = [s.strip().upper() for s in custom_universe_text.split(",") if s.strip()]
        with st.spinner(f"Screening {len(universe_list)} NSE stocks using walk-forward ML models..."):
            scr_res = agent.tool_screen_opportunities(
                universe=universe_list,
                horizon_days=scr_horizon,
                bias=scr_bias,
                min_prob_pct=float(min_prob),
                min_wf_accuracy_pct=float(min_wf),
                max_pe=max_pe_val,
                min_roe_pct=min_roe_val,
                top_n=10,
                capital=capital_inr,
            )
            scr_syn = agent.synthesize_report(scr_res, preferred_backend=backend_choice)
            st.session_state["scr_res"] = (scr_res, scr_syn)

    if "scr_res" in st.session_state:
        scr_res, scr_syn = st.session_state["scr_res"]
        st.caption(f"Scanned `{scr_res['scanned_count']}` stocks | Matched `{scr_res['matched_count']}` setups.")
        cands = scr_res.get("top_candidates", [])
        if cands:
            st.dataframe(pd.DataFrame(cands), use_container_width=True, hide_index=True)
        else:
            st.info("No stocks matched the current filter thresholds. Try lowering Min Probability or Min Walk-Forward Acc.")
        st.markdown(scr_syn.get("report_markdown", ""))

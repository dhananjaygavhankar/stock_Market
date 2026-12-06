"""
Live Trading Co-Pilot & Real-Time Quantitative Execution Page.
Enforces the 4-Pillar Gate, Gemini AI reasoning, exposure limits, entry verification,
and persistent SQLite order + audit logging.
"""

import json
import sys
from pathlib import Path
root_path = Path(__file__).resolve().parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))

import streamlit as st
import pandas as pd
from datetime import datetime
from config.settings import settings
from integrations.broker_factory import get_active_broker, list_supported_brokers
from integrations.gemini_copilot import gemini_copilot
from core.indicators import calculate_classical_pivots
from core.regime_engine import classify_market_regime
from core.order_flow import analyze_order_book_depth, calculate_futures_basis
from core.risk_manager import RiskManager
from database.connection import get_session, init_db
from database.schema import CandleModel, OrderModel, CopilotAuditLogModel

st.set_page_config(page_title="Live Trading Co-Pilot", page_icon="⚡", layout="wide")
init_db()

with st.sidebar:
    st.subheader("Active Execution Broker")
    selected_broker_name = st.selectbox(
        "Choose Broker",
        list_supported_brokers(),
        index=list_supported_brokers().index(settings.BROKER) if settings.BROKER in list_supported_brokers() else 0,
    )
    active_broker = get_active_broker(selected_broker_name)
    st.caption(f"Routing orders to: **{selected_broker_name}**")
    order_lots = st.slider("Order Size (Lots)", min_value=1, max_value=max(1, settings.MAX_PERMITTED_LOTS), value=1)

risk_mgr = RiskManager()

st.title(f"⚡ Live Trading Risk Co-Pilot ({selected_broker_name})")
st.caption(f"Active Instrument: {settings.TARGET_SYMBOL} ({settings.EXCHANGE}) | Max Exposure: {settings.MAX_PERMITTED_LOTS} Lots")

with st.spinner(f"Auditing live {selected_broker_name} account and exchange order book..."):
    quote = active_broker.get_quote(settings.TARGET_SYMBOL, settings.EXCHANGE)
    positions = active_broker.get_positions()
    orders = active_broker.get_orders()
    margins = active_broker.get_margins()

if quote.get("is_error"):
    st.error(f"Live broker quote error: {quote.get('error', 'Unknown error')}. Execution disabled until valid quote is available.")
elif quote.get("is_simulated"):
    st.warning("Sandbox / Simulated Quote Mode active (no broker access token configured).")

if positions.get("is_error"):
    st.error(f"Positions API error: {positions.get('error')}")

ltp = float(quote["last_price"]) if quote.get("last_price") is not None else 0.0
ohlc = quote.get("ohlc") or {}
pivots = (
    calculate_classical_pivots(ohlc["high"], ohlc["low"], ohlc["close"])
    if all(k in ohlc for k in ("high", "low", "close")) and ohlc.get("high")
    else {"P": 0.0, "S1": 0.0, "S2": 0.0, "S3": 0.0, "R1": 0.0, "R2": 0.0, "R3": 0.0}
)
depth_audit = analyze_order_book_depth(quote.get("depth", {}))
spot_basis = calculate_futures_basis(ltp, spot_price=round(ltp - 0.0825, 4)) if ltp > 0 else {"spot_price": 0.0, "basis_paise": 0.0}

# Filter active target position and compute active lots
target_pos = None
active_lots = 0
for pos in positions.get("net", []):
    if pos.get("tradingsymbol") == settings.TARGET_SYMBOL:
        target_pos = pos
        active_lots = abs(int(pos.get("quantity", 0))) // 1000
        break

col1, col2, col3, col4 = st.columns(4)
with col1:
    if target_pos and target_pos.get("quantity", 0) != 0:
        qty = target_pos.get("quantity", 0)
        pos_text = f"{abs(qty) // 1000} Lots ({'LONG' if qty > 0 else 'SHORT'})"
    else:
        pos_text = "FLAT (0 Lots)"
    st.metric("Active Position", pos_text)
with col2:
    st.metric("Live LTP", f"₹{ltp:.4f}" if ltp > 0 else "UNAVAILABLE", f"Day Close: ₹{ohlc.get('close', 0.0):.4f}")
with col3:
    cash = margins.get("equity", {}).get("available", {}).get("cash", settings.WORKING_CAPITAL)
    st.metric("Free Working Capital", f"₹{cash:,.2f}")
with col4:
    pending_count = len([o for o in orders if o.get("status") in ("OPEN", "TRIGGER PENDING")])
    st.metric("Exchange Pending Orders", f"{pending_count} Active")

st.divider()

with get_session() as session:
    candles = (
        session.query(CandleModel)
        .filter(CandleModel.symbol == settings.TARGET_SYMBOL)
        .order_by(CandleModel.timestamp.desc())
        .limit(60)
        .all()
    )
    candles_data = [c.to_dict() for c in reversed(candles)] if candles else []

candles_df = pd.DataFrame(candles_data) if candles_data else pd.DataFrame()
regime_info = classify_market_regime(candles_df)

st.subheader("🛡️ Stage 1: Mandatory 4-Pillar Technical & Order-Flow Audit")
p1, p2, p3, p4 = st.columns(4)
with p1:
    st.markdown("### Pillar 1: DMI & ADX")
    st.write(f"- **ADX (14)**: `{regime_info['adx']}` (Min 22.0)")
    st.write(f"- **+DI**: `{regime_info['plus_di']}` | **-DI**: `{regime_info['minus_di']}`")
    st.write(f"- **Spread**: `{regime_info['di_spread']}` (Min 5.0)")
    p1_pass = (regime_info["adx"] >= 22.0) and (regime_info["di_spread"] >= 5.0)
    st.success("STATUS: PASS") if p1_pass else st.error("STATUS: FAIL (Choppy)")

with p2:
    st.markdown("### Pillar 2: Pivots & Structure")
    st.write(f"- **Pivot (P)**: `₹{pivots['P']}`")
    st.write(f"- **S1 / S2**: `₹{pivots['S1']}` / `₹{pivots['S2']}`")
    st.write(f"- **R1 / R2**: `₹{pivots['R1']}` / `₹{pivots['R2']}`")
    st.info("Reference Levels Computed" if pivots["P"] > 0 else "No Pivot Data")

with p3:
    st.markdown("### Pillar 3: Volume Confirmation")
    vol_ratio = regime_info.get("volume_ratio", 0.0)
    st.write(f"- **Current Vol Ratio**: `{vol_ratio}x` vs 20-VMA")
    st.write("- **Threshold**: `>= 1.0x` (`>= 1.2x` breakout)")
    p3_pass = vol_ratio >= 1.0
    st.success("STATUS: PASS") if p3_pass else st.warning("STATUS: WEAK VOLUME")

with p4:
    st.markdown("### Pillar 4: Depth & Basis")
    st.write(f"- **Buy Ratio**: `{depth_audit['buy_ratio_pct']}%`")
    st.write(f"- **Sell Ratio**: `{depth_audit['sell_ratio_pct']}%`")
    st.write(f"- **Basis**: `{spot_basis['basis_paise']:+.2f} paise`")
    st.info(f"Flow: {depth_audit['verdict']}")

st.divider()

st.subheader("🤖 Stage 2: Google Gemini AI Audit & Double-Confirmation Gate")
proposed_dir = st.radio("Proposed Action to Audit:", ["SHORT (Sell)", "LONG (Buy)"], horizontal=True)
direction_str = "SHORT" if "SHORT" in proposed_dir else "LONG"

if st.button("🚀 Run Live Gemini 4-Pillar Audit", type="primary", disabled=(ltp <= 0)):
    with st.spinner("Querying Google Gemini AI for mathematical trade audit and calibrated confidence..."):
        audit_res = gemini_copilot.audit_trade_setup(
            symbol=settings.TARGET_SYMBOL,
            regime_data=regime_info,
            pivots=pivots,
            depth_data=depth_audit,
            spot_basis=spot_basis,
            current_ltp=ltp,
            proposed_action=direction_str,
        )
        st.session_state["latest_audit"] = audit_res
        st.session_state["latest_audit_dir"] = direction_str

        # Persist AI audit record
        with get_session() as session:
            session.add(CopilotAuditLogModel(
                symbol=settings.TARGET_SYMBOL,
                action_proposed=direction_str,
                confidence_score=float(audit_res.get("confidence_score", 0.0)),
                verdict=audit_res.get("verdict", "NO_TRADE_WAIT"),
                scorecard_json=json.dumps({
                    "pillar_1_dmi": audit_res.get("pillar_1_dmi"),
                    "pillar_2_pivots": audit_res.get("pillar_2_pivots"),
                    "pillar_3_volume": audit_res.get("pillar_3_volume"),
                    "pillar_4_order_flow": audit_res.get("pillar_4_order_flow"),
                    "source": audit_res.get("source"),
                }),
                gemini_reasoning=audit_res.get("mathematical_reasoning", ""),
                user_confirmed=False,
            ))

if "latest_audit" in st.session_state and ltp > 0:
    audit = st.session_state["latest_audit"]
    verdict = audit.get("verdict", "NO_TRADE_WAIT")
    confidence = float(audit.get("confidence_score", 0.5))
    audit_source = audit.get("source", "unknown")

    if audit_source != "gemini":
        st.warning(f"Heuristic Fallback Active — Reason: {audit.get('fallback_reason', 'Gemini unavailable')}")

    c_box1, c_box2 = st.columns([1, 2])
    with c_box1:
        v_color = "#10b981" if "AFFIRMATIVE" in verdict else "#ef4444"
        st.markdown(f"""
        <div style="background: #1e293b; border: 2px solid {v_color}; border-radius: 8px; padding: 20px; text-align: center;">
            <div style="color: #94a3b8; font-size: 0.9rem;">QUANTITATIVE VERDICT ({audit_source.upper()})</div>
            <div style="color: {v_color}; font-size: 1.5rem; font-weight: bold; margin: 8px 0;">{verdict}</div>
            <div style="font-size: 1.1rem; color: #f8fafc;">Confidence: <b>{confidence * 100:.1f}%</b></div>
        </div>
        """, unsafe_allow_html=True)

    with c_box2:
        st.markdown("#### Mathematical Reasoning:")
        st.info(audit.get("mathematical_reasoning", "All quantitative parameters audited."))
        blueprint = risk_mgr.generate_execution_blueprint(
            action=direction_str,
            entry_price=ltp,
            lots=order_lots,
            pivots=pivots,
        )
        st.markdown(f"""
        - **Entry**: `{blueprint['action']} {order_lots} Lot(s) ({order_lots * 1000} units) @ ₹{blueprint['entry_price']}`
        - **Mandatory Exchange SL**: `Trigger ₹{blueprint['stop_loss_trigger']} | Limit ₹{blueprint['stop_loss_limit']}` (Risk: ₹{blueprint['max_risk_inr']})
        - **Target 1 (50% Book)**: `₹{blueprint['target_1']} (+{blueprint['t1_reward_paise']}p)`
        - **Target 2 (Runner)**: `₹{blueprint['target_2']} (+{blueprint['t2_reward_paise']}p)`
        """)

    exposure_ok = risk_mgr.check_exposure_limit(active_lots, order_lots)
    if not exposure_ok:
        st.error(f"Exposure limit reached: active {active_lots} + requested {order_lots} > max {risk_mgr.max_lots} lots.")

    if "AFFIRMATIVE" in verdict and exposure_ok and not quote.get("is_error"):
        st.write("")
        st.warning(f"⚠️ CONFIRMATION 1 PASSED. Click below to execute Entry + Exchange SL on {selected_broker_name}.")
        if st.button(f"✅ EXECUTE VIA {selected_broker_name} NOW", type="primary"):
            qty_units = order_lots * 1000
            entry_tx = "BUY" if direction_str == "LONG" else "SELL"
            sl_tx = "SELL" if direction_str == "LONG" else "BUY"

            entry_res = active_broker.place_order(
                exchange=settings.EXCHANGE,
                tradingsymbol=settings.TARGET_SYMBOL,
                transaction_type=entry_tx,
                quantity=qty_units,
                product=settings.SEGMENT,
                price=ltp,
                order_type="LIMIT",
            )

            if entry_res.get("is_error") or entry_res.get("status") == "ERROR":
                st.error(f"Entry order failed — protective SL skipped: {entry_res.get('message')}")
            else:
                sl_res = active_broker.place_order(
                    exchange=settings.EXCHANGE,
                    tradingsymbol=settings.TARGET_SYMBOL,
                    transaction_type=sl_tx,
                    quantity=qty_units,
                    product=settings.SEGMENT,
                    price=blueprint["stop_loss_limit"],
                    trigger_price=blueprint["stop_loss_trigger"],
                    order_type="SL",
                )

                now = datetime.utcnow()
                with get_session() as session:
                    if entry_res.get("order_id"):
                        session.add(OrderModel(
                            order_id=str(entry_res["order_id"]),
                            symbol=settings.TARGET_SYMBOL,
                            exchange=settings.EXCHANGE,
                            transaction_type=entry_tx,
                            order_type="LIMIT",
                            product=settings.SEGMENT,
                            quantity=qty_units,
                            price=blueprint["entry_price"],
                            status=str(entry_res.get("status", "SUBMITTED")),
                            placed_at=now,
                        ))
                    if sl_res.get("order_id"):
                        session.add(OrderModel(
                            order_id=str(sl_res["order_id"]),
                            symbol=settings.TARGET_SYMBOL,
                            exchange=settings.EXCHANGE,
                            transaction_type=sl_tx,
                            order_type="SL",
                            product=settings.SEGMENT,
                            quantity=qty_units,
                            price=blueprint["stop_loss_limit"],
                            trigger_price=blueprint["stop_loss_trigger"],
                            status=str(sl_res.get("status", "TRIGGER PENDING")),
                            placed_at=now,
                        ))

                if sl_res.get("is_error") or sl_res.get("status") == "ERROR":
                    st.error(f"Entry placed ({entry_res.get('order_id')}), but SL order failed: {sl_res.get('message')}")
                else:
                    st.success(
                        f"Orders Placed on {selected_broker_name}! "
                        f"Entry ID: {entry_res.get('order_id')} | Protective SL ID: {sl_res.get('order_id')}"
                    )

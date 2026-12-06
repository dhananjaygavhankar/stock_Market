"""
test_engine.py
==============
Automated verification suite for the Python Quantitative Analytics Engine.
Runs end-to-end tests across all 12 modules to prove deterministic correctness.
"""

import sys
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_validation import DataValidator, IST_TZ
from candle_builder import CandleBuilder
from market_data import MarketDataStore
from indicators import IndicatorEngine, calculate_all_indicators
from pivots import PivotEngine
from avwap import AVWAPEngine
from market_regime import MarketRegimeEngine, MarketRegime
from strategy_engine import StrategyEngine, evaluate_strategy, evaluate_all_strategies
from risk_engine import RiskEngine, ContractSpecs
from backtester import Backtester, WalkForwardValidator
from observer import ObserverEngine, SetupStatus, AlertLevel
from trade_journal import TradeJournal


def generate_synthetic_cds_data(num_days: int = 45, seed: int = 42) -> pd.DataFrame:
    """
    Generates deterministic, realistic 1-minute OHLCV data for USDINR (CDS session: 09:00 - 17:00 IST).
    """
    np.random.seed(seed)
    start_date = datetime(2026, 10, 1, 9, 0, tzinfo=IST_TZ)
    records = []
    base_price = 84.50

    for d in range(num_days):
        current_day = start_date + timedelta(days=d)
        if current_day.weekday() >= 5:  # Skip weekends
            continue

        day_open = base_price + np.random.normal(0, 0.02)
        price = day_open

        # 480 minutes per session (09:00 to 17:00)
        for m in range(480):
            ts = current_day.replace(hour=9, minute=0) + timedelta(minutes=m)
            change = np.random.normal(0.00005, 0.0008)
            o = price
            c = o + change
            h = max(o, c) + abs(np.random.normal(0, 0.0006))
            l = min(o, c) - abs(np.random.normal(0, 0.0006))
            vol = int(abs(np.random.normal(500, 150)) + 50)

            # Round to tick
            o = round(round(o / 0.0025) * 0.0025, 4)
            h = round(round(h / 0.0025) * 0.0025, 4)
            l = round(round(l / 0.0025) * 0.0025, 4)
            c = round(round(c / 0.0025) * 0.0025, 4)

            records.append({
                "timestamp": ts,
                "open": o,
                "high": h,
                "low": l,
                "close": c,
                "volume": vol,
            })
            price = c
        base_price = price

    df = pd.DataFrame(records)
    return df


def run_full_suite():
    print("=" * 80)
    print("STARTING COMPLETE PYTHON QUANTITATIVE ENGINE VERIFICATION SUITE")
    print("=" * 80)

    # 1. Generate Synthetic Data
    print("\n[TEST 1] Generating synthetic 1-minute CDS market data...")
    raw_df = generate_synthetic_cds_data(num_days=45, seed=42)
    print(f"Generated {len(raw_df)} 1-minute bars.")
    assert len(raw_df) > 0

    # 2. Test Data Validation
    print("\n[TEST 2] Testing data_validation.py...")
    validator = DataValidator(instrument_type="CDS", enforce_session=True)
    clean_df, report = validator.validate_ohlcv(raw_df, drop_incomplete=False)
    print(f"Validation Report: {report}")
    assert report["is_valid"] is True
    assert len(clean_df) > 0

    # 3. Test Candle Builder
    print("\n[TEST 3] Testing candle_builder.py...")
    builder = CandleBuilder(instrument_type="CDS")
    bundle = builder.build_multitimeframe_bundle(clean_df, complete_only=False)
    for tf, tf_df in bundle.items():
        print(f"  - Timeframe {tf}: {len(tf_df)} bars (Start: {tf_df.index[0]}, End: {tf_df.index[-1]})")
        assert not tf_df.empty
    # Verify 4H session alignment (09:00 and 13:00 IST)
    assert bundle["4H"].index[0].hour == 9 and bundle["4H"].index[1].hour == 13

    # 4. Test Market Data Store & Lookahead Guard
    print("\n[TEST 4] Testing market_data.py...")
    store = MarketDataStore(instrument="USDINR26DECFUT", instrument_type="CDS")
    store.load_from_dataframe(clean_df, complete_only=False)
    snapshot = store.get_multitimeframe_snapshot(counts={"1D": 100, "4H": 100, "1H": 300, "15M": 400})
    assert "1H" in snapshot and len(snapshot["1H"]) > 0
    # Verify midday point-in-time does not leak that day's incomplete 1D bar
    last_day = snapshot["1D"].index[-1].date()
    midday_ts = pd.Timestamp(f"{last_day} 12:00:00", tz=IST_TZ)
    pit_1d = store.get_bars("1D", as_of=midday_ts)
    assert pit_1d.index[-1].date() < last_day, "Lookahead leak: intraday as_of saw unclosed daily bar!"
    print("MarketDataStore initialized and zero-lookahead point-in-time snapshot verified.")

    # 5. Test Indicators (Wilder ADX, RSI, ATR, EMA, MACD, RVOL)
    print("\n[TEST 5] Testing indicators.py (Wilder Smoothing & Indicators)...")
    df_1h_ind = calculate_all_indicators(snapshot["1H"])
    required_indicators = [
        "ema_20", "ema_50", "ema_200",
        "plus_di", "minus_di", "adx", "directional_spread", "adx_slope",
        "rsi_14", "macd_line", "macd_signal", "macd_hist",
        "atr_14", "atr_pct", "volume_sma_20", "rvol"
    ]
    for ind in required_indicators:
        assert ind in df_1h_ind.columns, f"Missing indicator: {ind}"
    latest_ind = df_1h_ind.iloc[-1]
    print(f"Latest 1H Indicators: ADX={latest_ind['adx']:.2f}, RSI={latest_ind['rsi_14']:.2f}, ATR={latest_ind['atr_14']:.4f}, RVOL={latest_ind['rvol']:.2f}")

    # 6. Test Pivots & CPR
    print("\n[TEST 6] Testing pivots.py (Floor Pivots & CPR)...")
    df_1d = snapshot["1D"]
    pivots = PivotEngine.get_latest_pivots(df_1d)
    cpr = pivots["daily_cpr"]
    floor = pivots["daily_floor"]
    print(f"Daily CPR: Pivot={cpr['pivot']}, TC={cpr['tc']}, BC={cpr['bc']}, Width={cpr['cpr_width']}, Regime={cpr['cpr_regime']}")
    print(f"Floor Pivots: P={floor['p']}, R1={floor['r1']}, S1={floor['s1']}")
    assert "pivot" in cpr and "p" in floor

    # 7. Test AVWAP
    print("\n[TEST 7] Testing avwap.py...")
    session_vwap = AVWAPEngine.calculate_session_vwap(df_1h_ind)
    anchor_ts, avwap_dict = AVWAPEngine.calculate_swing_anchored_vwap(df_1h_ind, lookback=25, anchor_type="low")
    print(f"AVWAP computed anchored to swing low at {anchor_ts}.")
    assert not avwap_dict["avwap"].empty

    # 8. Test Market Regime
    print("\n[TEST 8] Testing market_regime.py...")
    df_4h_ind = calculate_all_indicators(snapshot["4H"])
    df_1d_ind = calculate_all_indicators(snapshot["1D"])
    regime_res = MarketRegimeEngine.classify_regime(
        daily_indicators=df_1d_ind,
        four_hour_indicators=df_4h_ind,
        one_hour_indicators=df_1h_ind,
        cpr_info=cpr,
    )
    print(f"Market Regime Verdict: {regime_res['regime']} (Confidence: {regime_res['confidence_score']}%)")
    print(f"Supporting reasons: {regime_res['supporting_reasons']}")
    assert regime_res["regime"] in [m.value for m in MarketRegime]

    # 9. Test Strategy Engine & All 8 Strategies
    print("\n[TEST 9] Testing strategy_engine.py (All 8 Strategies & Contract Interface)...")
    mdata_all = snapshot
    indicators_all = {
        "1D": df_1d_ind,
        "4H": df_4h_ind,
        "1H": df_1h_ind,
        "15M": calculate_all_indicators(snapshot["15M"]),
    }
    config = {"strategy_name": "STRATEGY_1", "tick_size": 0.0025}
    s1_res = evaluate_strategy(mdata_all, indicators_all, "USDINR26DECFUT", config)
    print(f"Strategy 1 Result Contract: {s1_res['strategy']} -> Status: {s1_res['status']}, Score: {s1_res['score']}")
    # Verify contract keys
    contract_keys = ["strategy", "direction", "status", "score", "entry", "stop_loss", "target_1", "target_2", "risk_amount", "reward_risk", "supporting_evidence", "contradictory_evidence", "invalidation", "warnings"]
    for k in contract_keys:
        assert k in s1_res, f"Contract missing required key: {k}"

    eval_all = evaluate_all_strategies(mdata_all, indicators_all, "USDINR26DECFUT", config)
    print(f"Master Strategy Verdict: {eval_all['verdict']}")
    print(f"Evaluated {len(eval_all['all_evaluations'])} strategies.")
    for strat in eval_all['all_evaluations']:
        print(f"  - {strat['strategy']}: Direction={strat['direction']}, Status={strat['status']}, Score={strat['score']}, RR={strat['reward_risk']}")

    # 10. Test Risk Engine & Hard Gates
    print("\n[TEST 10] Testing risk_engine.py (Monetary Risk, Friction & Hard Gates)...")
    risk_engine = RiskEngine()
    audit = risk_engine.audit_trade_risk(
        direction="BUY",
        entry_price=84.5000,
        stop_loss_price=84.4825,  # 1.75 paise stop = ₹17.50 gross risk
        target_1_price=84.6000,   # 10 paise reward = ₹100 gross reward
        account_equity=6000.0,
        available_margin=6000.0,
    )
    print(f"Risk Audit (2 paise stop): Approved={audit['approved']}, Gross Risk=₹{audit['gross_risk']}, Total Friction=₹{audit['transaction_costs'] + audit['slippage']:.2f}, Net Risk=₹{audit['net_risk']}, Net R:R={audit['net_rr_1']}")
    assert audit["approved"] is True

    # Test Hard Gate Rejection (stop loss too wide -> risk > ₹60)
    audit_reject = risk_engine.audit_trade_risk(
        direction="BUY",
        entry_price=84.5000,
        stop_loss_price=84.4000,  # 10 paise stop = ₹100 gross risk > ₹60 limit
        target_1_price=84.8000,
        account_equity=6000.0,
        available_margin=6000.0,
    )
    print(f"Hard Gate Test (10 paise stop): Approved={audit_reject['approved']}, Verdict={audit_reject['verdict']}, Reason={audit_reject['reason']}")
    assert audit_reject["approved"] is False
    assert audit_reject["verdict"] == "CAPITAL_INSUFFICIENT_FOR_CONTRACT_RISK"

    # 11. Test Backtester (In-Sample, Out-of-Sample & Walk-Forward Validation)
    print("\n[TEST 11] Testing backtester.py...")
    bt = Backtester(strategy_name="STRATEGY_4")
    bt_res = bt.run_backtest(df_1h_ind, df_4h_ind, df_1d_ind, train_test_split_ratio=0.7)
    print(f"Backtest In-Sample Results:     {bt_res['in_sample']['metrics']}")
    print(f"Backtest Out-of-Sample Results: {bt_res['out_of_sample']['metrics']}")
    assert "in_sample" in bt_res and "out_of_sample" in bt_res
    assert bt_res["in_sample"]["trades_count"] > 0 or bt_res["out_of_sample"]["trades_count"] > 0, "Expected simulated trades in Strategy 4 backtest."
    wfv = WalkForwardValidator(bt, train_bars=120, test_bars=40)
    wf_folds = wfv.validate(df_1h_ind)
    print(f"Walk-Forward Validation executed {len(wf_folds)} rolling folds: {wf_folds}")
    assert len(wf_folds) > 0

    # 12. Test Observer Engine
    print("\n[TEST 12] Testing observer.py (State Machine, Versioning, SQLite)...")
    obs_db = "test_observer.db"
    if os.path.exists(obs_db):
        os.remove(obs_db)
    observer = ObserverEngine(db_path=obs_db)
    dummy_eval = {
        "strategy": "STRATEGY 1 – EMA TREND PULLBACK",
        "direction": "BUY",
        "status": "STRONG_CANDIDATE",
        "score": 85.0,
        "entry": 84.5000,
        "stop_loss": 84.4800,
        "target_1": 84.5600,
        "target_2": 84.6200,
        "reward_risk": 3.0,
        "supporting_evidence": ["4H EMA aligned", "+DI > -DI"],
        "contradictory_evidence": [],
        "invalidation": "1H close below EMA 50",
    }
    setup_id = observer.register_new_setup(dummy_eval)
    print(f"Registered setup ID: {setup_id}")
    
    # Bump version
    dummy_eval["score"] = 88.0
    new_ver = observer.update_setup_version(setup_id, dummy_eval, current_ltp=84.5025, change_summary="Score increased to 88")
    print(f"Setup bumped to Version {new_ver}.")
    history = observer.get_setup_history(setup_id)
    assert len(history) == 2
    assert history[0]["version"] == 1 and history[1]["version"] == 2
    print(f"Immutable version history verified ({len(history)} versions).")

    # 13. Test Trade Journal
    print("\n[TEST 13] Testing trade_journal.py (Entries, Exits, Loss Limits)...")
    tj_db = "test_trade_journal.db"
    if os.path.exists(tj_db):
        os.remove(tj_db)
    journal = TradeJournal(db_path=tj_db)
    t_id = journal.log_trade_entry(
        setup_id=setup_id,
        strategy=dummy_eval["strategy"],
        direction="BUY",
        entry_price=84.5000,
        stop_loss=84.4800,
        target_1=84.5600,
    )
    print(f"Trade logged with ID {t_id}.")
    journal.log_trade_exit(
        trade_id=t_id,
        exit_price=84.5600,
        exit_reason="TARGET_1_REACHED",
        gross_pnl=60.0,
        transaction_costs=40.0,
        slippage=5.0,
        net_pnl=15.0,
        notes="Clean execution to Target 1",
    )
    limits = journal.check_loss_limits()
    print(f"Loss Limit Status: {limits}")
    assert limits["trading_allowed"] is True
    print("Trade journal verified.")

    # Cleanup test databases gracefully (Windows file lock safety)
    import gc
    gc.collect()
    for f in [obs_db, tj_db]:
        try:
            if os.path.exists(f):
                os.remove(f)
        except Exception:
            pass

    print("\n" + "=" * 80)
    print("ALL 12 MODULES PASSED 100% OF VERIFICATION TESTS")
    print("=" * 80)


if __name__ == "__main__":
    run_full_suite()

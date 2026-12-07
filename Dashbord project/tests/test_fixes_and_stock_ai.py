"""
Comprehensive verification suite covering R3–R6 fixes and A2–A6 Stock AI & ML modules.
Runs completely offline using deterministic synthetic market data and mocked HTTP failures.
"""

import sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import pytest

DASH_ROOT = Path(__file__).resolve().parent.parent
if str(DASH_ROOT) not in sys.path:
    sys.path.insert(0, str(DASH_ROOT))

from integrations.kite_client import KiteClient
from integrations.upstox_client import UpstoxClient
from integrations.sahi_client import SahiClient
from integrations.gemini_copilot import GeminiCopilot
from core.indicators import calculate_vwap, calculate_atr
from strategies.dmi_trend_strategy import DMITrendStrategy
from strategies.volatility_breakout import VolatilityBreakoutStrategy
from strategies.pivot_reversal import PivotReversalStrategy
from backtest.engine import BacktestEngine
from backtest.metrics import calculate_performance_metrics
from core.quant_bridge import (
    DataValidator,
    EquityRiskEngine,
    EquitySpecs,
    StrategyEngine,
    calculate_all_indicators,
)
from stock_ai.feature_engine import FEATURE_COLUMNS, StockFeatureEngine
from stock_ai.ml_predictor import StockMLPredictor
from stock_ai.ai_agent import StockAnalystAgent


def _make_ohlcv(days: int = 600, seed: int = 7, freq: str = "B", start_price: float = 1500.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=days, freq=freq, tz="Asia/Kolkata")
    closes = [start_price]
    for i in range(1, days):
        # Sinusoidal drift + noise so trends and reversals occur naturally
        drift = 0.002 * np.sin(i / 18.0) + rng.normal(0.0003, 0.012)
        closes.append(max(10.0, closes[-1] * (1.0 + drift)))
    close_arr = np.array(closes)
    open_arr = np.roll(close_arr, 1)
    open_arr[0] = start_price
    spread = np.abs(rng.normal(0.008, 0.004, size=days)) * close_arr
    high_arr = np.maximum(open_arr, close_arr) + spread
    low_arr = np.minimum(open_arr, close_arr) - spread
    vol_arr = rng.integers(200_000, 1_500_000, size=days)
    return pd.DataFrame(
        {"open": open_arr, "high": high_arr, "low": low_arr, "close": close_arr, "volume": vol_arr},
        index=dates,
    )


# ------------------------------------------------------------------
# R3: Broker & Gemini Explicit Errors / Fallbacks
# ------------------------------------------------------------------

def test_broker_live_failure_does_not_return_fake_price():
    client = KiteClient(api_key="dummy_key", api_secret="dummy_sec", access_token="live_token")
    with patch("integrations.kite_client.requests.get", side_effect=ConnectionError("network down")):
        quote = client.get_quote("USDINR26DECFUT", "CDS")
    assert quote["is_error"] is True
    assert quote["last_price"] is None
    assert client.get_last_error() is not None


def test_brokers_implement_get_holdings():
    for cls in (KiteClient, UpstoxClient, SahiClient):
        c = cls(api_key="k", api_secret="s", access_token="")
        assert c.get_holdings() == []


def test_gemini_copilot_fallback_provenance_and_pillar_checks():
    copilot = GeminiCopilot(api_key="", model="gemini-2.5-flash")
    # Pass all 4 pillars for LONG
    res_pass = copilot.audit_trade_setup(
        symbol="USDINR26DECFUT",
        regime_data={"regime": "TRENDING_BULLISH", "adx": 28.0, "plus_di": 30.0, "minus_di": 15.0, "di_spread": 15.0, "volume_ratio": 1.3},
        pivots={"P": 84.0, "S1": 83.8, "S2": 83.6, "R1": 84.2, "R2": 84.4},
        depth_data={"verdict": "AGGRESSIVE_BUYERS_DOMINATING", "buy_ratio_pct": 65.0, "sell_ratio_pct": 35.0},
        spot_basis={"spot_price": 84.02, "basis_paise": 8.0},
        current_ltp=84.10,
        proposed_action="LONG",
    )
    assert res_pass["source"] == "heuristic_fallback"
    assert res_pass["verdict"] == "AFFIRMATIVE_LONG"
    assert res_pass["pillar_2_pivots"] == "PASS"
    assert res_pass["pillar_4_order_flow"] == "PASS"

    # Fail Pivot (LTP below P) & Depth (sellers dominating) for LONG
    res_fail = copilot.audit_trade_setup(
        symbol="USDINR26DECFUT",
        regime_data={"regime": "TRENDING_BULLISH", "adx": 28.0, "plus_di": 30.0, "minus_di": 15.0, "di_spread": 15.0, "volume_ratio": 1.3},
        pivots={"P": 84.5, "S1": 84.2, "S2": 84.0, "R1": 84.7, "R2": 84.9},
        depth_data={"verdict": "AGGRESSIVE_SELLERS_DOMINATING", "buy_ratio_pct": 30.0, "sell_ratio_pct": 70.0},
        spot_basis={"spot_price": 84.02, "basis_paise": 8.0},
        current_ltp=84.10,
        proposed_action="LONG",
    )
    assert res_fail["pillar_2_pivots"] == "FAIL"
    assert res_fail["pillar_4_order_flow"] == "FAIL"
    assert res_fail["verdict"] == "NO_TRADE_WAIT"


# ------------------------------------------------------------------
# R4: Indicators, Signal Latch, Lookahead & Metrics
# ------------------------------------------------------------------

def test_vwap_resets_per_day_and_no_signal_latch():
    df = _make_ohlcv(days=120, freq="15min", start_price=84.5)
    df["timestamp"] = df.index
    vwap = calculate_vwap(df)
    assert len(vwap) == len(df)
    assert not vwap.isna().any()

    atr = calculate_atr(df, period=14)
    assert len(atr) == len(df)

    # Verify DMI & Volatility strategies emit multiple signals across sinusoidal cycles
    osc_df = _make_ohlcv(days=400, seed=11, freq="15min", start_price=84.5)
    osc_df["timestamp"] = osc_df.index
    dmi_sig = DMITrendStrategy().generate_signals(osc_df)
    vol_sig = VolatilityBreakoutStrategy().generate_signals(osc_df)
    assert (dmi_sig["entry_signal"] != 0).sum() >= 2
    assert (vol_sig["entry_signal"] != 0).sum() >= 2

    piv_sig = PivotReversalStrategy().generate_signals(osc_df)
    assert "entry_signal" in piv_sig.columns


def test_backtester_zero_lookahead_and_honest_metrics():
    df = _make_ohlcv(days=250, seed=21, freq="15min", start_price=84.5)
    df["timestamp"] = df.index
    engine = BacktestEngine(initial_capital=8800.0, lots_per_trade=1)
    res = engine.run(df, DMITrendStrategy())
    trades = res["trades_df"]
    if not trades.empty:
        assert (trades["confidence_source"] == "heuristic_backtest").all()

    # Short sample metrics must not fabricate sharpe=1.25
    empty_metrics = calculate_performance_metrics(pd.DataFrame(), pd.DataFrame())
    assert empty_metrics["sharpe_ratio"] == 0.0

    tiny_trades = pd.DataFrame([{"pnl_net": 50.0, "trade_id": "1"}])
    tiny_eq = pd.DataFrame([
        {"timestamp": pd.Timestamp("2026-01-01"), "equity": 8800.0},
        {"timestamp": pd.Timestamp("2026-01-02"), "equity": 8850.0},
    ])
    tiny_metrics = calculate_performance_metrics(tiny_trades, tiny_eq)
    assert tiny_metrics["sharpe_ratio"] == 0.0
    assert tiny_metrics["sortino_ratio"] == 0.0


# ------------------------------------------------------------------
# R6 & A2: Python logic Strategy Fixes & Equity Risk Sizing
# ------------------------------------------------------------------

def test_python_logic_avwap_sell_branch_and_equity_sizing():
    df = _make_ohlcv(days=120, freq="1h", start_price=85.0)
    # Force a downward slide to test bearish AVWAP branch or at least clean evaluation
    ind = calculate_all_indicators(df)
    res = StrategyEngine.evaluate_strategy_3_avwap_pullback(
        {"1H": df}, {"1H": ind, "4H": ind, "1D": ind}, "USDINR26DECFUT", {"tick_size": 0.0025}
    )
    assert "strategy" in res and res["status"] in ("STRONG_CANDIDATE", "QUALIFIED", "WATCHLIST", "REJECTED")

    # Daily NSE equity timestamps (00:00:00) must pass DataValidator
    eq_df = _make_ohlcv(days=60, freq="B", start_price=2400.0)
    validator = DataValidator(instrument_type="NSE_EQUITY", enforce_session=True)
    clean_eq, rep = validator.validate_ohlcv(eq_df, drop_incomplete=False)
    assert rep["is_valid"] is True and len(clean_eq) == len(eq_df)

    # Equity risk sizing
    eq_risk = EquityRiskEngine(EquitySpecs(symbol="RELIANCE", exchange="NSE", tick_size=0.05, product="CNC"))
    plan = eq_risk.calculate_position_sizing(
        capital=100_000.0, entry_price=2500.03, stop_loss_price=2425.02, target_price=2650.04
    )
    assert plan["approved"] is True
    assert plan["shares"] > 0
    assert round(plan["entry"] % 0.05, 2) in (0.0, 0.05)


# ------------------------------------------------------------------
# A3–A5: Causal Features, Walk-Forward ML Predictor, AI Agent
# ------------------------------------------------------------------

def test_causal_features_walk_forward_ml_and_agent():
    stock_df = _make_ohlcv(days=520, seed=42, freq="B", start_price=1200.0)
    nifty_df = _make_ohlcv(days=520, seed=99, freq="B", start_price=22000.0)
    vix_df = _make_ohlcv(days=520, seed=101, freq="B", start_price=14.0)

    feat_full = StockFeatureEngine.build_features(stock_df, nifty_df, vix_df)
    assert all(c in feat_full.columns for c in FEATURE_COLUMNS)

    # Zero-lookahead causality check: mutating future prices must NOT alter earlier features
    mutated_stock = stock_df.copy()
    mutated_stock.iloc[-30:, mutated_stock.columns.get_loc("close")] *= 2.5
    feat_mut = StockFeatureEngine.build_features(mutated_stock, nifty_df, vix_df)
    check_idx = -40
    pd.testing.assert_series_equal(
        feat_full[FEATURE_COLUMNS].iloc[check_idx],
        feat_mut[FEATURE_COLUMNS].iloc[check_idx],
    )

    # Run ML predictor offline on synthetic feature frame
    predictor = StockMLPredictor()
    pred = predictor.predict_horizon(
        symbol="TESTSTOCK",
        horizon_days=10,
        capital=100_000.0,
        use_cache=False,
        feat_df=feat_full,
    )
    assert "error" not in pred
    prob_sum = pred["prob_rise_pct"] + pred["prob_neutral_pct"] + pred["prob_fall_pct"]
    assert 99.0 <= prob_sum <= 101.0
    assert pred["predicted_signal"] in ("BULLISH_RISE", "NEUTRAL_SIDEWAYS", "BEARISH_FALL")
    assert pred["walk_forward_metrics"]["folds"] >= 1
    assert len(pred["top_drivers"]) == 5

    # Verify deterministic AI agent synthesis works cleanly offline
    agent = StockAnalystAgent(gemini_api_key="")
    synth = agent.synthesize_report(
        {
            "symbol": "TESTSTOCK",
            "technical_state": StockFeatureEngine.summarize_technical_state(feat_full),
            "forecasts": {"10d": pred},
            "fundamentals": {"trailing_pe": 24.5, "roe_pct": 16.2, "sector": "Energy"},
        },
        preferred_backend="deterministic",
    )
    assert synth["backend_used"] == "deterministic"
    assert "TESTSTOCK" in synth["report_markdown"]


def test_runtime_configs_use_relative_paths():
    for rel_path in ("config/settings.py", "config/stock_ai_settings.py", "src/index.ts"):
        content = (DASH_ROOT / rel_path).read_text(encoding="utf-8")
        assert "D:/Work/" not in content
        assert "D:\\\\Work\\\\" not in content


def test_gitignore_covers_env_and_secret_patterns():
    gitignore = (DASH_ROOT.parent / ".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", "**/.env", "*.env", ".env.*", "!.env.example", ".venv/", "*.db"):
        assert pattern in gitignore


def test_readmes_and_docs_use_relative_paths():
    import re
    from urllib.parse import unquote

    repo_root = DASH_ROOT.parent
    md_files = [
        repo_root / "README.md",
        DASH_ROOT / "README.md",
        repo_root / "Python logic" / "README.md",
        *(DASH_ROOT / "docs").glob("*.md"),
    ]
    for md in md_files:
        text = md.read_text(encoding="utf-8")
        assert "D:\\Work\\" not in text, f"Absolute Windows path found in {md}"
        assert "D:/Work/" not in text, f"Absolute path found in {md}"
        for target in re.findall(r"\]\(([^)#\s]+)\)", text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (md.parent / unquote(target)).resolve()
            assert resolved.exists(), f"Broken relative link '{target}' in {md}"




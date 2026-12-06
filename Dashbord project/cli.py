"""
Command Line Interface for Quantitative Risk Pilot, Backtester & Stock AI Prediction Agent.
Supports database seeding, 4-pillar audits, backtesting, AI stock predictions, portfolio scans, and web launch.
"""

import sys
import argparse
from pathlib import Path

root_dir = Path(__file__).resolve().parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

import pandas as pd
from config.settings import settings
from database.connection import init_db, get_session
from database.seed_data import seed_database
from database.schema import CandleModel
from integrations.kite_client import kite_client
from integrations.gemini_copilot import gemini_copilot
from core.indicators import calculate_classical_pivots
from core.regime_engine import classify_market_regime
from core.order_flow import analyze_order_book_depth, calculate_futures_basis
from strategies.dmi_trend_strategy import DMITrendStrategy
from strategies.pivot_reversal import PivotReversalStrategy
from strategies.volatility_breakout import VolatilityBreakoutStrategy
from backtest.engine import BacktestEngine


def cmd_seed(args):
    """Seed database with historical candles and sample trades."""
    print(f"Seeding database with {args.days} days of data...")
    seed_database(days_back=args.days)
    print("Seeding complete!")


def cmd_audit(args):
    """Run live 4-pillar technical & order-flow audit."""
    init_db()
    print("=" * 60)
    print(f"RUNNING 4-PILLAR QUANTITATIVE AUDIT ON {settings.TARGET_SYMBOL}")
    print("=" * 60)

    quote = kite_client.get_quote(settings.TARGET_SYMBOL, settings.EXCHANGE)
    if quote.get("is_error"):
        print(f"ERROR: Quote fetch failed: {quote.get('error')}")
        return

    ltp = float(quote.get("last_price", 0.0))
    ohlc = quote.get("ohlc", {"open": ltp, "high": ltp, "low": ltp, "close": ltp})
    pivots = calculate_classical_pivots(ohlc["high"], ohlc["low"], ohlc["close"])
    depth = analyze_order_book_depth(quote.get("depth", {}))
    spot_basis = calculate_futures_basis(ltp, round(ltp - 0.0825, 4))

    with get_session() as session:
        candles = session.query(CandleModel).order_by(CandleModel.timestamp.desc()).limit(60).all()
        candles_data = [c.to_dict() for c in reversed(candles)] if candles else []

    candles_df = pd.DataFrame(candles_data) if candles_data else pd.DataFrame()
    regime = classify_market_regime(candles_df)

    print(f"1. Market State: LTP: ₹{ltp:.4f} | Basis: {spot_basis['basis_paise']:+.2f}p | Pivot P: ₹{pivots['P']}")
    print(f"2. Regime: {regime['regime']} (ADX: {regime['adx']}, Spread: {regime['di_spread']})")
    print(f"3. Order Flow: {depth['verdict']} (Buy: {depth['buy_ratio_pct']}%, Sell: {depth['sell_ratio_pct']}%)")

    print("\nConsulting Gemini AI Co-Pilot...")
    audit = gemini_copilot.audit_trade_setup(
        symbol=settings.TARGET_SYMBOL,
        regime_data=regime,
        pivots=pivots,
        depth_data=depth,
        spot_basis=spot_basis,
        current_ltp=ltp,
        proposed_action=args.action.upper(),
    )

    print("-" * 60)
    print(f"SOURCE:     {audit.get('source')}")
    if audit.get("fallback_reason"):
        print(f"FALLBACK:   {audit.get('fallback_reason')}")
    print(f"VERDICT:    {audit.get('verdict')}")
    print(f"CONFIDENCE: {audit.get('confidence_score', 0) * 100:.1f}%")
    print(f"REASONING:  {audit.get('mathematical_reasoning')}")
    print("-" * 60)


def cmd_backtest(args):
    """Execute strategy backtest from command line."""
    init_db()
    print("=" * 60)
    print(f"RUNNING BACKTEST: {args.strategy}")
    print("=" * 60)

    with get_session() as session:
        candles = (
            session.query(CandleModel)
            .filter(CandleModel.symbol == settings.TARGET_SYMBOL)
            .order_by(CandleModel.timestamp.asc())
            .all()
        )
        candles_data = [c.to_dict() for c in candles] if candles else []

    if not candles_data:
        print("Error: No candle data found. Run 'python cli.py seed' first.")
        return

    df = pd.DataFrame(candles_data)
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    strat_map = {
        "dmi": DMITrendStrategy(),
        "pivot": PivotReversalStrategy(),
        "vol": VolatilityBreakoutStrategy(),
    }
    strategy = strat_map.get(args.strategy.lower(), DMITrendStrategy())

    engine = BacktestEngine(
        initial_capital=settings.WORKING_CAPITAL,
        lots_per_trade=1,
        friction_per_trade=settings.ROUND_TRIP_FRICTION_INR,
        tick_size=settings.TICK_SIZE,
        slippage_ticks=1,
    )

    res = engine.run(df, strategy)
    m = res["metrics"]

    print(f"Strategy:         {res['strategy_name']}")
    print(f"Net Profit:       ₹{m['net_profit']:+,.2f} ({m['total_return_pct']:+.1f}%)")
    print(f"Win Rate:         {m['win_rate']:.1f}% ({m['winning_trades']}W / {m['losing_trades']}L)")
    print(f"Profit Factor:    {m['profit_factor']:.2f}")
    print(f"Sharpe Ratio:     {m['sharpe_ratio']:.2f}")
    print(f"Sortino Ratio:    {m['sortino_ratio']:.2f}")
    print(f"Max Drawdown:     {m['max_drawdown_pct']:.2f}% (-₹{m['max_drawdown_inr']:,.2f})")
    print(f"Expectancy:       ₹{m['expectancy']:.2f} / trade")
    print(f"Total Trades:     {m['total_trades']}")
    print("=" * 60)


def cmd_predict(args):
    """Run AI stock rise/fall forecast and analyst synthesis for an NSE/BSE ticker."""
    from stock_ai.ai_agent import StockAnalystAgent

    horizons = [int(h.strip()) for h in args.horizons.split(",") if h.strip()]
    agent = StockAnalystAgent()
    res = agent.analyze_stock_with_ai(
        symbol=args.symbol,
        horizons=horizons,
        capital=args.capital,
        preferred_backend=args.backend,
    )
    bundle = res["bundle"]
    syn = res["synthesis"]

    if bundle.get("error"):
        print(f"ERROR: {bundle['error']}")
        return

    print("=" * 70)
    print(f"AI STOCK FORECAST: {bundle['symbol']} (Backend: {syn.get('backend_used')})")
    print("=" * 70)
    for hk, f in bundle.get("forecasts", {}).items():
        if f.get("error"):
            print(f"[{hk}] Error: {f['error']}")
            continue
        wf = f["walk_forward_metrics"]
        print(
            f"[{hk}] {f['predicted_signal']} | Rise: {f['prob_rise_pct']}% | Neutral: {f['prob_neutral_pct']}% | "
            f"Fall: {f['prob_fall_pct']}% | WF Dir Acc: {wf['directional_accuracy']}% | AUC: {wf['rise_vs_fall_auc']}"
        )
    print("-" * 70)
    print(syn.get("report_markdown", ""))
    print("=" * 70)


def cmd_portfolio(args):
    """Analyze broker portfolio holdings or fallback symbol list."""
    from stock_ai.ai_agent import StockAnalystAgent

    fallback = [s.strip() for s in args.symbols.split(",") if s.strip()] if args.symbols else None
    agent = StockAnalystAgent()
    res = agent.tool_analyze_portfolio(
        broker_name=args.broker,
        fallback_symbols=fallback,
        horizon_days=args.horizon,
    )
    syn = agent.synthesize_report(res, preferred_backend=args.backend)
    print("=" * 70)
    print(f"PORTFOLIO ANALYZER (Source: {res['source']} | Horizon: {res['horizon_days']}d)")
    print("=" * 70)
    print(syn.get("report_markdown", ""))


def cmd_screen(args):
    """Screen NSE universe for top rising or falling stock candidates."""
    from stock_ai.ai_agent import StockAnalystAgent
    from config.stock_ai_settings import stock_ai_settings

    universe = [s.strip() for s in args.symbols.split(",") if s.strip()] if args.symbols else stock_ai_settings.SCREENER_UNIVERSE[:10]
    agent = StockAnalystAgent()
    res = agent.tool_screen_opportunities(
        universe=universe,
        horizon_days=args.horizon,
        bias=args.bias,
        min_prob_pct=args.min_prob,
        min_wf_accuracy_pct=args.min_acc,
        top_n=args.top,
    )
    syn = agent.synthesize_report(res, preferred_backend=args.backend)
    print("=" * 70)
    print(f"NSE SCREENER ({args.bias} | {args.horizon}d | Backend: {syn.get('backend_used')})")
    print("=" * 70)
    print(syn.get("report_markdown", ""))


def cmd_serve(args):
    """Launch Streamlit Dashboard."""
    import subprocess
    app_path = root_dir / "web" / "app.py"
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(app_path)])


def main():
    parser = argparse.ArgumentParser(description="Quantitative Trading Risk Pilot & Stock AI CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_seed = subparsers.add_parser("seed", help="Seed database with historical data")
    p_seed.add_argument("--days", type=int, default=180, help="Days of history to generate")
    p_seed.set_defaults(func=cmd_seed)

    p_audit = subparsers.add_parser("audit", help="Run live 4-pillar audit")
    p_audit.add_argument("--action", type=str, default="SHORT", choices=["LONG", "SHORT", "BUY", "SELL"])
    p_audit.set_defaults(func=cmd_audit)

    p_bkt = subparsers.add_parser("backtest", help="Run strategy backtest")
    p_bkt.add_argument("--strategy", type=str, default="dmi", choices=["dmi", "pivot", "vol"])
    p_bkt.set_defaults(func=cmd_backtest)

    p_pred = subparsers.add_parser("predict", help="Predict stock rise/fall probabilities with ML + AI")
    p_pred.add_argument("--symbol", type=str, required=True, help="NSE/BSE symbol e.g. RELIANCE, TCS")
    p_pred.add_argument("--horizons", type=str, default="5,10,20", help="Comma-separated horizons in days")
    p_pred.add_argument("--capital", type=float, default=100000.0, help="Equity capital budget in INR")
    p_pred.add_argument("--backend", type=str, default="auto", choices=["auto", "gemini", "ollama", "deterministic"])
    p_pred.set_defaults(func=cmd_predict)

    p_port = subparsers.add_parser("portfolio", help="Analyze demat portfolio or fallback tickers")
    p_port.add_argument("--broker", type=str, default=None, choices=["ZERODHA", "UPSTOX", "SAHI"])
    p_port.add_argument("--symbols", type=str, default="RELIANCE,TCS,HDFCBANK", help="Fallback comma-separated symbols")
    p_port.add_argument("--horizon", type=int, default=10, choices=[5, 10, 20])
    p_port.add_argument("--backend", type=str, default="auto", choices=["auto", "gemini", "ollama", "deterministic"])
    p_port.set_defaults(func=cmd_portfolio)

    p_scr = subparsers.add_parser("screen", help="Screen NSE watchlist for rise/fall opportunities")
    p_scr.add_argument("--symbols", type=str, default="", help="Optional comma-separated universe")
    p_scr.add_argument("--horizon", type=int, default=10, choices=[5, 10, 20])
    p_scr.add_argument("--bias", type=str, default="RISE", choices=["RISE", "FALL"])
    p_scr.add_argument("--min-prob", type=float, default=40.0)
    p_scr.add_argument("--min-acc", type=float, default=50.0)
    p_scr.add_argument("--top", type=int, default=5)
    p_scr.add_argument("--backend", type=str, default="auto", choices=["auto", "gemini", "ollama", "deterministic"])
    p_scr.set_defaults(func=cmd_screen)

    p_serve = subparsers.add_parser("serve", help="Launch Streamlit dashboard")
    p_serve.set_defaults(func=cmd_serve)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

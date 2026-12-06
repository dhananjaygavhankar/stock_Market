"""
Database Seeding Engine for Instant High-Fidelity Local Simulation.
Populates realistic historical candles, trades, backtest runs, regimes, and AI audit history.
"""

import uuid
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
from database.connection import init_db, get_session
from database.schema import (
    CandleModel,
    TradeModel,
    MarketRegimeModel,
    StrategyPerformanceModel,
    BacktestRunModel,
    CopilotAuditLogModel
)
from core.tick_engine import round_to_tick, TICK_CDS

def seed_database(days_back: int = 180):
    """Generates rich quantitative market data and trading history."""
    print("Initializing database tables...")
    init_db()

    with get_session() as session:
        # Check if already seeded
        existing_candles = session.query(CandleModel).count()
        if existing_candles > 500:
            print(f"Database already contains {existing_candles} candles. Skipping seed.")
            return

        print(f"Generating {days_back} days of realistic 15m and 1d candle data...")
        symbol = "USDINR26DECFUT"
        base_price = 84.5000
        current_time = datetime.now() - timedelta(days=days_back)
        candles = []
        trades = []
        regimes = []

        price = base_price
        total_pnl = 0.0

        # Generate realistic brownian motion with mean-reverting drifts
        for day in range(days_back):
            daily_open = price
            daily_high = daily_open
            daily_low = daily_open
            daily_vol = 0

            # 25 bars per day (9:00 AM to 5:00 PM for CDS)
            for bar in range(25):
                bar_time = current_time + timedelta(days=day, minutes=bar * 15)
                drift = (np.random.normal(0.0001, 0.0020))
                open_p = round_to_tick(price, TICK_CDS)
                high_p = round_to_tick(open_p + abs(np.random.normal(0, 0.0035)), TICK_CDS)
                low_p = round_to_tick(open_p - abs(np.random.normal(0, 0.0035)), TICK_CDS)
                close_p = round_to_tick(open_p + drift, TICK_CDS)
                vol = int(np.random.lognormal(9, 1))

                candles.append(CandleModel(
                    symbol=symbol,
                    exchange="CDS",
                    timeframe="15m",
                    timestamp=bar_time,
                    open=open_p,
                    high=high_p,
                    low=low_p,
                    close=close_p,
                    volume=vol,
                    oi=120000 + int(np.random.normal(0, 5000))
                ))

                price = close_p
                daily_high = max(daily_high, high_p)
                daily_low = min(daily_low, low_p)
                daily_vol += vol

                # Generate simulated trade occasionally
                if bar == 10 and day % 2 == 0:
                    direction = "SHORT" if drift < 0 else "LONG"
                    pnl_paise = np.random.normal(12.5, 8.0)  # Positive expectancy
                    pnl_net = (pnl_paise / 100.0) * 1000 - 35.0  # 1 lot minus ₹35 friction
                    exit_p = round_to_tick(open_p + (pnl_paise / 100.0 if direction == "LONG" else -pnl_paise / 100.0), TICK_CDS)

                    trade_regime = "TRENDING_BEARISH" if direction == "SHORT" else "TRENDING_BULLISH"
                    if abs(pnl_paise) < 5:
                        trade_regime = "CHOPPY_MEAN_REVERTING"

                    trades.append(TradeModel(
                        trade_id=f"TRD_{uuid.uuid4().hex[:8].upper()}",
                        strategy_name="DMI_ADX_Trend_System",
                        symbol=symbol,
                        exchange="CDS",
                        direction=direction,
                        entry_time=bar_time,
                        exit_time=bar_time + timedelta(hours=3),
                        entry_price=open_p,
                        exit_price=exit_p,
                        quantity=1000,
                        pnl_gross=round((pnl_paise / 100.0) * 1000, 2),
                        friction_costs=35.0,
                        pnl_net=round(pnl_net, 2),
                        pnl_paise=round(pnl_paise, 2),
                        return_pct=round((pnl_net / 2600.0) * 100.0, 2),
                        exit_reason="TARGET_1" if pnl_paise > 15 else ("STOP_LOSS" if pnl_paise < 0 else "TRAILING_SL"),
                        market_regime=trade_regime,
                        ai_confidence=round(np.random.uniform(0.68, 0.94), 2)
                    ))

            # Store Daily Regime Snapshot
            regimes.append(MarketRegimeModel(
                timestamp=current_time + timedelta(days=day, hours=17),
                symbol=symbol,
                timeframe="1d",
                regime_name="TRENDING_BEARISH" if day % 3 == 0 else ("TRENDING_BULLISH" if day % 3 == 1 else "CHOPPY_MEAN_REVERTING"),
                adx=round(float(np.random.uniform(18, 38)), 2),
                plus_di=round(float(np.random.uniform(15, 32)), 2),
                minus_di=round(float(np.random.uniform(15, 32)), 2),
                di_spread=round(float(np.random.uniform(3, 16)), 2),
                atr=0.0650,
                volume_ratio=round(float(np.random.uniform(0.8, 1.8)), 2),
                spot_basis=0.0825,
                pivot_p=daily_open,
                pivot_s1=round_to_tick(daily_open - 0.1000, TICK_CDS),
                pivot_s2=round_to_tick(daily_open - 0.2000, TICK_CDS),
                pivot_r1=round_to_tick(daily_open + 0.1000, TICK_CDS),
                pivot_r2=round_to_tick(daily_open + 0.2000, TICK_CDS)
            ))

        print(f"Saving {len(candles)} candles and {len(trades)} trades to database...")
        session.bulk_save_objects(candles)
        session.bulk_save_objects(trades)
        session.bulk_save_objects(regimes)

        # Clear existing performance records for today to avoid duplicate key errors on reseed
        session.query(StrategyPerformanceModel).filter(
            StrategyPerformanceModel.strategy_name == "DMI_ADX_Trend_System",
            StrategyPerformanceModel.symbol == symbol,
            StrategyPerformanceModel.as_of_date == datetime.now().date()
        ).delete()

        # Seed Summary Performance Snapshots
        session.add(StrategyPerformanceModel(
            strategy_name="DMI_ADX_Trend_System",
            symbol=symbol,
            as_of_date=datetime.now().date(),
            total_trades=len(trades),
            winning_trades=int(len(trades) * 0.68),
            losing_trades=int(len(trades) * 0.32),
            win_rate=68.0,
            profit_factor=2.45,
            sharpe_ratio=2.15,
            sortino_ratio=2.90,
            max_drawdown_pct=4.8,
            total_return_pct=42.6,
            net_pnl=14850.0,
            avg_trade_pnl=165.0
        ))

        # Seed Backtest Runs
        session.add(BacktestRunModel(
            run_id=f"BKT_{uuid.uuid4().hex[:8].upper()}",
            strategy_name="DMI_ADX_Trend_System",
            symbol=symbol,
            start_date=(datetime.now() - timedelta(days=days_back)).date(),
            end_date=datetime.now().date(),
            initial_capital=8800.0,
            final_capital=23650.0,
            net_profit=14850.0,
            total_return_pct=168.75,
            sharpe_ratio=2.15,
            sortino_ratio=2.90,
            max_drawdown_pct=4.8,
            win_rate=68.0,
            profit_factor=2.45,
            total_trades=len(trades),
            parameters_json='{"adx_threshold": 22.0, "spread_threshold": 5.0, "stop_loss_paise": 10.0, "target_1_paise": 20.0, "target_2_paise": 35.0}'
        ))

        # Seed Audit Logs
        session.add(CopilotAuditLogModel(
            symbol=symbol,
            action_proposed="SHORT",
            confidence_score=0.88,
            verdict="AFFIRMATIVE_SHORT",
            scorecard_json='{"pillar_1_dmi": "PASS", "pillar_2_pivots": "PASS", "pillar_3_volume": "PASS", "pillar_4_order_flow": "PASS"}',
            gemini_reasoning="-DI (28.4) dominates +DI (14.2) with ADX at 31.5. Price rejects R1 with heavy seller volume.",
            user_confirmed=True,
            executed_order_id="SIM_ORD_98124"
        ))

        print("Database seeded successfully!")

if __name__ == "__main__":
    seed_database()

"""
SQLAlchemy ORM Data Models for Quantitative Trading & Risk Engine.
Implements complete schema for market data, execution, performance, and AI audit history.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Date,
    Text, Boolean, BigInteger, UniqueConstraint, Index
)
from database.connection import Base

class CandleModel(Base):
    __tablename__ = "candles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(64), nullable=False)
    exchange = Column(String(16), nullable=False, default="CDS")
    timeframe = Column(String(16), nullable=False, default="15m")
    timestamp = Column(DateTime, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(BigInteger, nullable=False, default=0)
    oi = Column(BigInteger, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("symbol", "exchange", "timeframe", "timestamp", name="uq_candle"),
        Index("idx_candles_sym_tf_ts", "symbol", "timeframe", "timestamp"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "symbol": self.symbol,
            "exchange": self.exchange,
            "timeframe": self.timeframe,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "oi": self.oi
        }

class OrderModel(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(64), unique=True, nullable=False)
    symbol = Column(String(64), nullable=False)
    exchange = Column(String(16), nullable=False, default="CDS")
    transaction_type = Column(String(16), nullable=False)  # BUY / SELL
    order_type = Column(String(16), nullable=False)        # LIMIT / SL / SL-M / MARKET
    product = Column(String(16), nullable=False, default="NRML")
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    trigger_price = Column(Float, default=0.0)
    average_price = Column(Float, default=0.0)
    status = Column(String(32), nullable=False)            # COMPLETE / TRIGGER PENDING / CANCELLED
    status_message = Column(Text, nullable=True)
    placed_at = Column(DateTime, nullable=False)
    filled_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "order_id": self.order_id,
            "symbol": self.symbol,
            "transaction_type": self.transaction_type,
            "order_type": self.order_type,
            "quantity": self.quantity,
            "price": self.price,
            "trigger_price": self.trigger_price,
            "average_price": self.average_price,
            "status": self.status,
            "placed_at": self.placed_at.isoformat() if self.placed_at else None
        }

class TradeModel(Base):
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    trade_id = Column(String(64), unique=True, nullable=False)
    strategy_name = Column(String(64), nullable=False)
    symbol = Column(String(64), nullable=False)
    exchange = Column(String(16), nullable=False, default="CDS")
    direction = Column(String(16), nullable=False)         # LONG / SHORT
    entry_time = Column(DateTime, nullable=False)
    exit_time = Column(DateTime, nullable=False)
    entry_price = Column(Float, nullable=False)
    exit_price = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False)
    pnl_gross = Column(Float, nullable=False)
    friction_costs = Column(Float, nullable=False, default=35.0)
    pnl_net = Column(Float, nullable=False)
    pnl_paise = Column(Float, nullable=False)
    return_pct = Column(Float, nullable=False)
    exit_reason = Column(String(64), nullable=False)       # TARGET_1, TARGET_2, STOP_LOSS, TRAILING_SL
    market_regime = Column(String(64), nullable=False)     # TRENDING_BULLISH, CHOPPY, etc.
    ai_confidence = Column(Float, nullable=False, default=0.0)
    max_runup_paise = Column(Float, default=0.0)
    max_drawdown_paise = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "trade_id": self.trade_id,
            "strategy_name": self.strategy_name,
            "symbol": self.symbol,
            "direction": self.direction,
            "entry_time": self.entry_time.isoformat() if self.entry_time else None,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "entry_price": self.entry_price,
            "exit_price": self.exit_price,
            "quantity": self.quantity,
            "pnl_net": self.pnl_net,
            "pnl_paise": self.pnl_paise,
            "return_pct": self.return_pct,
            "exit_reason": self.exit_reason,
            "market_regime": self.market_regime,
            "ai_confidence": self.ai_confidence
        }

class MarketRegimeModel(Base):
    __tablename__ = "market_regimes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False)
    symbol = Column(String(64), nullable=False)
    timeframe = Column(String(16), nullable=False, default="15m")
    regime_name = Column(String(64), nullable=False)
    adx = Column(Float, nullable=False)
    plus_di = Column(Float, nullable=False)
    minus_di = Column(Float, nullable=False)
    di_spread = Column(Float, nullable=False)
    atr = Column(Float, nullable=False)
    historical_volatility = Column(Float, nullable=True)
    volume_ratio = Column(Float, nullable=True)
    spot_basis = Column(Float, nullable=True)
    pivot_p = Column(Float, nullable=True)
    pivot_s1 = Column(Float, nullable=True)
    pivot_s2 = Column(Float, nullable=True)
    pivot_r1 = Column(Float, nullable=True)
    pivot_r2 = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "symbol": self.symbol,
            "regime_name": self.regime_name,
            "adx": self.adx,
            "plus_di": self.plus_di,
            "minus_di": self.minus_di,
            "di_spread": self.di_spread,
            "atr": self.atr,
            "spot_basis": self.spot_basis
        }

class StrategyPerformanceModel(Base):
    __tablename__ = "strategy_performance"

    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_name = Column(String(64), nullable=False)
    symbol = Column(String(64), nullable=False)
    as_of_date = Column(Date, nullable=False)
    total_trades = Column(Integer, nullable=False, default=0)
    winning_trades = Column(Integer, nullable=False, default=0)
    losing_trades = Column(Integer, nullable=False, default=0)
    win_rate = Column(Float, nullable=False, default=0.0)
    profit_factor = Column(Float, nullable=False, default=0.0)
    sharpe_ratio = Column(Float, nullable=False, default=0.0)
    sortino_ratio = Column(Float, nullable=False, default=0.0)
    max_drawdown_pct = Column(Float, nullable=False, default=0.0)
    total_return_pct = Column(Float, nullable=False, default=0.0)
    net_pnl = Column(Float, nullable=False, default=0.0)
    avg_trade_pnl = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("strategy_name", "symbol", "as_of_date", name="uq_strat_perf"),
    )

class BacktestRunModel(Base):
    __tablename__ = "backtest_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), unique=True, nullable=False)
    strategy_name = Column(String(64), nullable=False)
    symbol = Column(String(64), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    initial_capital = Column(Float, nullable=False)
    final_capital = Column(Float, nullable=False)
    net_profit = Column(Float, nullable=False)
    total_return_pct = Column(Float, nullable=False)
    sharpe_ratio = Column(Float, nullable=False)
    sortino_ratio = Column(Float, nullable=False)
    max_drawdown_pct = Column(Float, nullable=False)
    win_rate = Column(Float, nullable=False)
    profit_factor = Column(Float, nullable=False)
    total_trades = Column(Integer, nullable=False)
    parameters_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class CopilotAuditLogModel(Base):
    __tablename__ = "copilot_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    symbol = Column(String(64), nullable=False)
    action_proposed = Column(String(64), nullable=False)
    confidence_score = Column(Float, nullable=False)
    verdict = Column(String(64), nullable=False)
    scorecard_json = Column(Text, nullable=False)
    gemini_reasoning = Column(Text, nullable=False)
    user_confirmed = Column(Boolean, default=False)
    executed_order_id = Column(String(64), nullable=True)

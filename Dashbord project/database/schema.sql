-- ==============================================================================
-- QUANTITATIVE RISK & TRADING ENGINE DATABASE SCHEMA
-- Compatible with PostgreSQL 13+ and SQLite 3.30+
-- ==============================================================================

-- 1. Historical & Live OHLCV Candles
CREATE TABLE IF NOT EXISTS candles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol VARCHAR(64) NOT NULL,
    exchange VARCHAR(16) NOT NULL DEFAULT 'CDS',
    timeframe VARCHAR(16) NOT NULL DEFAULT '15m',
    timestamp TIMESTAMP NOT NULL,
    open NUMERIC(14, 4) NOT NULL,
    high NUMERIC(14, 4) NOT NULL,
    low NUMERIC(14, 4) NOT NULL,
    close NUMERIC(14, 4) NOT NULL,
    volume BIGINT NOT NULL DEFAULT 0,
    oi BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_candle UNIQUE (symbol, exchange, timeframe, timestamp)
);

CREATE INDEX IF NOT EXISTS idx_candles_symbol_tf_ts ON candles (symbol, timeframe, timestamp);

-- 2. Orders Ledger (Live & Backtest Fills)
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id VARCHAR(64) NOT NULL UNIQUE,
    symbol VARCHAR(64) NOT NULL,
    exchange VARCHAR(16) NOT NULL DEFAULT 'CDS',
    transaction_type VARCHAR(16) NOT NULL, -- 'BUY' or 'SELL'
    order_type VARCHAR(16) NOT NULL,        -- 'LIMIT', 'SL', 'SL-M', 'MARKET'
    product VARCHAR(16) NOT NULL DEFAULT 'NRML',
    quantity INTEGER NOT NULL,
    price NUMERIC(14, 4) NOT NULL,
    trigger_price NUMERIC(14, 4) DEFAULT 0.0,
    average_price NUMERIC(14, 4) DEFAULT 0.0,
    status VARCHAR(32) NOT NULL,            -- 'COMPLETE', 'TRIGGER PENDING', 'CANCELLED', 'REJECTED'
    status_message TEXT,
    placed_at TIMESTAMP NOT NULL,
    filled_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status);
CREATE INDEX IF NOT EXISTS idx_orders_placed_at ON orders (placed_at);

-- 3. Completed Trades & Risk Performance Ledger
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id VARCHAR(64) NOT NULL UNIQUE,
    strategy_name VARCHAR(64) NOT NULL,
    symbol VARCHAR(64) NOT NULL,
    exchange VARCHAR(16) NOT NULL DEFAULT 'CDS',
    direction VARCHAR(16) NOT NULL,         -- 'LONG' or 'SHORT'
    entry_time TIMESTAMP NOT NULL,
    exit_time TIMESTAMP NOT NULL,
    entry_price NUMERIC(14, 4) NOT NULL,
    exit_price NUMERIC(14, 4) NOT NULL,
    quantity INTEGER NOT NULL,
    pnl_gross NUMERIC(14, 2) NOT NULL,
    friction_costs NUMERIC(14, 2) NOT NULL DEFAULT 35.0,
    pnl_net NUMERIC(14, 2) NOT NULL,
    pnl_paise NUMERIC(10, 4) NOT NULL,
    return_pct NUMERIC(10, 4) NOT NULL,
    exit_reason VARCHAR(64) NOT NULL,       -- 'TARGET_1', 'TARGET_2', 'STOP_LOSS', 'TRAILING_SL', 'MANUAL'
    market_regime VARCHAR(64) NOT NULL,     -- 'TRENDING_BULLISH', 'TRENDING_BEARISH', 'CHOPPY', etc.
    ai_confidence NUMERIC(6, 4) NOT NULL DEFAULT 0.0,
    max_runup_paise NUMERIC(10, 4) DEFAULT 0.0,
    max_drawdown_paise NUMERIC(10, 4) DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_trades_strategy ON trades (strategy_name);
CREATE INDEX IF NOT EXISTS idx_trades_entry_time ON trades (entry_time);
CREATE INDEX IF NOT EXISTS idx_trades_market_regime ON trades (market_regime);

-- 4. Market Regime Classifications History
CREATE TABLE IF NOT EXISTS market_regimes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TIMESTAMP NOT NULL,
    symbol VARCHAR(64) NOT NULL,
    timeframe VARCHAR(16) NOT NULL DEFAULT '15m',
    regime_name VARCHAR(64) NOT NULL,
    adx NUMERIC(10, 4) NOT NULL,
    plus_di NUMERIC(10, 4) NOT NULL,
    minus_di NUMERIC(10, 4) NOT NULL,
    di_spread NUMERIC(10, 4) NOT NULL,
    atr NUMERIC(10, 4) NOT NULL,
    historical_volatility NUMERIC(10, 4),
    volume_ratio NUMERIC(10, 4),
    spot_basis NUMERIC(10, 4),
    pivot_p NUMERIC(14, 4),
    pivot_s1 NUMERIC(14, 4),
    pivot_s2 NUMERIC(14, 4),
    pivot_r1 NUMERIC(14, 4),
    pivot_r2 NUMERIC(14, 4),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_regimes_ts_symbol ON market_regimes (timestamp, symbol);

-- 5. Strategy Summary Performance Snapshots
CREATE TABLE IF NOT EXISTS strategy_performance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy_name VARCHAR(64) NOT NULL,
    symbol VARCHAR(64) NOT NULL,
    as_of_date DATE NOT NULL,
    total_trades INTEGER NOT NULL DEFAULT 0,
    winning_trades INTEGER NOT NULL DEFAULT 0,
    losing_trades INTEGER NOT NULL DEFAULT 0,
    win_rate NUMERIC(8, 4) NOT NULL DEFAULT 0.0,
    profit_factor NUMERIC(8, 4) NOT NULL DEFAULT 0.0,
    sharpe_ratio NUMERIC(8, 4) NOT NULL DEFAULT 0.0,
    sortino_ratio NUMERIC(8, 4) NOT NULL DEFAULT 0.0,
    max_drawdown_pct NUMERIC(8, 4) NOT NULL DEFAULT 0.0,
    total_return_pct NUMERIC(8, 4) NOT NULL DEFAULT 0.0,
    net_pnl NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    avg_trade_pnl NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_strat_perf UNIQUE (strategy_name, symbol, as_of_date)
);

-- 6. Backtest Runs & Parameter Logs
CREATE TABLE IF NOT EXISTS backtest_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id VARCHAR(64) NOT NULL UNIQUE,
    strategy_name VARCHAR(64) NOT NULL,
    symbol VARCHAR(64) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    initial_capital NUMERIC(14, 2) NOT NULL,
    final_capital NUMERIC(14, 2) NOT NULL,
    net_profit NUMERIC(14, 2) NOT NULL,
    total_return_pct NUMERIC(10, 4) NOT NULL,
    sharpe_ratio NUMERIC(8, 4) NOT NULL,
    sortino_ratio NUMERIC(8, 4) NOT NULL,
    max_drawdown_pct NUMERIC(8, 4) NOT NULL,
    win_rate NUMERIC(8, 4) NOT NULL,
    profit_factor NUMERIC(8, 4) NOT NULL,
    total_trades INTEGER NOT NULL,
    parameters_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 7. Google Gemini AI Co-Pilot Audit Logs
CREATE TABLE IF NOT EXISTS copilot_audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    symbol VARCHAR(64) NOT NULL,
    action_proposed VARCHAR(64) NOT NULL,
    confidence_score NUMERIC(6, 4) NOT NULL,
    verdict VARCHAR(64) NOT NULL,
    scorecard_json TEXT NOT NULL,
    gemini_reasoning TEXT NOT NULL,
    user_confirmed BOOLEAN DEFAULT FALSE,
    executed_order_id VARCHAR(64)
);

"""
Python Quantitative Analytics Engine for USDINR Trading Intelligence System (V4.0).
Modular, deterministic, timezone-aware (Asia/Kolkata), institutional-grade analytical library.
"""

try:
    from .data_validation import DataValidator
    from .candle_builder import CandleBuilder
    from .market_data import MarketDataStore
    from .indicators import calculate_all_indicators, IndicatorEngine
    from .pivots import PivotEngine
    from .avwap import AVWAPEngine
    from .market_regime import MarketRegimeEngine, MarketRegime
    from .strategy_engine import StrategyEngine, evaluate_strategy, evaluate_all_strategies
    from .risk_engine import RiskEngine
    from .backtester import Backtester, WalkForwardValidator
    from .observer import ObserverEngine, SetupStatus, AlertLevel
    from .trade_journal import TradeJournal
except ImportError:
    from data_validation import DataValidator
    from candle_builder import CandleBuilder
    from market_data import MarketDataStore
    from indicators import calculate_all_indicators, IndicatorEngine
    from pivots import PivotEngine
    from avwap import AVWAPEngine
    from market_regime import MarketRegimeEngine, MarketRegime
    from strategy_engine import StrategyEngine, evaluate_strategy, evaluate_all_strategies
    from risk_engine import RiskEngine
    from backtester import Backtester, WalkForwardValidator
    from observer import ObserverEngine, SetupStatus, AlertLevel
    from trade_journal import TradeJournal

__all__ = [
    "DataValidator",
    "CandleBuilder",
    "MarketDataStore",
    "calculate_all_indicators",
    "IndicatorEngine",
    "PivotEngine",
    "AVWAPEngine",
    "MarketRegimeEngine",
    "MarketRegime",
    "StrategyEngine",
    "evaluate_strategy",
    "evaluate_all_strategies",
    "RiskEngine",
    "Backtester",
    "WalkForwardValidator",
    "ObserverEngine",
    "SetupStatus",
    "AlertLevel",
    "TradeJournal",
]

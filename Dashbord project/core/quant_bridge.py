"""
Bridge module connecting `Dashbord project` to the modular `Python logic/` analytics engine
so indicators, pivots, AVWAP, market regimes, equity sizing, and walk-forward validation are shared without duplication.
"""

import sys
from pathlib import Path

_repo_root = Path(__file__).resolve().parent.parent.parent
_python_logic_dir = _repo_root / "Python logic"
if _python_logic_dir.exists() and str(_python_logic_dir) not in sys.path:
    sys.path.insert(0, str(_python_logic_dir))

from data_validation import DataValidator, DataValidationError, IST_TZ  # noqa: E402
from candle_builder import CandleBuilder  # noqa: E402
from market_data import MarketDataStore  # noqa: E402
from indicators import IndicatorEngine, calculate_all_indicators  # noqa: E402
from pivots import PivotEngine  # noqa: E402
from avwap import AVWAPEngine  # noqa: E402
from market_regime import MarketRegimeEngine, MarketRegime  # noqa: E402
from strategy_engine import StrategyEngine, evaluate_strategy, evaluate_all_strategies  # noqa: E402
from risk_engine import RiskEngine, ContractSpecs, EquityRiskEngine, EquitySpecs  # noqa: E402
from backtester import Backtester, WalkForwardValidator  # noqa: E402
from observer import ObserverEngine, SetupStatus, AlertLevel  # noqa: E402
from trade_journal import TradeJournal  # noqa: E402

__all__ = [
    "DataValidator",
    "DataValidationError",
    "IST_TZ",
    "CandleBuilder",
    "MarketDataStore",
    "IndicatorEngine",
    "calculate_all_indicators",
    "PivotEngine",
    "AVWAPEngine",
    "MarketRegimeEngine",
    "MarketRegime",
    "StrategyEngine",
    "evaluate_strategy",
    "evaluate_all_strategies",
    "RiskEngine",
    "ContractSpecs",
    "EquityRiskEngine",
    "EquitySpecs",
    "Backtester",
    "WalkForwardValidator",
    "ObserverEngine",
    "SetupStatus",
    "AlertLevel",
    "TradeJournal",
]

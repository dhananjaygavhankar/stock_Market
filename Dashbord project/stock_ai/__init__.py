"""
Stock AI Prediction & Analysis Package.
Combines multi-source NSE/BSE stock data, zero-lookahead feature engineering,
walk-forward ML rise/fall probability forecasting, and Gemini/Ollama tool-calling analysis.
"""

from stock_ai.data_provider import StockDataProvider
from stock_ai.feature_engine import StockFeatureEngine
from stock_ai.ml_predictor import StockMLPredictor
from stock_ai.ai_agent import StockAnalystAgent

__all__ = [
    "StockDataProvider",
    "StockFeatureEngine",
    "StockMLPredictor",
    "StockAnalystAgent",
]

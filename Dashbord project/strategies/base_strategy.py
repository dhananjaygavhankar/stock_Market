"""
Base Strategy Interface for Quantitative Strategy Development.
All custom strategies implement generate_signals() and provide standardized metadata.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List
import pandas as pd

class BaseStrategy(ABC):
    """Abstract Base Class for quantitative trading strategies."""

    def __init__(self, name: str, params: Dict[str, Any] = None):
        self.name = name
        self.params = params or {}

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Processes historical OHLCV DataFrame and generates signal column:
        1: Long Entry, -1: Short Entry, 0: Neutral / Hold.
        """
        pass

    def get_parameters(self) -> Dict[str, Any]:
        """Returns strategy parameters dictionary."""
        return self.params

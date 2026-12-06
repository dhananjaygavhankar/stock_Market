"""
Volatility Breakout & Squeeze Expansion Strategy.
Captures explosive directional thrusts following low-volatility Bollinger Band compressions.
"""

import numpy as np
import pandas as pd
from strategies.base_strategy import BaseStrategy
from core.indicators import calculate_bollinger_bands, calculate_atr

class VolatilityBreakoutStrategy(BaseStrategy):
    """
    Volatility Squeeze & Breakout Strategy:
    Enters when price breaks out of compressed Bollinger Bands on high relative volume.
    """

    def __init__(self, bb_length: int = 20, bb_std: float = 2.0, vol_mult: float = 1.3):
        params = {
            "bb_length": bb_length,
            "bb_std": bb_std,
            "vol_mult": vol_mult,
            "stop_loss_paise": 12.0,
            "target_paise": 30.0
        }
        super().__init__("Volatility_Breakout_System", params)

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        data = calculate_bollinger_bands(df, length=self.params["bb_length"], std_dev=self.params["bb_std"])
        data["vma20"] = data["volume"].rolling(window=20).mean()
        high_vol = data["volume"] >= (self.params["vol_mult"] * data["vma20"])

        # Long breakout: close breaks above upper band with volume surge
        long_cond = (data["close"] > data["bb_upper"]) & high_vol
        # Short breakout: close breaks below lower band with volume surge
        short_cond = (data["close"] < data["bb_lower"]) & high_vol

        data["signal"] = 0
        data.loc[long_cond, "signal"] = 1
        data.loc[short_cond, "signal"] = -1

        prev_signal = data["signal"].shift(1).fillna(0)
        data["entry_signal"] = np.where(
            (data["signal"] != 0) & (data["signal"] != prev_signal),
            data["signal"],
            0
        )

        return data

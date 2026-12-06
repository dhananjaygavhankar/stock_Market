"""
Double-Confirmation 15m DMI & ADX Trend Strategy.
Exploits institutional directional momentum with strict spread and ADX trend filters.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd
from strategies.base_strategy import BaseStrategy
from core.indicators import calculate_dmi_adx, calculate_vwap

class DMITrendStrategy(BaseStrategy):
    """
    Directional Movement Trend Following Strategy:
    Long: +DI > -DI, Spread >= 5.0, ADX >= 22.0, Close >= VWAP
    Short: -DI > +DI, Spread >= 5.0, ADX >= 22.0, Close <= VWAP
    """

    def __init__(self, adx_threshold: float = 22.0, spread_threshold: float = 5.0, period: int = 14):
        params = {
            "adx_threshold": adx_threshold,
            "spread_threshold": spread_threshold,
            "period": period,
            "stop_loss_paise": 10.0,
            "target_1_paise": 20.0,
            "target_2_paise": 35.0
        }
        super().__init__("DMI_ADX_Trend_System", params)

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        data = calculate_dmi_adx(df, period=self.params["period"])
        vwap = calculate_vwap(data)
        data["vwap"] = vwap

        adx_thresh = self.params["adx_threshold"]
        spread_thresh = self.params["spread_threshold"]

        long_cond = (
            (data["plus_di"] > data["minus_di"]) &
            (data["di_spread"] >= spread_thresh) &
            (data["adx"] >= adx_thresh) &
            (data["close"] >= data["vwap"])
        )

        short_cond = (
            (data["minus_di"] > data["plus_di"]) &
            (data["di_spread"] >= spread_thresh) &
            (data["adx"] >= adx_thresh) &
            (data["close"] <= data["vwap"])
        )

        data["signal"] = 0
        data.loc[long_cond, "signal"] = 1
        data.loc[short_cond, "signal"] = -1

        # Emit entry_signal on fresh condition onset (avoid latching across exits)
        prev_signal = data["signal"].shift(1).fillna(0)
        data["entry_signal"] = np.where(
            (data["signal"] != 0) & (data["signal"] != prev_signal),
            data["signal"],
            0
        )

        return data

"""
Classical Pivot Point Mean-Reversion Strategy.
Executes counter-trend structural reversals at S2/S3 and R2/R3 in low-ADX range regimes.
"""

import numpy as np
import pandas as pd
from strategies.base_strategy import BaseStrategy
from core.indicators import calculate_dmi_adx

class PivotReversalStrategy(BaseStrategy):
    """
    Pivot Point Reversal System:
    Operates strictly when ADX < 20 (Choppy / Rangebound).
    Fades deviations at S2/S3 (Buy) and R2/R3 (Sell), targeting mean reversion to Pivot P.
    """

    def __init__(self, adx_ceiling: float = 20.0):
        params = {
            "adx_ceiling": adx_ceiling,
            "stop_loss_paise": 10.0,
            "target_paise": 18.0
        }
        super().__init__("Pivot_Mean_Reversion", params)

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        data = calculate_dmi_adx(df)
        data["signal"] = 0

        # Calculate strictly prior-window pivots (shifted by 1 bar to avoid lookahead leakage)
        h = data["high"].shift(1).rolling(window=20).max()
        l = data["low"].shift(1).rolling(window=20).min()
        c = data["close"].shift(1)
        p = (h + l + c) / 3.0
        s1 = (2.0 * p) - h
        s2 = p - (h - l)
        r1 = (2.0 * p) - l
        r2 = p + (h - l)

        data["pivot_p"] = p
        data["pivot_s1"] = s1
        data["pivot_s2"] = s2
        data["pivot_r1"] = r1
        data["pivot_r2"] = r2

        choppy_regime = data["adx"] < self.params["adx_ceiling"]

        # Long when price dips to/below S2 and bounces back
        long_cond = choppy_regime & (data["low"] <= data["pivot_s2"]) & (data["close"] > data["pivot_s2"])
        # Short when price spikes to/above R2 and rejects
        short_cond = choppy_regime & (data["high"] >= data["pivot_r2"]) & (data["close"] < data["pivot_r2"])

        data.loc[long_cond, "signal"] = 1
        data.loc[short_cond, "signal"] = -1

        data["entry_signal"] = data["signal"]
        return data

"""
Causal (Zero-Lookahead) Stock Feature Engineering & Volatility-Scaled Target Labeling.
Reuses `Python logic/indicators.py` and `Python logic/pivots.py` via `core.quant_bridge`.
"""

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd

from core.quant_bridge import calculate_all_indicators, PivotEngine


FEATURE_COLUMNS: List[str] = [
    "ret_1d", "ret_3d", "ret_5d", "ret_10d", "ret_20d", "ret_60d",
    "rs_5d", "rs_20d", "rs_60d",
    "nifty_ret_5d", "nifty_ret_20d", "nifty_above_ema50",
    "dist_ema20_pct", "dist_ema50_pct", "dist_ema200_pct",
    "ema20_50_spread_pct", "ema50_200_spread_pct",
    "adx", "plus_di", "minus_di", "di_spread_signed", "adx_slope",
    "rsi_14", "rsi_slope_3d", "macd_hist_pct",
    "atr_pct", "hv_20", "hv_percentile",
    "bb_width_pct", "bb_pos",
    "dist_52w_high_pct", "dist_52w_low_pct",
    "rvol", "vol_ratio_5_20", "up_down_vol_ratio_10d",
    "candle_body_pct", "upper_wick_pct", "lower_wick_pct",
    "india_vix", "vix_chg_5d",
]


class StockFeatureEngine:
    """Builds point-in-time daily equity features and horizon-specific rise/fall targets."""

    @staticmethod
    def build_features(
        stock_df: pd.DataFrame,
        nifty_df: Optional[pd.DataFrame] = None,
        vix_df: Optional[pd.DataFrame] = None,
    ) -> pd.DataFrame:
        """
        Generates causal technical, relative-strength, volatility, and volume-flow features.
        Every feature at index t uses strictly data at or prior to index t.
        """
        if stock_df is None or stock_df.empty or len(stock_df) < 60:
            return pd.DataFrame()

        df = calculate_all_indicators(stock_df.copy())
        c = df["close"].astype(float)
        o = df["open"].astype(float)
        h = df["high"].astype(float)
        l = df["low"].astype(float)
        v = df["volume"].astype(float)

        # 1. Multi-horizon returns
        for d in (1, 3, 5, 10, 20, 60):
            df[f"ret_{d}d"] = c.pct_change(d) * 100.0

        # 2. Nifty 50 Relative Strength & Macro Trend
        if nifty_df is not None and not nifty_df.empty:
            nifty_close = nifty_df["close"].reindex(df.index, method="ffill").astype(float)
            nifty_ema50 = nifty_close.ewm(span=50, adjust=False).mean()
            nifty_ret_5 = nifty_close.pct_change(5) * 100.0
            nifty_ret_20 = nifty_close.pct_change(20) * 100.0
            nifty_ret_60 = nifty_close.pct_change(60) * 100.0

            df["nifty_ret_5d"] = nifty_ret_5
            df["nifty_ret_20d"] = nifty_ret_20
            df["nifty_above_ema50"] = (nifty_close > nifty_ema50).astype(float)
            df["rs_5d"] = df["ret_5d"] - nifty_ret_5
            df["rs_20d"] = df["ret_20d"] - nifty_ret_20
            df["rs_60d"] = df["ret_60d"] - nifty_ret_60
        else:
            df["nifty_ret_5d"] = 0.0
            df["nifty_ret_20d"] = 0.0
            df["nifty_above_ema50"] = 0.5
            df["rs_5d"] = df["ret_5d"]
            df["rs_20d"] = df["ret_20d"]
            df["rs_60d"] = df["ret_60d"]

        # 3. India VIX context
        if vix_df is not None and not vix_df.empty:
            vix_close = vix_df["close"].reindex(df.index, method="ffill").astype(float)
            df["india_vix"] = vix_close
            df["vix_chg_5d"] = vix_close.pct_change(5) * 100.0
        else:
            df["india_vix"] = 15.0
            df["vix_chg_5d"] = 0.0

        # 4. EMA distances & stacking
        df["dist_ema20_pct"] = ((c - df["ema_20"]) / np.where(df["ema_20"] == 0, np.nan, df["ema_20"])) * 100.0
        df["dist_ema50_pct"] = ((c - df["ema_50"]) / np.where(df["ema_50"] == 0, np.nan, df["ema_50"])) * 100.0
        df["dist_ema200_pct"] = ((c - df["ema_200"]) / np.where(df["ema_200"] == 0, np.nan, df["ema_200"])) * 100.0
        df["ema20_50_spread_pct"] = ((df["ema_20"] - df["ema_50"]) / np.where(df["ema_50"] == 0, np.nan, df["ema_50"])) * 100.0
        df["ema50_200_spread_pct"] = ((df["ema_50"] - df["ema_200"]) / np.where(df["ema_200"] == 0, np.nan, df["ema_200"])) * 100.0

        # 5. Directional Strength & Momentum
        df["di_spread_signed"] = df["plus_di"] - df["minus_di"]
        df["rsi_slope_3d"] = df["rsi_14"].diff(3)
        df["macd_hist_pct"] = (df["macd_hist"] / np.where(c == 0, np.nan, c)) * 100.0

        # 6. Bollinger Bands & 52-week range position
        bb_mid = c.rolling(20).mean()
        bb_std = c.rolling(20).std()
        bb_upper = bb_mid + 2.0 * bb_std
        bb_lower = bb_mid - 2.0 * bb_std
        bb_span = np.where((bb_upper - bb_lower) == 0, np.nan, bb_upper - bb_lower)
        df["bb_width_pct"] = ((bb_upper - bb_lower) / np.where(bb_mid == 0, np.nan, bb_mid)) * 100.0
        df["bb_pos"] = (c - bb_lower) / bb_span

        high_252 = h.rolling(252, min_periods=60).max()
        low_252 = l.rolling(252, min_periods=60).min()
        df["dist_52w_high_pct"] = ((c - high_252) / np.where(high_252 == 0, np.nan, high_252)) * 100.0
        df["dist_52w_low_pct"] = ((c - low_252) / np.where(low_252 == 0, np.nan, low_252)) * 100.0

        # 7. Volume Accumulation & Candle Microstructure
        vol_sma5 = v.rolling(5).mean()
        vol_sma20 = df["volume_sma_20"]
        df["vol_ratio_5_20"] = vol_sma5 / np.where(vol_sma20 == 0, np.nan, vol_sma20)

        up_vol = np.where(c > o, v, 0.0)
        dn_vol = np.where(c < o, v, 0.0)
        up_sum = pd.Series(up_vol, index=df.index).rolling(10).sum()
        dn_sum = pd.Series(dn_vol, index=df.index).rolling(10).sum()
        df["up_down_vol_ratio_10d"] = (up_sum + 1.0) / (dn_sum + 1.0)

        bar_range = np.where((h - l) == 0, np.nan, h - l)
        df["candle_body_pct"] = ((c - o) / bar_range) * 100.0
        df["upper_wick_pct"] = ((h - np.maximum(o, c)) / bar_range) * 100.0
        df["lower_wick_pct"] = ((np.minimum(o, c) - l) / bar_range) * 100.0

        # Fill isolated NaNs in optional external series while preserving valid causal history
        for col in ("india_vix", "vix_chg_5d", "nifty_ret_5d", "nifty_ret_20d", "rs_5d", "rs_20d", "rs_60d"):
            df[col] = df[col].ffill().fillna(0.0)

        return df

    @staticmethod
    def build_horizon_targets(
        feat_df: pd.DataFrame,
        horizon_days: int = 5,
        atr_multiplier: float = 0.45,
        min_move_pct: float = 0.01,
    ) -> Tuple[pd.DataFrame, pd.Series, pd.Series, pd.Series]:
        """
        Creates 3-class volatility-adjusted labels for supervised training:
          0 = FALL  (forward return <= -threshold)
          1 = NEUTRAL (-threshold < forward return < +threshold)
          2 = RISE  (forward return >= +threshold)
        Returns (aligned_features, target_class, forward_return_series, threshold_series).
        """
        close = feat_df["close"].astype(float)
        fwd_ret = (close.shift(-horizon_days) / close) - 1.0

        # Volatility-scaled threshold per horizon (clamped to realistic equity move band)
        atr_frac = (feat_df["atr_pct"].fillna(1.5).astype(float) / 100.0).clip(lower=0.005, upper=0.06)
        threshold = (atr_multiplier * atr_frac * np.sqrt(horizon_days)).clip(lower=min_move_pct, upper=0.10)

        target = pd.Series(1, index=feat_df.index, dtype=int)
        target = target.where(fwd_ret.notna(), np.nan)
        target[fwd_ret >= threshold] = 2
        target[fwd_ret <= -threshold] = 0

        valid_mask = feat_df[FEATURE_COLUMNS].notna().all(axis=1) & target.notna()
        X = feat_df.loc[valid_mask, FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).dropna()
        common_idx = X.index
        y = target.loc[common_idx].astype(int)
        return X, y, fwd_ret.loc[common_idx], threshold.loc[common_idx]

    @staticmethod
    def summarize_technical_state(feat_df: pd.DataFrame) -> Dict[str, Any]:
        """Extracts latest daily technical regime, pivots, and trend flags for human/LLM inspection."""
        if feat_df.empty:
            return {}
        last = feat_df.iloc[-1]
        close = float(last["close"])
        ema20 = float(last.get("ema_20", close))
        ema50 = float(last.get("ema_50", close))
        ema200 = float(last.get("ema_200", close))
        adx = float(last.get("adx", 0.0) or 0.0)
        pdi = float(last.get("plus_di", 0.0) or 0.0)
        mdi = float(last.get("minus_di", 0.0) or 0.0)
        rsi = float(last.get("rsi_14", 50.0) or 50.0)
        atr = float(last.get("atr_14", 0.0) or 0.0)
        atr_pct = float(last.get("atr_pct", 0.0) or 0.0)

        if adx >= 22.0 and pdi > mdi and close > ema50:
            regime = "STRONG_BULLISH_TREND" if close > ema200 else "WEAK_BULLISH_TREND"
        elif adx >= 22.0 and mdi > pdi and close < ema50:
            regime = "STRONG_BEARISH_TREND" if close < ema200 else "WEAK_BEARISH_TREND"
        elif adx < 18.0:
            regime = "SIDEWAYS_RANGE"
        elif close > ema50 and pdi > mdi:
            regime = "WEAK_BULLISH_TREND"
        elif close < ema50 and mdi > pdi:
            regime = "WEAK_BEARISH_TREND"
        else:
            regime = "TREND_TRANSITION"

        prev_bar = feat_df.iloc[-2] if len(feat_df) >= 2 else last
        floor_pivots = PivotEngine.calculate_floor_pivots(
            float(prev_bar["high"]), float(prev_bar["low"]), float(prev_bar["close"])
        )

        return {
            "as_of_date": str(feat_df.index[-1].date()),
            "last_close": round(close, 2),
            "regime": regime,
            "ema_20": round(ema20, 2),
            "ema_50": round(ema50, 2),
            "ema_200": round(ema200, 2),
            "adx_14": round(adx, 2),
            "plus_di": round(pdi, 2),
            "minus_di": round(mdi, 2),
            "rsi_14": round(rsi, 2),
            "atr_14": round(atr, 2),
            "atr_pct": round(atr_pct, 2),
            "rvol": round(float(last.get("rvol", 1.0) or 1.0), 2),
            "ret_5d_pct": round(float(last.get("ret_5d", 0.0) or 0.0), 2),
            "ret_20d_pct": round(float(last.get("ret_20d", 0.0) or 0.0), 2),
            "rs_20d_vs_nifty_pct": round(float(last.get("rs_20d", 0.0) or 0.0), 2),
            "dist_52w_high_pct": round(float(last.get("dist_52w_high_pct", 0.0) or 0.0), 2),
            "pivots": floor_pivots,
        }

"""
strategy_engine.py
==================
Evaluates all eight canonical trading strategies defined in Master Prompt V4.0:
  - STRATEGY 1: EMA TREND PULLBACK
  - STRATEGY 2: CPR AND PIVOT BREAKOUT
  - STRATEGY 3: AVWAP PULLBACK
  - STRATEGY 4: ADX/DMI TREND CONTINUATION
  - STRATEGY 5: SUPPORT/RESISTANCE REVERSAL
  - STRATEGY 6: BREAKOUT/RETEST
  - STRATEGY 7: MEAN REVERSION
  - STRATEGY 8: RANGE TRADING

Adheres strictly to the required strategy contract:
  evaluate_strategy(market_data, indicators, instrument, configuration) -> Dict[str, Any]
"""

from __future__ import annotations
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np

try:
    from .pivots import PivotEngine
    from .avwap import AVWAPEngine
except ImportError:
    from pivots import PivotEngine
    from avwap import AVWAPEngine


def _empty_strategy_result(strategy_name: str) -> Dict[str, Any]:
    return {
        "strategy": strategy_name,
        "direction": "FLAT",
        "status": "REJECTED",
        "score": None,
        "entry": None,
        "stop_loss": None,
        "target_1": None,
        "target_2": None,
        "risk_amount": None,
        "reward_risk": None,
        "supporting_evidence": [],
        "contradictory_evidence": [],
        "invalidation": None,
        "warnings": [],
    }


def _round_tick(price: float, tick_size: float = 0.0025) -> float:
    """Rounds strictly to exchange tick size multiple."""
    return round(round(price / tick_size) * tick_size, 4)


class StrategyEngine:
    """
    Modular evaluator for all 8 institutional strategies.
    Computes Section 5 heuristic scores (0-100) and structured trade plans.
    """

    @staticmethod
    def _check_htf_alignment(indicators: Dict[str, pd.DataFrame], direction: str) -> Tuple[bool, bool]:
        """Checks actual 1D and 4H EMA alignment for the proposed direction."""
        df_1d = indicators.get("1D")
        df_4h = indicators.get("4H")
        daily_aligned = False
        four_h_aligned = False

        if df_1d is not None and not df_1d.empty and "ema_50" in df_1d.columns:
            last_1d = df_1d.iloc[-1]
            ema50 = last_1d.get("ema_50")
            if pd.notna(ema50):
                daily_aligned = (float(last_1d["close"]) > float(ema50)) if direction == "BUY" else (float(last_1d["close"]) < float(ema50))

        if df_4h is not None and not df_4h.empty and "ema_20" in df_4h.columns and "ema_50" in df_4h.columns:
            last_4h = df_4h.iloc[-1]
            e20, e50 = last_4h.get("ema_20"), last_4h.get("ema_50")
            if pd.notna(e20) and pd.notna(e50):
                if direction == "BUY":
                    four_h_aligned = (float(e20) > float(e50)) and (float(last_4h["close"]) >= float(e20))
                else:
                    four_h_aligned = (float(e20) < float(e50)) and (float(last_4h["close"]) <= float(e20))

        return daily_aligned, four_h_aligned

    @staticmethod
    def calculate_score(
        daily_aligned: bool,
        four_h_aligned: bool,
        adx_spread: float,
        adx_val: float,
        pivot_aligned: bool,
        avwap_aligned: bool,
        volume_confirmed: bool,
        candle_confirmed: bool,
        rr_ratio: float,
    ) -> float:
        """
        Calculates Section 5 Score (Out of 100 pts):
          - Daily/4H Alignment: 20 pts (10 each)
          - ADX/DMI Spread & Strength: 15 pts
          - Pivot & Price Structure: 15 pts
          - AVWAP/VWAP Alignment: 15 pts
          - Volume & Volume-MA: 15 pts
          - Price Action & Candle Form: 10 pts
          - Risk/Reward Quality: 10 pts
        """
        score = 0.0

        # 1. Daily/4H Alignment (20 pts)
        if daily_aligned and four_h_aligned:
            score += 20.0
        elif daily_aligned or four_h_aligned:
            score += 10.0

        # 2. ADX/DMI (15 pts)
        if adx_spread >= 6.0 and adx_val >= 22.0:
            score += 15.0
        elif adx_spread >= 4.0 and adx_val >= 18.0:
            score += 10.0
        elif adx_spread >= 2.0:
            score += 5.0

        # 3. Pivot & Structure (15 pts)
        if pivot_aligned:
            score += 15.0

        # 4. AVWAP / VWAP (15 pts)
        if avwap_aligned:
            score += 15.0

        # 5. Volume (15 pts)
        if volume_confirmed:
            score += 15.0
        else:
            score += 5.0

        # 6. Price action / candle form (10 pts)
        if candle_confirmed:
            score += 10.0

        # 7. Risk/Reward (10 pts)
        if rr_ratio >= 3.0:
            score += 10.0
        elif rr_ratio >= 2.0:
            score += 7.0
        elif rr_ratio >= 1.5:
            score += 4.0

        return min(100.0, score)

    @classmethod
    def evaluate_strategy_1_ema_pullback(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 1 – EMA TREND PULLBACK"""
        res = _empty_strategy_result("STRATEGY 1 – EMA TREND PULLBACK")
        df_1h = indicators.get("1H")
        df_4h = indicators.get("4H")
        df_1d = indicators.get("1D")

        if df_1h is None or df_1h.empty or len(df_1h) < 20 or df_4h is None or df_4h.empty:
            res["warnings"].append("Insufficient multi-timeframe indicator data.")
            return res

        last_1h = df_1h.iloc[-1]
        last_4h = df_4h.iloc[-1]
        last_1d = df_1d.iloc[-1] if df_1d is not None and not df_1d.empty else last_4h

        c = float(last_1h["close"])
        ema20 = float(last_1h["ema_20"])
        ema50 = float(last_1h["ema_50"])
        atr = float(last_1h["atr_14"])
        adx = float(last_1h["adx"])
        pdi = float(last_1h["plus_di"])
        mdi = float(last_1h["minus_di"])
        spread = abs(pdi - mdi)
        rvol = float(last_1h["rvol"])

        # Bullish Pullback: 4H EMA20 > EMA50, 1H price near EMA 20 or 50, +DI > -DI
        is_bull = (last_4h["ema_20"] > last_4h["ema_50"]) and (ema20 > ema50) and (pdi > mdi)
        is_bear = (last_4h["ema_20"] < last_4h["ema_50"]) and (ema20 < ema50) and (mdi > pdi)

        pullback_bull = is_bull and (abs(c - ema20) <= (0.5 * atr) or abs(c - ema50) <= (0.5 * atr)) and (c >= ema50)
        pullback_bear = is_bear and (abs(c - ema20) <= (0.5 * atr) or abs(c - ema50) <= (0.5 * atr)) and (c <= ema50)

        tick = config.get("tick_size", 0.0025)

        if pullback_bull:
            res["direction"] = "BUY"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(min(ema50, float(last_1h["low"])) - (0.5 * atr), tick)
            risk_dist = res["entry"] - res["stop_loss"]
            if risk_dist <= 0:
                res["stop_loss"] = _round_tick(res["entry"] - (1.0 * atr), tick)
                risk_dist = res["entry"] - res["stop_loss"]

            res["target_1"] = _round_tick(res["entry"] + (2.0 * risk_dist), tick)
            res["target_2"] = _round_tick(res["entry"] + (3.5 * risk_dist), tick)
            rr = (res["target_1"] - res["entry"]) / risk_dist if risk_dist > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"1H close below EMA 50 ({ema50:.4f}) or Stop-Loss ({res['stop_loss']:.4f})"
            res["supporting_evidence"].extend([
                f"4H EMA 20 ({last_4h['ema_20']:.4f}) > EMA 50 ({last_4h['ema_50']:.4f})",
                f"Price pulled back to 1H EMA zone ({ema20:.4f} - {ema50:.4f})",
                f"+DI ({pdi:.1f}) > -DI ({mdi:.1f}) with spread {spread:.1f}",
            ])
            score = cls.calculate_score(
                daily_aligned=(last_1d["close"] > last_1d["ema_50"]),
                four_h_aligned=True,
                adx_spread=spread,
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=(c >= ema20),
                volume_confirmed=(rvol >= 1.0),
                candle_confirmed=(c > float(last_1h["open"])),
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        elif pullback_bear:
            res["direction"] = "SELL"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(max(ema50, float(last_1h["high"])) + (0.5 * atr), tick)
            risk_dist = res["stop_loss"] - res["entry"]
            if risk_dist <= 0:
                res["stop_loss"] = _round_tick(res["entry"] + (1.0 * atr), tick)
                risk_dist = res["stop_loss"] - res["entry"]

            res["target_1"] = _round_tick(res["entry"] - (2.0 * risk_dist), tick)
            res["target_2"] = _round_tick(res["entry"] - (3.5 * risk_dist), tick)
            rr = (res["entry"] - res["target_1"]) / risk_dist if risk_dist > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"1H close above EMA 50 ({ema50:.4f}) or Stop-Loss ({res['stop_loss']:.4f})"
            res["supporting_evidence"].extend([
                f"4H EMA 20 ({last_4h['ema_20']:.4f}) < EMA 50 ({last_4h['ema_50']:.4f})",
                f"Price pulled back to 1H EMA resistance zone ({ema20:.4f} - {ema50:.4f})",
                f"-DI ({mdi:.1f}) > +DI ({pdi:.1f}) with spread {spread:.1f}",
            ])
            score = cls.calculate_score(
                daily_aligned=(last_1d["close"] < last_1d["ema_50"]),
                four_h_aligned=True,
                adx_spread=spread,
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=(c <= ema20),
                volume_confirmed=(rvol >= 1.0),
                candle_confirmed=(c < float(last_1h["open"])),
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        res["contradictory_evidence"].append("No valid pullback into EMA 20/50 support/resistance zone.")
        return res

    @classmethod
    def evaluate_strategy_2_cpr_breakout(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 2 – CPR AND PIVOT BREAKOUT"""
        res = _empty_strategy_result("STRATEGY 2 – CPR AND PIVOT BREAKOUT")
        df_1h = indicators.get("1H")
        df_1d = market_data.get("1D")
        if df_1h is None or df_1h.empty or df_1d is None or df_1d.empty:
            res["warnings"].append("Missing 1H indicators or Daily bars for pivot calculation.")
            return res

        pivots = PivotEngine.get_latest_pivots(df_1d)
        if not pivots or "daily_cpr" not in pivots:
            res["warnings"].append("Failed to compute daily CPR.")
            return res

        cpr = pivots["daily_cpr"]
        floor = pivots["daily_floor"]
        tc = cpr["tc"]
        bc = cpr["bc"]
        p = cpr["pivot"]
        r1 = floor["r1"]
        s1 = floor["s1"]

        last_1h = df_1h.iloc[-1]
        c = float(last_1h["close"])
        o = float(last_1h["open"])
        rvol = float(last_1h["rvol"])
        adx = float(last_1h["adx"])
        pdi = float(last_1h["plus_di"])
        mdi = float(last_1h["minus_di"])
        spread = abs(pdi - mdi)
        atr = float(last_1h["atr_14"])
        tick = config.get("tick_size", 0.0025)

        # Bullish Breakout: 1H close > TC and > Open, volume expansion >= 1.2x
        bull_breakout = (c > tc) and (o <= tc or c > r1) and (rvol >= 1.1) and (pdi > mdi)
        bear_breakout = (c < bc) and (o >= bc or c < s1) and (rvol >= 1.1) and (mdi > pdi)

        if bull_breakout:
            res["direction"] = "BUY"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(tc - (0.3 * atr), tick)
            risk = res["entry"] - res["stop_loss"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] - (0.8 * atr), tick)
                risk = res["entry"] - res["stop_loss"]

            res["target_1"] = _round_tick(r1 if r1 > res["entry"] else res["entry"] + (2.0 * risk), tick)
            res["target_2"] = _round_tick(floor["r2"], tick)
            rr = (res["target_1"] - res["entry"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"1H close back inside CPR boundary (< {tc:.4f})"
            res["supporting_evidence"].extend([
                f"1H closed above CPR TC ({tc:.4f}) with close {c:.4f}",
                f"Volume expansion confirmed: RVOL {rvol:.2f}x",
                f"CPR regime: {cpr['cpr_regime']}",
            ])
            daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "BUY")
            score = cls.calculate_score(
                daily_aligned=daily_ok,
                four_h_aligned=four_h_ok,
                adx_spread=spread,
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=(c >= p),
                volume_confirmed=(rvol >= 1.2),
                candle_confirmed=(c > o),
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        elif bear_breakout:
            res["direction"] = "SELL"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(bc + (0.3 * atr), tick)
            risk = res["stop_loss"] - res["entry"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] + (0.8 * atr), tick)
                risk = res["stop_loss"] - res["entry"]

            res["target_1"] = _round_tick(s1 if s1 < res["entry"] else res["entry"] - (2.0 * risk), tick)
            res["target_2"] = _round_tick(floor["s2"], tick)
            rr = (res["entry"] - res["target_1"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"1H close back inside CPR boundary (> {bc:.4f})"
            res["supporting_evidence"].extend([
                f"1H closed below CPR BC ({bc:.4f}) with close {c:.4f}",
                f"Volume expansion confirmed: RVOL {rvol:.2f}x",
                f"CPR regime: {cpr['cpr_regime']}",
            ])
            daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "SELL")
            score = cls.calculate_score(
                daily_aligned=daily_ok,
                four_h_aligned=four_h_ok,
                adx_spread=spread,
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=(c <= p),
                volume_confirmed=(rvol >= 1.2),
                candle_confirmed=(c < o),
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        res["contradictory_evidence"].append("Price trading inside CPR or lacking breakout volume expansion.")
        return res

    @classmethod
    def evaluate_strategy_3_avwap_pullback(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 3 – AVWAP PULLBACK"""
        res = _empty_strategy_result("STRATEGY 3 – AVWAP PULLBACK")
        df_1h = indicators.get("1H")
        if df_1h is None or len(df_1h) < 30:
            res["warnings"].append("Insufficient 1H bars for AVWAP computation.")
            return res

        # Anchor both swing low (bull pullback) and swing high (bear pullback)
        anchor_low_ts, avwap_low_dict = AVWAPEngine.calculate_swing_anchored_vwap(df_1h, lookback=35, anchor_type="low")
        anchor_high_ts, avwap_high_dict = AVWAPEngine.calculate_swing_anchored_vwap(df_1h, lookback=35, anchor_type="high")
        if anchor_low_ts is None and anchor_high_ts is None:
            res["warnings"].append("Could not identify structural AVWAP anchor.")
            return res

        last_1h = df_1h.iloc[-1]
        c = float(last_1h["close"])
        atr = float(last_1h["atr_14"])
        tick = config.get("tick_size", 0.0025)

        if anchor_low_ts is not None:
            avwap_s = avwap_low_dict["avwap"]
            curr_avwap = float(avwap_s.iloc[-1])
            prev_avwap = float(avwap_s.iloc[-2]) if len(avwap_s) > 1 else curr_avwap
            metrics_low = AVWAPEngine.get_avwap_metrics(c, curr_avwap, prev_avwap)
            if metrics_low.get("available") and metrics_low.get("distance_points") is not None and metrics_low.get("slope") is not None:
                dist_pts = metrics_low["distance_points"]
                if abs(dist_pts) <= (0.6 * atr) and c >= curr_avwap and metrics_low["slope"] >= 0:
                    res["direction"] = "BUY"
                    res["entry"] = _round_tick(c, tick)
                    res["stop_loss"] = _round_tick(curr_avwap - (0.5 * atr), tick)
                    risk = res["entry"] - res["stop_loss"]
                    if risk <= 0:
                        res["stop_loss"] = _round_tick(res["entry"] - (0.8 * atr), tick)
                        risk = res["entry"] - res["stop_loss"]

                    res["target_1"] = _round_tick(res["entry"] + (2.2 * risk), tick)
                    res["target_2"] = _round_tick(res["entry"] + (3.5 * risk), tick)
                    rr = (res["target_1"] - res["entry"]) / risk
                    res["reward_risk"] = round(rr, 2)
                    res["invalidation"] = f"Breakdown and close below AVWAP ({curr_avwap:.4f})"
                    res["supporting_evidence"].extend([
                        f"Anchored AVWAP from swing low {anchor_low_ts} held at {curr_avwap:.4f}",
                        f"Price reclaimed AVWAP (current distance: {dist_pts:+.4f} pts)",
                        f"AVWAP slope is positive (+{metrics_low['slope']:.6f})",
                    ])
                    daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "BUY")
                    score = cls.calculate_score(
                        daily_aligned=daily_ok,
                        four_h_aligned=four_h_ok,
                        adx_spread=float(last_1h["directional_spread"]),
                        adx_val=float(last_1h["adx"]),
                        pivot_aligned=True,
                        avwap_aligned=True,
                        volume_confirmed=(float(last_1h["rvol"]) >= 1.0),
                        candle_confirmed=(c > float(last_1h["open"])),
                        rr_ratio=rr,
                    )
                    res["score"] = score
                    res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
                    return res

        if anchor_high_ts is not None:
            avwap_h = avwap_high_dict["avwap"]
            curr_avwap_h = float(avwap_h.iloc[-1])
            prev_avwap_h = float(avwap_h.iloc[-2]) if len(avwap_h) > 1 else curr_avwap_h
            metrics_high = AVWAPEngine.get_avwap_metrics(c, curr_avwap_h, prev_avwap_h)
            if metrics_high.get("available") and metrics_high.get("distance_points") is not None and metrics_high.get("slope") is not None:
                dist_pts_h = metrics_high["distance_points"]
                if abs(dist_pts_h) <= (0.6 * atr) and c <= curr_avwap_h and metrics_high["slope"] <= 0:
                    res["direction"] = "SELL"
                    res["entry"] = _round_tick(c, tick)
                    res["stop_loss"] = _round_tick(curr_avwap_h + (0.5 * atr), tick)
                    risk = res["stop_loss"] - res["entry"]
                    if risk <= 0:
                        res["stop_loss"] = _round_tick(res["entry"] + (0.8 * atr), tick)
                        risk = res["stop_loss"] - res["entry"]

                    res["target_1"] = _round_tick(res["entry"] - (2.2 * risk), tick)
                    res["target_2"] = _round_tick(res["entry"] - (3.5 * risk), tick)
                    rr = (res["entry"] - res["target_1"]) / risk
                    res["reward_risk"] = round(rr, 2)
                    res["invalidation"] = f"Breakout and close above AVWAP ({curr_avwap_h:.4f})"
                    res["supporting_evidence"].extend([
                        f"Anchored AVWAP from swing high {anchor_high_ts} resisted at {curr_avwap_h:.4f}",
                        f"Price rejected below AVWAP (current distance: {dist_pts_h:+.4f} pts)",
                        f"AVWAP slope is negative ({metrics_high['slope']:.6f})",
                    ])
                    daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "SELL")
                    score = cls.calculate_score(
                        daily_aligned=daily_ok,
                        four_h_aligned=four_h_ok,
                        adx_spread=float(last_1h["directional_spread"]),
                        adx_val=float(last_1h["adx"]),
                        pivot_aligned=True,
                        avwap_aligned=True,
                        volume_confirmed=(float(last_1h["rvol"]) >= 1.0),
                        candle_confirmed=(c < float(last_1h["open"])),
                        rr_ratio=rr,
                    )
                    res["score"] = score
                    res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
                    return res

        res["contradictory_evidence"].append("Price too far from AVWAP anchor or slope misaligned.")
        return res

    @classmethod
    def evaluate_strategy_4_adx_continuation(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 4 – ADX/DMI TREND CONTINUATION"""
        res = _empty_strategy_result("STRATEGY 4 – ADX/DMI TREND CONTINUATION")
        df_1h = indicators.get("1H")
        if df_1h is None or len(df_1h) < 20:
            res["warnings"].append("Insufficient 1H indicator data.")
            return res

        last_1h = df_1h.iloc[-1]
        c = float(last_1h["close"])
        adx = float(last_1h["adx"])
        pdi = float(last_1h["plus_di"])
        mdi = float(last_1h["minus_di"])
        spread = abs(pdi - mdi)
        adx_slope = float(last_1h["adx_slope"])
        atr = float(last_1h["atr_14"])
        tick = config.get("tick_size", 0.0025)

        bull_cont = (pdi > mdi) and (spread >= 5.0) and (adx >= 22.0) and (adx_slope >= -0.5)
        bear_cont = (mdi > pdi) and (spread >= 5.0) and (adx >= 22.0) and (adx_slope >= -0.5)

        if bull_cont:
            res["direction"] = "BUY"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(c - (1.2 * atr), tick)
            risk = res["entry"] - res["stop_loss"]
            res["target_1"] = _round_tick(res["entry"] + (2.5 * risk), tick)
            res["target_2"] = _round_tick(res["entry"] + (4.0 * risk), tick)
            rr = (res["target_1"] - res["entry"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Directional spread breakdown (+DI falls below -DI) or ADX collapse < 20"
            res["supporting_evidence"].extend([
                f"+DI ({pdi:.1f}) dominant over -DI ({mdi:.1f}) with spread {spread:.1f}",
                f"ADX strength at {adx:.1f} confirming persistent trend velocity",
            ])
            daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "BUY")
            score = cls.calculate_score(
                daily_aligned=daily_ok,
                four_h_aligned=four_h_ok,
                adx_spread=spread,
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=True,
                volume_confirmed=(float(last_1h["rvol"]) >= 1.0),
                candle_confirmed=(c > float(last_1h["open"])),
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        elif bear_cont:
            res["direction"] = "SELL"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(c + (1.2 * atr), tick)
            risk = res["stop_loss"] - res["entry"]
            res["target_1"] = _round_tick(res["entry"] - (2.5 * risk), tick)
            res["target_2"] = _round_tick(res["entry"] - (4.0 * risk), tick)
            rr = (res["entry"] - res["target_1"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Directional spread breakdown (-DI falls below +DI) or ADX collapse < 20"
            res["supporting_evidence"].extend([
                f"-DI ({mdi:.1f}) dominant over +DI ({pdi:.1f}) with spread {spread:.1f}",
                f"ADX strength at {adx:.1f} confirming persistent bearish momentum",
            ])
            daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "SELL")
            score = cls.calculate_score(
                daily_aligned=daily_ok,
                four_h_aligned=four_h_ok,
                adx_spread=spread,
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=True,
                volume_confirmed=(float(last_1h["rvol"]) >= 1.0),
                candle_confirmed=(c < float(last_1h["open"])),
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        res["contradictory_evidence"].append(f"ADX/DMI spread too low ({spread:.1f} < 5.0) or ADX < 22.")
        return res

    @classmethod
    def evaluate_strategy_5_sr_reversal(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 5 – SUPPORT/RESISTANCE REVERSAL"""
        res = _empty_strategy_result("STRATEGY 5 – SUPPORT/RESISTANCE REVERSAL")
        df_1h = indicators.get("1H")
        df_1d = market_data.get("1D")
        if df_1h is None or len(df_1h) < 20 or df_1d is None or df_1d.empty:
            res["warnings"].append("Missing required multi-timeframe series.")
            return res

        pivots = PivotEngine.get_latest_pivots(df_1d)
        floor = pivots.get("daily_floor", {})
        s1 = floor.get("s1", 0.0)
        s2 = floor.get("s2", 0.0)
        r1 = floor.get("r1", 0.0)
        r2 = floor.get("r2", 0.0)

        last_1h = df_1h.iloc[-1]
        c = float(last_1h["close"])
        l = float(last_1h["low"])
        h = float(last_1h["high"])
        o = float(last_1h["open"])
        rsi = float(last_1h["rsi_14"])
        atr = float(last_1h["atr_14"])
        tick = config.get("tick_size", 0.0025)

        # Bullish Reversal at S1/S2: Hammer or rejection wick, RSI oversold recovery
        tested_support = (l <= s1 and c > s1) or (l <= s2 and c > s2)
        bullish_rejection = tested_support and (c > o) and (rsi >= 30.0 and rsi <= 45.0)

        # Bearish Reversal at R1/R2: Shooting star or rejection wick, RSI overbought rejection
        tested_resistance = (h >= r1 and c < r1) or (h >= r2 and c < r2)
        bearish_rejection = tested_resistance and (c < o) and (rsi <= 70.0 and rsi >= 55.0)

        if bullish_rejection:
            res["direction"] = "BUY"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(l - (0.25 * atr), tick)
            risk = res["entry"] - res["stop_loss"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] - (0.8 * atr), tick)
                risk = res["entry"] - res["stop_loss"]

            res["target_1"] = _round_tick(floor.get("p", res["entry"] + (2.0 * risk)), tick)
            res["target_2"] = _round_tick(r1, tick)
            rr = (res["target_1"] - res["entry"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Breakdown below support low ({l:.4f})"
            res["supporting_evidence"].extend([
                f"Structural rejection at support (tested {l:.4f}, reclaimed {c:.4f})",
                f"RSI recovery out of oversold territory ({rsi:.1f})",
            ])
            score = cls.calculate_score(
                daily_aligned=False,  # Reversals counter immediate trend
                four_h_aligned=True,
                adx_spread=float(last_1h["directional_spread"]),
                adx_val=float(last_1h["adx"]),
                pivot_aligned=True,
                avwap_aligned=False,
                volume_confirmed=(float(last_1h["rvol"]) >= 1.0),
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        elif bearish_rejection:
            res["direction"] = "SELL"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(h + (0.25 * atr), tick)
            risk = res["stop_loss"] - res["entry"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] + (0.8 * atr), tick)
                risk = res["stop_loss"] - res["entry"]

            res["target_1"] = _round_tick(floor.get("p", res["entry"] - (2.0 * risk)), tick)
            res["target_2"] = _round_tick(s1, tick)
            rr = (res["entry"] - res["target_1"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Breakout above resistance high ({h:.4f})"
            res["supporting_evidence"].extend([
                f"Structural rejection at resistance (tested {h:.4f}, closed below at {c:.4f})",
                f"RSI rejection from overbought zone ({rsi:.1f})",
            ])
            score = cls.calculate_score(
                daily_aligned=False,
                four_h_aligned=True,
                adx_spread=float(last_1h["directional_spread"]),
                adx_val=float(last_1h["adx"]),
                pivot_aligned=True,
                avwap_aligned=False,
                volume_confirmed=(float(last_1h["rvol"]) >= 1.0),
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        res["contradictory_evidence"].append("No verified price rejection at key S/R pivots.")
        return res

    @classmethod
    def evaluate_strategy_6_breakout_retest(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 6 – BREAKOUT / RETEST"""
        res = _empty_strategy_result("STRATEGY 6 – BREAKOUT/RETEST")
        df_1h = indicators.get("1H")
        if df_1h is None or len(df_1h) < 10:
            res["warnings"].append("Insufficient 1H data.")
            return res

        # Look back 5 to 25 bars for prior structure and verify an actual breakout happened in recent bars [-5:-1]
        if len(df_1h) < 26:
            res["contradictory_evidence"].append("Insufficient lookback for breakout/retest.")
            return res

        prev_window = df_1h.iloc[-25:-5]
        recent_zone = df_1h.iloc[-5:-1]
        if prev_window.empty or recent_zone.empty:
            res["contradictory_evidence"].append("Insufficient lookback for breakout/retest.")
            return res

        prior_high = float(prev_window["high"].max())
        prior_low = float(prev_window["low"].min())
        had_bull_breakout = bool((recent_zone["close"] > prior_high).any())
        had_bear_breakout = bool((recent_zone["close"] < prior_low).any())

        last_bar = df_1h.iloc[-1]
        penultimate_bar = df_1h.iloc[-2]
        c = float(last_bar["close"])
        atr = float(last_bar["atr_14"])
        tick = config.get("tick_size", 0.0025)

        # Bullish Breakout Retest: Prior breakout above prior_high, retest held, bullish confirmation close
        retested_bull = had_bull_breakout and (penultimate_bar["low"] <= prior_high + (0.2 * atr)) and (c > prior_high) and (c > last_bar["open"])
        retested_bear = had_bear_breakout and (penultimate_bar["high"] >= prior_low - (0.2 * atr)) and (c < prior_low) and (c < last_bar["open"])

        if retested_bull:
            res["direction"] = "BUY"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(prior_high - (0.5 * atr), tick)
            risk = res["entry"] - res["stop_loss"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] - (1.0 * atr), tick)
                risk = res["entry"] - res["stop_loss"]

            res["target_1"] = _round_tick(res["entry"] + (2.5 * risk), tick)
            res["target_2"] = _round_tick(res["entry"] + (4.0 * risk), tick)
            rr = (res["target_1"] - res["entry"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Failed retest: 1H close back below prior high ({prior_high:.4f})"
            res["supporting_evidence"].extend([
                f"Prior 20-bar resistance ({prior_high:.4f}) broken and retested as support",
                f"Confirmation candle closed bullish at {c:.4f}",
            ])
            daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "BUY")
            score = cls.calculate_score(
                daily_aligned=daily_ok,
                four_h_aligned=four_h_ok,
                adx_spread=float(last_bar["directional_spread"]),
                adx_val=float(last_bar["adx"]),
                pivot_aligned=True,
                avwap_aligned=True,
                volume_confirmed=(float(last_bar["rvol"]) >= 1.1),
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        elif retested_bear:
            res["direction"] = "SELL"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(prior_low + (0.5 * atr), tick)
            risk = res["stop_loss"] - res["entry"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] + (1.0 * atr), tick)
                risk = res["stop_loss"] - res["entry"]

            res["target_1"] = _round_tick(res["entry"] - (2.5 * risk), tick)
            res["target_2"] = _round_tick(res["entry"] - (4.0 * risk), tick)
            rr = (res["entry"] - res["target_1"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Failed retest: 1H close back above prior low ({prior_low:.4f})"
            res["supporting_evidence"].extend([
                f"Prior 20-bar support ({prior_low:.4f}) broken and retested as resistance",
                f"Confirmation candle closed bearish at {c:.4f}",
            ])
            daily_ok, four_h_ok = cls._check_htf_alignment(indicators, "SELL")
            score = cls.calculate_score(
                daily_aligned=daily_ok,
                four_h_aligned=four_h_ok,
                adx_spread=float(last_bar["directional_spread"]),
                adx_val=float(last_bar["adx"]),
                pivot_aligned=True,
                avwap_aligned=True,
                volume_confirmed=(float(last_bar["rvol"]) >= 1.1),
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        res["contradictory_evidence"].append("No valid structural breakout and retest detected.")
        return res

    @classmethod
    def evaluate_strategy_7_mean_reversion(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 7 – MEAN REVERSION"""
        res = _empty_strategy_result("STRATEGY 7 – MEAN REVERSION")
        df_1h = indicators.get("1H")
        if df_1h is None or len(df_1h) < 20:
            res["warnings"].append("Insufficient data for mean reversion.")
            return res

        last_1h = df_1h.iloc[-1]
        c = float(last_1h["close"])
        ema20 = float(last_1h["ema_20"])
        atr = float(last_1h["atr_14"])
        rsi = float(last_1h["rsi_14"])
        adx = float(last_1h["adx"])
        tick = config.get("tick_size", 0.0025)

        # Rule from prompt: Never countertrade a strong trend based on extension alone!
        if adx >= 28.0:
            res["contradictory_evidence"].append(f"Mean reversion disabled: ADX is too strong ({adx:.1f} >= 28).")
            return res

        dist_from_ema = c - ema20
        stretched_down = (dist_from_ema <= -1.8 * atr) and (rsi <= 28.0) and (c > float(last_1h["open"]))
        stretched_up = (dist_from_ema >= 1.8 * atr) and (rsi >= 72.0) and (c < float(last_1h["open"]))

        if stretched_down:
            res["direction"] = "BUY"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(float(last_1h["low"]) - (0.3 * atr), tick)
            risk = res["entry"] - res["stop_loss"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] - (0.8 * atr), tick)
                risk = res["entry"] - res["stop_loss"]

            res["target_1"] = _round_tick(ema20, tick)
            res["target_2"] = _round_tick(ema20 + (0.5 * atr), tick)
            rr = (res["target_1"] - res["entry"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Breakdown to new low (< {float(last_1h['low']):.4f})"
            res["supporting_evidence"].extend([
                f"Severe price exhaustion (-{abs(dist_from_ema):.4f} pts below 1H EMA 20)",
                f"RSI oversold reversal confirmed ({rsi:.1f})",
            ])
            score = cls.calculate_score(
                daily_aligned=False,
                four_h_aligned=False,
                adx_spread=float(last_1h["directional_spread"]),
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=False,
                volume_confirmed=True,
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        elif stretched_up:
            res["direction"] = "SELL"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(float(last_1h["high"]) + (0.3 * atr), tick)
            risk = res["stop_loss"] - res["entry"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] + (0.8 * atr), tick)
                risk = res["stop_loss"] - res["entry"]

            res["target_1"] = _round_tick(ema20, tick)
            res["target_2"] = _round_tick(ema20 - (0.5 * atr), tick)
            rr = (res["entry"] - res["target_1"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Breakout to new high (> {float(last_1h['high']):.4f})"
            res["supporting_evidence"].extend([
                f"Severe price exhaustion (+{dist_from_ema:.4f} pts above 1H EMA 20)",
                f"RSI overbought reversal confirmed ({rsi:.1f})",
            ])
            score = cls.calculate_score(
                daily_aligned=False,
                four_h_aligned=False,
                adx_spread=float(last_1h["directional_spread"]),
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=False,
                volume_confirmed=True,
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        res["contradictory_evidence"].append("Price is not in an extreme ATR/RSI exhaustion band.")
        return res

    @classmethod
    def evaluate_strategy_8_range_trading(
        cls,
        market_data: Dict[str, pd.DataFrame],
        indicators: Dict[str, pd.DataFrame],
        instrument: str,
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """STRATEGY 8 – RANGE TRADING"""
        res = _empty_strategy_result("STRATEGY 8 – RANGE TRADING")
        df_1h = indicators.get("1H")
        if df_1h is None or len(df_1h) < 30:
            res["warnings"].append("Insufficient data for range analysis.")
            return res

        last_1h = df_1h.iloc[-1]
        adx = float(last_1h["adx"])
        # Range trading requires weak ADX
        if adx >= 20.0:
            res["contradictory_evidence"].append(f"ADX too strong ({adx:.1f} >= 20.0) for range trading.")
            return res

        window = df_1h.iloc[-30:]
        range_high = float(window["high"].max())
        range_low = float(window["low"].min())
        range_width = range_high - range_low
        c = float(last_1h["close"])
        atr = float(last_1h["atr_14"])
        tick = config.get("tick_size", 0.0025)

        near_support = (c - range_low) <= (0.25 * range_width) and (c > float(last_1h["open"]))
        near_resistance = (range_high - c) <= (0.25 * range_width) and (c < float(last_1h["open"]))

        if near_support:
            res["direction"] = "BUY"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(range_low - (0.2 * atr), tick)
            risk = res["entry"] - res["stop_loss"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] - (0.8 * atr), tick)
                risk = res["entry"] - res["stop_loss"]

            res["target_1"] = _round_tick(range_low + (0.5 * range_width), tick)
            res["target_2"] = _round_tick(range_high - (0.1 * range_width), tick)
            rr = (res["target_1"] - res["entry"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Breakdown below range boundary (< {range_low:.4f})"
            res["supporting_evidence"].extend([
                f"Range support ({range_low:.4f}) holding in low-ADX market ({adx:.1f})",
                f"Targeting range midpoint ({res['target_1']:.4f}) and high ({res['target_2']:.4f})",
            ])
            score = cls.calculate_score(
                daily_aligned=False,
                four_h_aligned=False,
                adx_spread=float(last_1h["directional_spread"]),
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=False,
                volume_confirmed=True,
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        elif near_resistance:
            res["direction"] = "SELL"
            res["entry"] = _round_tick(c, tick)
            res["stop_loss"] = _round_tick(range_high + (0.2 * atr), tick)
            risk = res["stop_loss"] - res["entry"]
            if risk <= 0:
                res["stop_loss"] = _round_tick(res["entry"] + (0.8 * atr), tick)
                risk = res["stop_loss"] - res["entry"]

            res["target_1"] = _round_tick(range_high - (0.5 * range_width), tick)
            res["target_2"] = _round_tick(range_low + (0.1 * range_width), tick)
            rr = (res["entry"] - res["target_1"]) / risk if risk > 0 else 0.0
            res["reward_risk"] = round(rr, 2)
            res["invalidation"] = f"Breakout above range boundary (> {range_high:.4f})"
            res["supporting_evidence"].extend([
                f"Range resistance ({range_high:.4f}) holding in low-ADX market ({adx:.1f})",
                f"Targeting range midpoint ({res['target_1']:.4f}) and low ({res['target_2']:.4f})",
            ])
            score = cls.calculate_score(
                daily_aligned=False,
                four_h_aligned=False,
                adx_spread=float(last_1h["directional_spread"]),
                adx_val=adx,
                pivot_aligned=True,
                avwap_aligned=False,
                volume_confirmed=True,
                candle_confirmed=True,
                rr_ratio=rr,
            )
            res["score"] = score
            res["status"] = "STRONG_CANDIDATE" if score >= 80 else ("QUALIFIED" if score >= 70 else "WATCHLIST")
            return res

        res["contradictory_evidence"].append("Price not positioned at an actionable range boundary.")
        return res


def evaluate_strategy(
    market_data: Dict[str, pd.DataFrame],
    indicators: Dict[str, pd.DataFrame],
    instrument: str,
    configuration: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Required Strategy Interface implementation.
    Evaluates a specific strategy (configured via configuration["strategy_name"])
    or defaults to evaluating Strategy 1.
    """
    strat_key = configuration.get("strategy_name", "STRATEGY_1").upper()
    engine = StrategyEngine()

    dispatch = {
        "STRATEGY_1": engine.evaluate_strategy_1_ema_pullback,
        "STRATEGY_2": engine.evaluate_strategy_2_cpr_breakout,
        "STRATEGY_3": engine.evaluate_strategy_3_avwap_pullback,
        "STRATEGY_4": engine.evaluate_strategy_4_adx_continuation,
        "STRATEGY_5": engine.evaluate_strategy_5_sr_reversal,
        "STRATEGY_6": engine.evaluate_strategy_6_breakout_retest,
        "STRATEGY_7": engine.evaluate_strategy_7_mean_reversion,
        "STRATEGY_8": engine.evaluate_strategy_8_range_trading,
    }

    evaluator = dispatch.get(strat_key, engine.evaluate_strategy_1_ema_pullback)
    return evaluator(market_data, indicators, instrument, configuration)


def evaluate_all_strategies(
    market_data: Dict[str, pd.DataFrame],
    indicators: Dict[str, pd.DataFrame],
    instrument: str,
    configuration: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Evaluates all 8 strategies independently and produces a ranked scorecard.
    """
    engine = StrategyEngine()
    strategies = [
        engine.evaluate_strategy_1_ema_pullback(market_data, indicators, instrument, configuration),
        engine.evaluate_strategy_2_cpr_breakout(market_data, indicators, instrument, configuration),
        engine.evaluate_strategy_3_avwap_pullback(market_data, indicators, instrument, configuration),
        engine.evaluate_strategy_4_adx_continuation(market_data, indicators, instrument, configuration),
        engine.evaluate_strategy_5_sr_reversal(market_data, indicators, instrument, configuration),
        engine.evaluate_strategy_6_breakout_retest(market_data, indicators, instrument, configuration),
        engine.evaluate_strategy_7_mean_reversion(market_data, indicators, instrument, configuration),
        engine.evaluate_strategy_8_range_trading(market_data, indicators, instrument, configuration),
    ]

    # Rank by score descending (None values at the end)
    def sort_key(s: Dict[str, Any]) -> float:
        sc = s.get("score")
        return sc if sc is not None else -1.0

    ranked = sorted(strategies, key=sort_key, reverse=True)

    # Best qualified strategy must have status in ["STRONG_CANDIDATE", "QUALIFIED"]
    best_candidate = None
    for s in ranked:
        if s.get("status") in ["STRONG_CANDIDATE", "QUALIFIED"]:
            best_candidate = s
            break

    return {
        "all_evaluations": ranked,
        "best_candidate": best_candidate,
        "verdict": "TRADE_QUALIFIED" if best_candidate is not None else "NO_TRADE",
    }

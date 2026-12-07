"""
Google Gemini AI Quantitative Co-Pilot & Trade Audit Engine.
Performs deterministic multi-pillar verification and outputs calibrated confidence scores.
Logs failures explicitly and reports whether Gemini AI or deterministic fallback produced the verdict.
"""

import json
import logging
from typing import Dict, Any, Optional
from config.settings import settings

logger = logging.getLogger(__name__)


class GeminiCopilot:
    """Quantitative AI Analyst for trade validation and confidence scoring."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model = model if model is not None else settings.GEMINI_MODEL
        self._client = None
        self.init_error: Optional[str] = None

        if self.api_key:
            try:
                from google import genai
                self._client = genai.Client(api_key=self.api_key)
            except Exception as exc:
                self._client = None
                self.init_error = f"Failed to initialize Gemini client: {exc}"
                logger.warning(self.init_error)
        else:
            self.init_error = "GEMINI_API_KEY not configured"

    def audit_trade_setup(
        self,
        symbol: str,
        regime_data: Dict[str, Any],
        pivots: Dict[str, float],
        depth_data: Dict[str, Any],
        spot_basis: Dict[str, Any],
        current_ltp: float,
        proposed_action: str,
    ) -> Dict[str, Any]:
        """
        Runs the mandatory 4-Pillar Technical & Order-Flow Gate.
        Returns affirmative verdict or no-trade wait, with calibrated confidence score (0.0 - 1.0)
        and explicit provenance (`source` and optional `fallback_reason`).
        """
        action_norm = proposed_action.upper().strip()
        prompt = f"""
ROLE & MANDATE: QUANTITATIVE EXECUTION & RISK ANALYST
Instrument: {symbol}
Current LTP: {current_ltp}
Proposed Action: {action_norm}

LIVE MARKET METRICS:
1. Regime & DMI/ADX:
   - Regime: {regime_data.get('regime')}
   - ADX: {regime_data.get('adx')} | +DI: {regime_data.get('plus_di')} | -DI: {regime_data.get('minus_di')}
   - Spread: {regime_data.get('di_spread')} | ATR: {regime_data.get('atr')}
   - Volume Ratio: {regime_data.get('volume_ratio')}
2. Pivot Points:
   - P: {pivots.get('P')} | S1: {pivots.get('S1')} | S2: {pivots.get('S2')} | R1: {pivots.get('R1')} | R2: {pivots.get('R2')}
3. Order Flow & Depth:
   - Buy Qty: {depth_data.get('total_buy_qty')} | Sell Qty: {depth_data.get('total_sell_qty')}
   - Buy Ratio: {depth_data.get('buy_ratio_pct')}% | Sell Ratio: {depth_data.get('sell_ratio_pct')}% | Verdict: {depth_data.get('verdict')}
4. Spot Basis:
   - Spot Price: {spot_basis.get('spot_price')} | Basis: {spot_basis.get('basis_paise')} paise

MANDATORY RULES:
- ADX < 22.0 or Spread < 5.0 -> NO_TRADE_WAIT
- Long requires +DI > -DI and LTP >= P
- Short requires -DI > +DI and LTP <= P
- Never average down. Max 10 paise SL for CDS futures.

Respond ONLY with valid JSON in this exact structure:
{{
  "verdict": "AFFIRMATIVE_LONG" | "AFFIRMATIVE_SHORT" | "NO_TRADE_WAIT",
  "confidence_score": 0.0 to 1.0,
  "pillar_1_dmi": "PASS" | "FAIL",
  "pillar_2_pivots": "PASS" | "FAIL",
  "pillar_3_volume": "PASS" | "FAIL",
  "pillar_4_order_flow": "PASS" | "FAIL",
  "mathematical_reasoning": "string with concise statistical explanation",
  "suggested_sl_paise": 10.0,
  "suggested_t1_paise": 20.0,
  "suggested_t2_paise": 35.0
}}
"""
        fallback_reason = self.init_error
        if self._client:
            candidate_models = [self.model] + [
                m for m in ("gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash") if m != self.model
            ]
            for model_name in candidate_models:
                try:
                    response = self._client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                    )
                    text = (response.text or "").strip()
                    if "```json" in text:
                        text = text.split("```json")[1].split("```")[0].strip()
                    elif "```" in text:
                        text = text.split("```")[1].split("```")[0].strip()
                    parsed = json.loads(text)
                    parsed["source"] = "gemini"
                    parsed["model"] = model_name
                    parsed["fallback_reason"] = None
                    return parsed
                except Exception as exc:
                    fallback_reason = f"Gemini audit failed ({model_name}, {type(exc).__name__}): {exc}"
                    logger.warning(fallback_reason)
                    if "NOT_FOUND" not in str(exc) and "404" not in str(exc):
                        break

        # Deterministic Quantitative Fallback (strictly aligned with the 4-pillar rules)
        adx = float(regime_data.get("adx", 0.0) or 0.0)
        spread = float(regime_data.get("di_spread", 0.0) or 0.0)
        p_di = float(regime_data.get("plus_di", 0.0) or 0.0)
        m_di = float(regime_data.get("minus_di", 0.0) or 0.0)
        vol_ratio = regime_data.get("volume_ratio")
        flow_verdict = str(depth_data.get("verdict", ""))
        buy_ratio = float(depth_data.get("buy_ratio_pct", 50.0) or 50.0)
        sell_ratio = float(depth_data.get("sell_ratio_pct", 50.0) or 50.0)
        pivot_p = pivots.get("P")

        is_long = action_norm in ("LONG", "BUY")
        is_short = action_norm in ("SHORT", "SELL")

        # Pillar 1: DMI / ADX
        p1_dir_ok = (p_di > m_di) if is_long else (m_di > p_di)
        p1_pass = (adx >= 22.0) and (spread >= 5.0) and p1_dir_ok

        # Pillar 2: Pivot alignment
        if pivot_p is not None and current_ltp is not None:
            p2_pass = (current_ltp >= float(pivot_p)) if is_long else (current_ltp <= float(pivot_p))
        else:
            p2_pass = False

        # Pillar 3: Volume confirmation
        p3_pass = (vol_ratio is not None) and (float(vol_ratio) >= 1.0)

        # Pillar 4: Directional order-flow confirmation
        if is_long:
            p4_pass = ("BUYERS" in flow_verdict) or (buy_ratio >= 55.0)
        elif is_short:
            p4_pass = ("SELLERS" in flow_verdict) or (sell_ratio >= 55.0)
        else:
            p4_pass = False

        base_result = {
            "pillar_1_dmi": "PASS" if p1_pass else "FAIL",
            "pillar_2_pivots": "PASS" if p2_pass else "FAIL",
            "pillar_3_volume": "PASS" if p3_pass else "FAIL",
            "pillar_4_order_flow": "PASS" if p4_pass else "FAIL",
            "suggested_sl_paise": 10.0,
            "suggested_t1_paise": 20.0,
            "suggested_t2_paise": 35.0,
            "source": "heuristic_fallback",
            "model": "deterministic_4_pillar",
            "fallback_reason": fallback_reason,
        }

        if not (adx >= 22.0 and spread >= 5.0):
            return {
                **base_result,
                "verdict": "NO_TRADE_WAIT",
                "confidence_score": 0.40,
                "mathematical_reasoning": (
                    f"Regime filter blocked execution: ADX ({adx:.1f}) < 22.0 or DI Spread ({spread:.1f}) < 5.0."
                ),
            }

        if not p1_dir_ok:
            return {
                **base_result,
                "verdict": "NO_TRADE_WAIT",
                "confidence_score": 0.45,
                "mathematical_reasoning": (
                    f"Proposed {action_norm} contradicts DMI (+DI={p_di:.1f}, -DI={m_di:.1f})."
                ),
            }

        pillars_passed = sum([p1_pass, p2_pass, p3_pass, p4_pass])
        if pillars_passed >= 3 and p1_pass and p2_pass:
            confidence = min(0.95, 0.55 + 0.05 * pillars_passed + (adx / 200.0) + (spread / 200.0))
            verdict = "AFFIRMATIVE_LONG" if is_long else "AFFIRMATIVE_SHORT"
            return {
                **base_result,
                "verdict": verdict,
                "confidence_score": round(confidence, 2),
                "mathematical_reasoning": (
                    f"Deterministic 4-pillar pass ({pillars_passed}/4): +DI={p_di:.1f}, -DI={m_di:.1f}, "
                    f"ADX={adx:.1f}, spread={spread:.1f}, pivot P={pivot_p}, buy_ratio={buy_ratio:.1f}%."
                ),
            }

        return {
            **base_result,
            "verdict": "NO_TRADE_WAIT",
            "confidence_score": 0.50,
            "mathematical_reasoning": (
                f"Insufficient pillar alignment ({pillars_passed}/4 passed): "
                f"P1={base_result['pillar_1_dmi']}, P2={base_result['pillar_2_pivots']}, "
                f"P3={base_result['pillar_3_volume']}, P4={base_result['pillar_4_order_flow']}."
            ),
        }


gemini_copilot = GeminiCopilot()

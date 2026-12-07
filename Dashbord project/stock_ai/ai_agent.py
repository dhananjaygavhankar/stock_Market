"""
Hybrid Tool-Using AI Stock Analyst Agent.
Supports:
  1. Google Gemini API (`google-genai` function calling / synthesis)
  2. Local Ollama (`http://localhost:11434/api/chat`) for 100% offline LLM reasoning
  3. Deterministic Quantitative Fallback when neither LLM backend is reachable

Operates in 3 modes matching user needs:
  - Analyze any user-supplied NSE/BSE stock
  - Analyze stocks in the user's broker portfolio (or custom holdings list)
  - Screen the NSE universe to recommend top rising/falling candidates
"""

import json
import logging
from typing import Dict, Any, List, Optional
import requests

from config.stock_ai_settings import stock_ai_settings
from stock_ai.data_provider import StockDataProvider, strip_exchange_suffix
from stock_ai.ml_predictor import StockMLPredictor

logger = logging.getLogger(__name__)


def check_ollama_status(base_url: Optional[str] = None) -> Dict[str, Any]:
    """Checks whether local Ollama is running and returns installed models."""
    url = (base_url or stock_ai_settings.OLLAMA_BASE_URL).rstrip("/")
    try:
        resp = requests.get(f"{url}/api/tags", timeout=1.5)
        if resp.status_code == 200:
            models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
            return {"available": True, "base_url": url, "models": models, "error": None}
        return {"available": False, "base_url": url, "models": [], "error": f"HTTP {resp.status_code}"}
    except Exception as exc:
        return {"available": False, "base_url": url, "models": [], "error": str(exc)}


class StockAnalystAgent:
    """
    Tool-calling AI Equity Research & Rise/Fall Prediction Agent.
    """

    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        gemini_model: Optional[str] = None,
        ollama_base_url: Optional[str] = None,
        ollama_model: Optional[str] = None,
    ):
        self.gemini_api_key = gemini_api_key if gemini_api_key is not None else stock_ai_settings.GEMINI_API_KEY
        self.gemini_model = gemini_model if gemini_model is not None else stock_ai_settings.GEMINI_MODEL
        self.ollama_base_url = (ollama_base_url if ollama_base_url is not None else stock_ai_settings.OLLAMA_BASE_URL).rstrip("/")
        self.ollama_model = ollama_model if ollama_model is not None else stock_ai_settings.OLLAMA_MODEL

        self.data_provider = StockDataProvider()
        self.predictor = StockMLPredictor(self.data_provider)

    # ------------------------------------------------------------------
    # Tool Methods (called directly by UI/CLI or as LLM tools)
    # ------------------------------------------------------------------

    def tool_analyze_stock(
        self,
        symbol: str,
        horizons: Optional[List[int]] = None,
        capital: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Full quantitative + walk-forward ML + fundamental + news bundle for a single stock."""
        horizons = horizons or stock_ai_settings.DEFAULT_HORIZONS
        ml_bundle = self.predictor.predict_multi_horizon(symbol=symbol, horizons=horizons, capital=capital)
        fundamentals = self.data_provider.fetch_fundamentals(symbol)
        news = self.data_provider.fetch_recent_news(symbol, limit=5)

        return {
            "symbol": strip_exchange_suffix(symbol),
            "technical_state": ml_bundle.get("technical_state", {}),
            "forecasts": ml_bundle.get("forecasts", {}),
            "fundamentals": fundamentals,
            "recent_news": news,
            "error": ml_bundle.get("error"),
        }

    def tool_analyze_portfolio(
        self,
        broker_name: Optional[str] = None,
        fallback_symbols: Optional[List[str]] = None,
        horizon_days: int = 10,
        capital: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Fetches active broker portfolio holdings/positions (or falls back to `fallback_symbols`),
        predicts rise/fall probabilities for each stock, and flags risks/opportunities.
        """
        port = self.data_provider.get_portfolio_holdings(broker_name=broker_name)
        holdings = port.get("holdings", [])

        symbols_to_scan: List[str] = [h["symbol"] for h in holdings]
        source_used = "broker_portfolio"
        if not symbols_to_scan and fallback_symbols:
            symbols_to_scan = [strip_exchange_suffix(s) for s in fallback_symbols if str(s).strip()]
            source_used = "user_portfolio_list"

        results: List[Dict[str, Any]] = []
        holding_map = {h["symbol"]: h for h in holdings}
        for sym in symbols_to_scan:
            pred = self.predictor.predict_horizon(sym, horizon_days=horizon_days, capital=capital)
            if pred.get("error"):
                results.append({"symbol": sym, "error": pred["error"]})
                continue
            h_meta = holding_map.get(sym, {})
            results.append({
                "symbol": sym,
                "quantity": h_meta.get("quantity"),
                "unrealized_pnl": h_meta.get("pnl"),
                "last_close": pred["last_close"],
                "predicted_signal": pred["predicted_signal"],
                "prob_rise_pct": pred["prob_rise_pct"],
                "prob_fall_pct": pred["prob_fall_pct"],
                "net_bullish_edge_pct": pred["net_bullish_edge_pct"],
                "wf_dir_accuracy_pct": pred["walk_forward_metrics"].get("directional_accuracy", 0.0),
                "expected_range": pred["expected_range"],
            })

        results.sort(key=lambda r: r.get("net_bullish_edge_pct", -999.0), reverse=True)
        return {
            "source": source_used,
            "broker_error": port.get("broker_error"),
            "horizon_days": horizon_days,
            "stocks": results,
        }

    def tool_screen_opportunities(
        self,
        universe: Optional[List[str]] = None,
        horizon_days: int = 10,
        bias: str = "RISE",
        min_prob_pct: float = 40.0,
        min_wf_accuracy_pct: float = 50.0,
        max_pe: Optional[float] = None,
        min_roe_pct: Optional[float] = None,
        top_n: int = 10,
        capital: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Screens an NSE stock universe for high-conviction rising or falling setups
        meeting ML probability, walk-forward accuracy, and optional valuation/ROE criteria.
        """
        tickers = universe or stock_ai_settings.SCREENER_UNIVERSE
        bias_norm = bias.upper().strip()
        candidates: List[Dict[str, Any]] = []
        scanned = 0

        for sym in tickers:
            pred = self.predictor.predict_horizon(sym, horizon_days=horizon_days, capital=capital)
            if pred.get("error"):
                continue
            scanned += 1
            wf_acc = float(pred["walk_forward_metrics"].get("directional_accuracy", 0.0))
            if wf_acc < min_wf_accuracy_pct:
                continue

            target_prob = pred["prob_rise_pct"] if bias_norm == "RISE" else pred["prob_fall_pct"]
            if target_prob < min_prob_pct:
                continue

            fund = self.data_provider.fetch_fundamentals(sym)
            pe = fund.get("trailing_pe")
            roe = fund.get("roe_pct")
            if max_pe is not None and pe is not None and pe > max_pe:
                continue
            if min_roe_pct is not None and roe is not None and roe < min_roe_pct:
                continue

            candidates.append({
                "symbol": pred["symbol"],
                "sector": fund.get("sector", "Unknown"),
                "last_close": pred["last_close"],
                "predicted_signal": pred["predicted_signal"],
                "prob_rise_pct": pred["prob_rise_pct"],
                "prob_fall_pct": pred["prob_fall_pct"],
                "net_bullish_edge_pct": pred["net_bullish_edge_pct"],
                "wf_dir_accuracy_pct": wf_acc,
                "trailing_pe": round(pe, 2) if pe else None,
                "roe_pct": roe,
                "expected_range": pred["expected_range"],
                "top_driver": pred["top_drivers"][0] if pred.get("top_drivers") else None,
            })

        sort_key = (lambda x: x["prob_rise_pct"]) if bias_norm == "RISE" else (lambda x: x["prob_fall_pct"])
        candidates.sort(key=sort_key, reverse=True)

        return {
            "bias": bias_norm,
            "horizon_days": horizon_days,
            "scanned_count": scanned,
            "matched_count": len(candidates),
            "top_candidates": candidates[:top_n],
        }

    # ------------------------------------------------------------------
    # LLM Synthesis (Gemini API / Local Ollama / Deterministic Fallback)
    # ------------------------------------------------------------------

    @staticmethod
    def _build_analyst_prompt(analysis_bundle: Dict[str, Any], user_question: Optional[str] = None) -> str:
        compact_json = json.dumps(analysis_bundle, indent=2, default=str)[:14000]
        extra_q = f"\nUser Specific Question: {user_question}" if user_question else ""
        return f"""
You are a Senior Indian Equity Quantitative Research Analyst.
Analyze the following verified Python ML walk-forward prediction, technical indicators, fundamentals, and recent news.
STRICT RULES:
- Cite ONLY numbers and facts present in the JSON data below. Never invent prices, ratios, or future guarantees.
- Clearly state probabilities (P(Rise), P(Neutral), P(Fall)) and out-of-sample walk-forward accuracy/AUC caveats.
- Provide a balanced Bull Case, Bear Case, Key Catalysts/Risks, Invalidation / Stop-Loss price, and Actionable Stance (advisory only).
{extra_q}

DATA BUNDLE:
{compact_json}
"""

    def _synthesize_with_gemini(self, prompt: str) -> Dict[str, Any]:
        if not self.gemini_api_key:
            return {"ok": False, "error": "GEMINI_API_KEY not set"}
        try:
            from google import genai
            client = genai.Client(api_key=self.gemini_api_key)
        except Exception as exc:
            logger.warning("Gemini client init failed: %s", exc)
            return {"ok": False, "error": str(exc)}

        candidates = [self.gemini_model] + [
            m for m in stock_ai_settings.GEMINI_FALLBACK_MODELS if m != self.gemini_model
        ]
        last_err = "Unknown error"
        for model_name in candidates:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                text = (resp.text or "").strip()
                if text:
                    return {"ok": True, "text": text, "backend": f"gemini:{model_name}"}
                last_err = f"{model_name} returned empty response"
            except Exception as exc:
                last_err = f"{model_name}: {exc}"
                logger.warning("Gemini synthesis failed on %s: %s", model_name, exc)
                if "NOT_FOUND" not in str(exc) and "404" not in str(exc):
                    break

        return {"ok": False, "error": last_err}

    def _synthesize_with_ollama(self, prompt: str) -> Dict[str, Any]:
        status = check_ollama_status(self.ollama_base_url)
        if not status["available"]:
            return {"ok": False, "error": f"Ollama unavailable at {self.ollama_base_url}: {status['error']}"}

        installed = status.get("models", [])
        model_to_use = self.ollama_model
        if installed and model_to_use not in installed:
            model_to_use = installed[0]

        try:
            resp = requests.post(
                f"{self.ollama_base_url}/api/chat",
                json={
                    "model": model_to_use,
                    "messages": [
                        {"role": "system", "content": "You are a disciplined Indian Equity Quantitative Research Analyst."},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                },
                timeout=90,
            )
            if resp.status_code != 200:
                return {"ok": False, "error": f"Ollama HTTP {resp.status_code}: {resp.text[:200]}"}
            content = resp.json().get("message", {}).get("content", "").strip()
            if not content:
                return {"ok": False, "error": "Ollama returned empty response"}
            return {"ok": True, "text": content, "backend": f"ollama:{model_to_use}"}
        except Exception as exc:
            logger.warning("Ollama synthesis failed: %s", exc)
            return {"ok": False, "error": str(exc)}

    @staticmethod
    def _deterministic_synthesis(analysis_bundle: Dict[str, Any]) -> str:
        """Clean non-LLM fallback summary directly from verified ML + technical metrics."""
        if "top_candidates" in analysis_bundle:
            lines = [
                f"### Screener Summary ({analysis_bundle.get('bias')} | {analysis_bundle.get('horizon_days')}d Horizon)",
                f"Scanned `{analysis_bundle.get('scanned_count', 0)}` stocks; matched `{analysis_bundle.get('matched_count', 0)}` setups.",
                "",
            ]
            for c in analysis_bundle.get("top_candidates", [])[:5]:
                lines.append(
                    f"- **{c['symbol']}** (₹{c['last_close']}): `{c['predicted_signal']}` | "
                    f"Rise `{c['prob_rise_pct']}%` vs Fall `{c['prob_fall_pct']}%` | "
                    f"WF Dir Acc `{c['wf_dir_accuracy_pct']}%` | PE `{c.get('trailing_pe')}` | ROE `{c.get('roe_pct')}%`"
                )
            return "\n".join(lines)

        if "stocks" in analysis_bundle:
            lines = [f"### Portfolio Analysis ({analysis_bundle.get('horizon_days')}d Horizon)", ""]
            for s in analysis_bundle.get("stocks", []):
                if s.get("error"):
                    lines.append(f"- **{s['symbol']}**: Error — {s['error']}")
                else:
                    lines.append(
                        f"- **{s['symbol']}** (₹{s['last_close']}): `{s['predicted_signal']}` | "
                        f"Rise `{s['prob_rise_pct']}%` / Fall `{s['prob_fall_pct']}%` | "
                        f"WF Acc `{s['wf_dir_accuracy_pct']}%`"
                    )
            return "\n".join(lines)

        sym = analysis_bundle.get("symbol", "UNKNOWN")
        tech = analysis_bundle.get("technical_state", {})
        forecasts = analysis_bundle.get("forecasts", {})
        fund = analysis_bundle.get("fundamentals", {})

        lines = [
            f"### Deterministic Quantitative Analysis: {sym} (₹{tech.get('last_close', 'N/A')})",
            f"- **Technical Regime**: `{tech.get('regime')}` | ADX(14): `{tech.get('adx_14')}` | RSI(14): `{tech.get('rsi_14')}` | 20d RS vs Nifty: `{tech.get('rs_20d_vs_nifty_pct')}%`",
            f"- **Fundamentals**: PE `{fund.get('trailing_pe')}` | ROE `{fund.get('roe_pct')}%` | Debt/Eq `{fund.get('debt_to_equity')}` | Sector: `{fund.get('sector')}`",
            "",
            "**Walk-Forward ML Forecasts:**",
        ]
        for hk, f in forecasts.items():
            if f.get("error"):
                lines.append(f"- `{hk}`: {f['error']}")
                continue
            wf = f.get("walk_forward_metrics", {})
            rng = f.get("expected_range", {})
            lines.append(
                f"- **{hk}**: `{f['predicted_signal']}` | P(Rise) `{f['prob_rise_pct']}%`, "
                f"P(Neutral) `{f['prob_neutral_pct']}%`, P(Fall) `{f['prob_fall_pct']}%` | "
                f"Expected Range: ₹{rng.get('low')}–₹{rng.get('high')} | "
                f"WF Dir Acc `{wf.get('directional_accuracy')}%` (AUC `{wf.get('rise_vs_fall_auc')}`)"
            )
        lines.append("\n*Note: Advisory statistical forecast only; verify risk sizing and invalidation before any trade.*")
        return "\n".join(lines)

    def synthesize_report(
        self,
        analysis_bundle: Dict[str, Any],
        preferred_backend: str = "auto",
        user_question: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generates natural-language analyst commentary using preferred LLM backend (`auto` | `gemini` | `ollama` | `deterministic`).
        """
        mode = (preferred_backend or stock_ai_settings.AI_BACKEND).lower().strip()
        prompt = self._build_analyst_prompt(analysis_bundle, user_question=user_question)
        errors: List[str] = []

        if mode in ("auto", "gemini"):
            res = self._synthesize_with_gemini(prompt)
            if res.get("ok"):
                return {"report_markdown": res["text"], "backend_used": res["backend"], "errors": errors}
            errors.append(f"Gemini: {res.get('error')}")
            if mode == "gemini":
                return {
                    "report_markdown": self._deterministic_synthesis(analysis_bundle),
                    "backend_used": "deterministic_fallback",
                    "errors": errors,
                }

        if mode in ("auto", "ollama"):
            res = self._synthesize_with_ollama(prompt)
            if res.get("ok"):
                return {"report_markdown": res["text"], "backend_used": res["backend"], "errors": errors}
            errors.append(f"Ollama: {res.get('error')}")

        return {
            "report_markdown": self._deterministic_synthesis(analysis_bundle),
            "backend_used": "deterministic_fallback" if mode != "deterministic" else "deterministic",
            "errors": errors,
        }

    def analyze_stock_with_ai(
        self,
        symbol: str,
        horizons: Optional[List[int]] = None,
        capital: Optional[float] = None,
        preferred_backend: str = "auto",
        user_question: Optional[str] = None,
    ) -> Dict[str, Any]:
        """End-to-end single-stock ML + fundamentals + LLM synthesis."""
        bundle = self.tool_analyze_stock(symbol=symbol, horizons=horizons, capital=capital)
        if bundle.get("error"):
            return {"bundle": bundle, "synthesis": {"report_markdown": f"Error: {bundle['error']}", "backend_used": "none", "errors": [bundle["error"]]}}
        synthesis = self.synthesize_report(bundle, preferred_backend=preferred_backend, user_question=user_question)
        return {"bundle": bundle, "synthesis": synthesis}

"""
Multi-Source Stock Data Provider for NSE/BSE Equities, Benchmarks, Fundamentals, News, and Broker Holdings.
"""

import logging
import time
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import yfinance as yf

from core.quant_bridge import DataValidator, IST_TZ
from integrations.broker_factory import get_active_broker

logger = logging.getLogger(__name__)


def to_yahoo_equity_symbol(symbol: str, default_exchange: str = "NSE") -> str:
    """Normalizes NSE/BSE equity or index ticker to Yahoo Finance format."""
    raw = symbol.strip().upper()
    if raw in ("NIFTY 50", "NIFTY", "^NSEI"):
        return "^NSEI"
    if raw in ("NIFTY BANK", "BANKNIFTY", "^NSEBANK"):
        return "^NSEBANK"
    if raw in ("INDIA VIX", "INDIAVIX", "^INDIAVIX"):
        return "^INDIAVIX"
    if raw in ("SENSEX", "^BSESN"):
        return "^BSESN"
    if raw.startswith("BSE:"):
        clean = raw.split(":", 1)[1].strip()
        return clean if clean.endswith(".BO") else f"{clean}.BO"
    if raw.startswith("NSE:"):
        clean = raw.split(":", 1)[1].strip()
        return clean if clean.endswith(".NS") else f"{clean}.NS"
    if raw.endswith((".NS", ".BO")) or raw.startswith("^") or "=" in raw or "-" in raw:
        return raw
    suffix = ".BO" if default_exchange.upper() == "BSE" else ".NS"
    return f"{raw}{suffix}"


def strip_exchange_suffix(symbol: str) -> str:
    """Returns clean display ticker without NSE:/BSE:/suffix."""
    s = symbol.strip().upper()
    for prefix in ("NSE:", "BSE:"):
        if s.startswith(prefix):
            s = s[len(prefix):]
    for suffix in (".NS", ".BO"):
        if s.endswith(suffix):
            s = s[:-len(suffix)]
    return s


def _normalize_yf_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Flattens MultiIndex columns if present and standardizes OHLCV columns in IST."""
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [c[0] if isinstance(c, tuple) else c for c in out.columns]
    out.columns = [str(c).strip().lower() for c in out.columns]

    keep = [c for c in ("open", "high", "low", "close", "volume") if c in out.columns]
    if len(keep) < 5:
        return pd.DataFrame()
    out = out[keep].dropna(subset=["open", "high", "low", "close"])
    if out.empty:
        return out

    idx = pd.to_datetime(out.index)
    if idx.tz is None:
        idx = idx.tz_localize(IST_TZ)
    else:
        idx = idx.tz_convert(IST_TZ)
    out.index = idx
    out.index.name = "timestamp"
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


class StockDataProvider:
    """
    Fetches and caches daily OHLCV, Nifty 50 / India VIX context, company fundamentals,
    recent news, and broker demat holdings.
    """

    def __init__(self, cache_ttl_seconds: int = 900):
        self.cache_ttl_seconds = cache_ttl_seconds
        self._ohlcv_cache: Dict[Tuple[str, str], Tuple[float, pd.DataFrame]] = {}
        self._info_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        self.validator = DataValidator(instrument_type="NSE_EQUITY", enforce_session=True)

    def fetch_daily_ohlcv(
        self,
        symbol: str,
        period: str = "5y",
        validate: bool = True,
    ) -> pd.DataFrame:
        """Fetches daily OHLCV bars for an NSE/BSE ticker or index."""
        yf_sym = to_yahoo_equity_symbol(symbol)
        cache_key = (yf_sym, period)
        now = time.time()

        if cache_key in self._ohlcv_cache:
            ts, cached_df = self._ohlcv_cache[cache_key]
            if (now - ts) < self.cache_ttl_seconds and not cached_df.empty:
                return cached_df.copy()

        try:
            ticker = yf.Ticker(yf_sym)
            raw = ticker.history(period=period, interval="1d", auto_adjust=True)
        except Exception as exc:
            logger.warning("Failed to download OHLCV for %s: %s", yf_sym, exc)
            return pd.DataFrame()
        norm = _normalize_yf_ohlcv(raw)
        if norm.empty:
            return norm

        if validate and not yf_sym.startswith("^"):
            try:
                clean, _ = self.validator.validate_ohlcv(norm, drop_incomplete=False, enforce_session=True)
                norm = clean
            except Exception as exc:
                logger.warning("Validation warning for %s: %s", yf_sym, exc)

        self._ohlcv_cache[cache_key] = (now, norm)
        return norm.copy()

    def fetch_market_context(self, period: str = "5y") -> Dict[str, pd.DataFrame]:
        """Fetches benchmark Nifty 50 (^NSEI) and India VIX (^INDIAVIX) daily history."""
        nifty = self.fetch_daily_ohlcv("^NSEI", period=period, validate=False)
        vix = self.fetch_daily_ohlcv("^INDIAVIX", period=period, validate=False)
        return {"nifty": nifty, "vix": vix}

    def fetch_fundamentals(self, symbol: str) -> Dict[str, Any]:
        """Fetches company valuation, profitability, leverage, and analyst metrics from Yahoo Finance."""
        yf_sym = to_yahoo_equity_symbol(symbol)
        now = time.time()
        if yf_sym in self._info_cache:
            ts, cached = self._info_cache[yf_sym]
            if (now - ts) < self.cache_ttl_seconds:
                return dict(cached)

        try:
            info = yf.Ticker(yf_sym).info or {}
            fundamentals = {
                "symbol": strip_exchange_suffix(yf_sym),
                "yahoo_ticker": yf_sym,
                "company_name": info.get("shortName") or info.get("longName") or strip_exchange_suffix(yf_sym),
                "sector": info.get("sector", "Unknown"),
                "industry": info.get("industry", "Unknown"),
                "current_price": info.get("currentPrice") or info.get("regularMarketPrice"),
                "market_cap_cr": round(info["marketCap"] / 1e7, 2) if info.get("marketCap") else None,
                "trailing_pe": info.get("trailingPE"),
                "forward_pe": info.get("forwardPE"),
                "price_to_book": info.get("priceToBook"),
                "roe_pct": round(info["returnOnEquity"] * 100.0, 2) if info.get("returnOnEquity") is not None else None,
                "debt_to_equity": info.get("debtToEquity"),
                "profit_margin_pct": round(info["profitMargins"] * 100.0, 2) if info.get("profitMargins") is not None else None,
                "operating_margin_pct": round(info["operatingMargins"] * 100.0, 2) if info.get("operatingMargins") is not None else None,
                "revenue_growth_pct": round(info["revenueGrowth"] * 100.0, 2) if info.get("revenueGrowth") is not None else None,
                "earnings_growth_pct": round(info["earningsGrowth"] * 100.0, 2) if info.get("earningsGrowth") is not None else None,
                "dividend_yield_pct": round(info["dividendYield"] * 100.0, 2) if info.get("dividendYield") is not None else None,
                "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
                "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
                "beta": info.get("beta"),
                "analyst_recommendation": info.get("recommendationKey"),
                "target_mean_price": info.get("targetMeanPrice"),
            }
            self._info_cache[yf_sym] = (now, fundamentals)
            return fundamentals
        except Exception as exc:
            logger.warning("Failed to fetch fundamentals for %s: %s", yf_sym, exc)
            return {
                "symbol": strip_exchange_suffix(yf_sym),
                "yahoo_ticker": yf_sym,
                "error": str(exc),
            }

    def fetch_recent_news(self, symbol: str, limit: int = 6) -> List[Dict[str, str]]:
        """Fetches recent news headlines for the stock via yfinance."""
        yf_sym = to_yahoo_equity_symbol(symbol)
        headlines: List[Dict[str, str]] = []
        try:
            items = yf.Ticker(yf_sym).news or []
            for item in items[:limit]:
                if not isinstance(item, dict):
                    continue
                content = item.get("content") if isinstance(item.get("content"), dict) else item
                title = content.get("title") or item.get("title")
                if not title:
                    continue
                provider = content.get("provider")
                publisher = (
                    provider.get("displayName") if isinstance(provider, dict) else item.get("publisher", "")
                )
                canonical = content.get("canonicalUrl")
                url = canonical.get("url") if isinstance(canonical, dict) else item.get("link", "")
                pub_date = content.get("pubDate") or item.get("providerPublishTime") or ""
                headlines.append({
                    "title": str(title),
                    "publisher": str(publisher or ""),
                    "published_at": str(pub_date),
                    "url": str(url or ""),
                })
        except Exception as exc:
            logger.debug("News fetch failed for %s: %s", yf_sym, exc)
        return headlines

    @staticmethod
    def get_portfolio_holdings(broker_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Queries active broker for demat holdings and open NSE/BSE positions.
        Filters out currency futures unless explicitly equity-like.
        """
        broker = get_active_broker(broker_name)
        holdings = broker.get_holdings() or []
        positions = broker.get_positions() or {}
        net_positions = positions.get("net", []) if isinstance(positions, dict) else []

        equity_symbols: List[Dict[str, Any]] = []
        seen = set()

        for h in holdings:
            sym = str(h.get("tradingsymbol", "")).strip().upper()
            ex = str(h.get("exchange", "NSE")).strip().upper()
            qty = int(h.get("quantity", 0) or 0) + int(h.get("t1_quantity", 0) or 0)
            if sym and ex in ("NSE", "BSE") and qty > 0 and sym not in seen:
                seen.add(sym)
                equity_symbols.append({
                    "symbol": sym,
                    "exchange": ex,
                    "quantity": qty,
                    "avg_price": float(h.get("average_price", 0.0) or 0.0),
                    "pnl": float(h.get("pnl", 0.0) or 0.0),
                    "source": "demat_holding",
                })

        for p in net_positions:
            sym = str(p.get("tradingsymbol", "")).strip().upper()
            ex = str(p.get("exchange", "NSE")).strip().upper()
            qty = int(p.get("quantity", 0) or 0)
            if sym and ex in ("NSE", "BSE") and qty != 0 and sym not in seen:
                seen.add(sym)
                equity_symbols.append({
                    "symbol": sym,
                    "exchange": ex,
                    "quantity": qty,
                    "avg_price": float(p.get("average_price", 0.0) or 0.0),
                    "pnl": float(p.get("pnl", 0.0) or 0.0),
                    "source": "open_position",
                })

        return {
            "holdings": equity_symbols,
            "broker_error": getattr(broker, "get_last_error", lambda: None)(),
            "count": len(equity_symbols),
        }

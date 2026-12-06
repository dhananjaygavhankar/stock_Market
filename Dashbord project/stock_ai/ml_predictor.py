"""
Walk-Forward Machine Learning Stock Rise/Fall Predictor.
Trains a calibrated 3-model ensemble (LogisticRegression + HistGradientBoosting + LightGBM)
using embargoed TimeSeriesSplit (gap = horizon_days) to eliminate lookahead leakage.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

try:
    from lightgbm import LGBMClassifier
    HAS_LGBM = True
except Exception:
    HAS_LGBM = False

from config.stock_ai_settings import stock_ai_settings
from core.quant_bridge import EquityRiskEngine, EquitySpecs
from stock_ai.data_provider import StockDataProvider, strip_exchange_suffix
from stock_ai.feature_engine import FEATURE_COLUMNS, StockFeatureEngine

logger = logging.getLogger(__name__)

CLASS_LABELS = {0: "FALL", 1: "NEUTRAL", 2: "RISE"}


def _align_proba(model, X: pd.DataFrame) -> np.ndarray:
    """Aligns predict_proba output onto fixed [0=FALL, 1=NEUTRAL, 2=RISE] columns."""
    raw = model.predict_proba(X)
    out = np.zeros((len(X), 3), dtype=float)
    for col_idx, cls_val in enumerate(model.classes_):
        cls_int = int(cls_val)
        if 0 <= cls_int <= 2:
            out[:, cls_int] = raw[:, col_idx]
    row_sums = out.sum(axis=1, keepdims=True)
    row_sums = np.where(row_sums == 0, 1.0, row_sums)
    return out / row_sums


class StockMLPredictor:
    """
    Per-stock walk-forward ensemble predictor for forward N-day rise/fall probabilities.
    """

    def __init__(self, data_provider: Optional[StockDataProvider] = None):
        self.data_provider = data_provider or StockDataProvider()

    @staticmethod
    def _build_models() -> List[Tuple[str, Any, float]]:
        models: List[Tuple[str, Any, float]] = [
            (
                "logreg",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    ("clf", LogisticRegression(C=0.4, max_iter=1000, class_weight="balanced", random_state=42)),
                ]),
                0.30,
            ),
            (
                "hist_gb",
                HistGradientBoostingClassifier(
                    max_iter=140,
                    max_depth=4,
                    learning_rate=0.05,
                    l2_regularization=1.0,
                    min_samples_leaf=20,
                    random_state=42,
                ),
                0.35 if HAS_LGBM else 0.70,
            ),
        ]
        if HAS_LGBM:
            models.append((
                "lgbm",
                LGBMClassifier(
                    n_estimators=140,
                    max_depth=4,
                    num_leaves=15,
                    learning_rate=0.05,
                    subsample=0.8,
                    colsample_bytree=0.8,
                    min_child_samples=20,
                    class_weight="balanced",
                    random_state=42,
                    verbosity=-1,
                ),
                0.35,
            ))
        return models

    def _fit_and_predict_proba(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_eval: pd.DataFrame,
    ) -> Tuple[np.ndarray, List[Tuple[str, Any, float]]]:
        """Fits ensemble members on training fold and returns blended [P(FALL), P(NEUTRAL), P(RISE)]."""
        if y_train.nunique() < 2:
            prior = np.full((len(X_eval), 3), 0.3333)
            return prior, []

        blended = np.zeros((len(X_eval), 3), dtype=float)
        weight_sum = 0.0
        fitted_models: List[Tuple[str, Any, float]] = []

        for name, model, weight in self._build_models():
            try:
                model.fit(X_train, y_train)
                proba = _align_proba(model, X_eval)
                blended += weight * proba
                weight_sum += weight
                fitted_models.append((name, model, weight))
            except Exception as exc:
                logger.debug("Model %s skipped during fit: %s", name, exc)

        if weight_sum == 0:
            return np.full((len(X_eval), 3), 0.3333), []
        return blended / weight_sum, fitted_models

    def _walk_forward_validate(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        fwd_ret: pd.Series,
        horizon_days: int,
    ) -> Dict[str, Any]:
        """
        Runs embargoed TimeSeriesSplit validation (gap = horizon_days) to measure true out-of-sample skill.
        """
        n_samples = len(X)
        if n_samples < max(160, horizon_days * 4):
            return {
                "folds": 0,
                "oos_samples": 0,
                "overall_accuracy": 0.0,
                "directional_accuracy": 0.0,
                "directional_coverage_pct": 0.0,
                "rise_vs_fall_auc": 0.5,
                "brier_score": 0.67,
                "oos_strategy_return_pct": 0.0,
                "oos_buy_hold_return_pct": 0.0,
            }

        n_splits = min(5, max(3, n_samples // 180))
        tscv = TimeSeriesSplit(n_splits=n_splits, gap=horizon_days)

        oof_probs: List[np.ndarray] = []
        oof_true: List[np.ndarray] = []
        oof_rets: List[np.ndarray] = []

        for train_idx, test_idx in tscv.split(X):
            if len(train_idx) < 80 or len(test_idx) < 20:
                continue
            X_tr, y_tr = X.iloc[train_idx], y.iloc[train_idx]
            X_te, y_te = X.iloc[test_idx], y.iloc[test_idx]
            probs, _ = self._fit_and_predict_proba(X_tr, y_tr, X_te)
            oof_probs.append(probs)
            oof_true.append(y_te.values)
            oof_rets.append(fwd_ret.iloc[test_idx].values)

        if not oof_probs:
            return {
                "folds": 0,
                "oos_samples": 0,
                "overall_accuracy": 0.0,
                "directional_accuracy": 0.0,
                "directional_coverage_pct": 0.0,
                "rise_vs_fall_auc": 0.5,
                "brier_score": 0.67,
                "oos_strategy_return_pct": 0.0,
                "oos_buy_hold_return_pct": 0.0,
            }

        probs_all = np.vstack(oof_probs)
        y_all = np.concatenate(oof_true)
        ret_all = np.concatenate(oof_rets)

        pred_cls = np.argmax(probs_all, axis=1)
        overall_acc = float(accuracy_score(y_all, pred_cls))

        # Directional accuracy on confident rise/fall signals (|P(Rise) - P(Fall)| >= 0.08)
        edge = probs_all[:, 2] - probs_all[:, 0]
        dir_mask = np.abs(edge) >= 0.08
        if dir_mask.sum() >= 10:
            dir_pred_up = edge[dir_mask] > 0
            dir_actual_up = ret_all[dir_mask] > 0
            dir_acc = float((dir_pred_up == dir_actual_up).mean())
            coverage = float(dir_mask.mean() * 100.0)
        else:
            dir_pred_up = probs_all[:, 2] >= probs_all[:, 0]
            dir_actual_up = ret_all > 0
            dir_acc = float((dir_pred_up == dir_actual_up).mean())
            coverage = 100.0

        # Binary AUC on decisive RISE (2) vs FALL (0) observations
        rf_mask = (y_all == 0) | (y_all == 2)
        auc = 0.5
        if rf_mask.sum() >= 20 and len(np.unique(y_all[rf_mask])) == 2:
            y_rf = (y_all[rf_mask] == 2).astype(int)
            p_rf = probs_all[rf_mask, 2] / np.where(
                (probs_all[rf_mask, 0] + probs_all[rf_mask, 2]) == 0,
                1.0,
                probs_all[rf_mask, 0] + probs_all[rf_mask, 2],
            )
            try:
                auc = float(roc_auc_score(y_rf, p_rf))
            except Exception:
                auc = 0.5

        # Multiclass Brier score
        y_onehot = np.eye(3)[y_all]
        brier = float(np.mean(np.sum((probs_all - y_onehot) ** 2, axis=1)))

        # Non-overlapping horizon-stepped OOS strategy simulation (long when edge >= 0.08, 0.25% round-trip friction)
        step = max(1, horizon_days)
        sampled_indices = np.arange(0, len(ret_all), step)
        strat_rets = []
        bh_rets = []
        for idx in sampled_indices:
            bh_rets.append(ret_all[idx])
            if edge[idx] >= 0.08:
                strat_rets.append(ret_all[idx] - 0.0025)
            else:
                strat_rets.append(0.0)

        strat_cum = float((np.prod(1.0 + np.array(strat_rets)) - 1.0) * 100.0) if strat_rets else 0.0
        bh_cum = float((np.prod(1.0 + np.array(bh_rets)) - 1.0) * 100.0) if bh_rets else 0.0

        return {
            "folds": len(oof_probs),
            "oos_samples": int(len(y_all)),
            "overall_accuracy": round(overall_acc * 100.0, 2),
            "directional_accuracy": round(dir_acc * 100.0, 2),
            "directional_coverage_pct": round(coverage, 1),
            "rise_vs_fall_auc": round(auc, 3),
            "brier_score": round(brier, 3),
            "oos_strategy_return_pct": round(strat_cum, 2),
            "oos_buy_hold_return_pct": round(bh_cum, 2),
        }

    @staticmethod
    def _extract_top_drivers(
        fitted_models: List[Tuple[str, Any, float]],
        X_train: pd.DataFrame,
        latest_row: pd.DataFrame,
        top_n: int = 5,
    ) -> List[Dict[str, Any]]:
        """Computes interpretable top feature drivers for the current prediction."""
        importances = np.zeros(len(FEATURE_COLUMNS), dtype=float)
        count = 0
        logreg_signs = np.zeros(len(FEATURE_COLUMNS), dtype=float)

        for name, model, _ in fitted_models:
            if name == "lgbm" and hasattr(model, "feature_importances_"):
                imp = np.asarray(model.feature_importances_, dtype=float)
                if imp.sum() > 0:
                    importances += imp / imp.sum()
                    count += 1
            elif name == "logreg" and hasattr(model, "named_steps"):
                clf = model.named_steps.get("clf")
                if clf is not None and hasattr(clf, "coef_") and clf.coef_.shape[0] >= 3:
                    # Class 2 (RISE) minus Class 0 (FALL) linear weights
                    diff_coef = clf.coef_[2] - clf.coef_[0]
                    abs_c = np.abs(diff_coef)
                    if abs_c.sum() > 0:
                        importances += abs_c / abs_c.sum()
                        count += 1
                    logreg_signs = diff_coef

        if count > 0:
            importances /= count
        else:
            importances = np.ones(len(FEATURE_COLUMNS)) / len(FEATURE_COLUMNS)

        means = X_train.mean()
        stds = X_train.std().replace(0, 1.0)
        z_vals = ((latest_row.iloc[0] - means) / stds).fillna(0.0)

        top_idx = np.argsort(importances)[::-1][:top_n]
        drivers: List[Dict[str, Any]] = []
        for idx in top_idx:
            fname = FEATURE_COLUMNS[idx]
            val = float(latest_row.iloc[0][fname])
            z = float(z_vals[fname])
            sign = float(logreg_signs[idx]) * z
            impact = "BULLISH" if sign > 0.1 else ("BEARISH" if sign < -0.1 else "NEUTRAL")
            drivers.append({
                "feature": fname,
                "value": round(val, 3),
                "z_score": round(z, 2),
                "importance_pct": round(float(importances[idx]) * 100.0, 1),
                "impact": impact,
            })
        return drivers

    def predict_horizon(
        self,
        symbol: str,
        horizon_days: int = 10,
        period: str = "5y",
        capital: Optional[float] = None,
        use_cache: bool = True,
        feat_df: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """
        Trains walk-forward ML models for `symbol` and `horizon_days` and predicts forward rise/fall odds.
        """
        clean_sym = strip_exchange_suffix(symbol)
        if feat_df is None:
            stock_df = self.data_provider.fetch_daily_ohlcv(symbol, period=period)
            if stock_df.empty or len(stock_df) < 220:
                return {
                    "symbol": clean_sym,
                    "horizon_days": horizon_days,
                    "error": f"Insufficient historical data ({len(stock_df)} bars) for {clean_sym}. Need >= 220 trading days.",
                }
            ctx = self.data_provider.fetch_market_context(period=period)
            feat_df = StockFeatureEngine.build_features(stock_df, ctx["nifty"], ctx["vix"])

        if feat_df.empty or len(feat_df) < 200:
            return {"symbol": clean_sym, "horizon_days": horizon_days, "error": f"Insufficient feature rows for {clean_sym}."}

        latest_date = str(feat_df.index[-1].date())
        cache_file = stock_ai_settings.MODEL_CACHE_DIR / f"{clean_sym}_{horizon_days}d_{latest_date}.joblib"

        if use_cache and cache_file.exists():
            try:
                cached = joblib.load(cache_file)
                return cached
            except Exception:
                pass

        X, y, fwd_ret, thresh = StockFeatureEngine.build_horizon_targets(feat_df, horizon_days=horizon_days)
        if len(X) < 160:
            return {"symbol": clean_sym, "horizon_days": horizon_days, "error": f"Too few labeled samples ({len(X)}) for {clean_sym}."}

        latest_row = feat_df.iloc[[-1]][FEATURE_COLUMNS].ffill().fillna(0.0)
        wf_metrics = self._walk_forward_validate(X, y, fwd_ret, horizon_days)

        # Fit final model on all completed historical labeled bars (<= latest_date - horizon)
        probs, fitted_models = self._fit_and_predict_proba(X, y, latest_row)
        p_fall, p_neutral, p_rise = float(probs[0][0]), float(probs[0][1]), float(probs[0][2])
        net_edge = p_rise - p_fall

        if net_edge >= 0.08 and p_rise >= 0.36:
            signal = "BULLISH_RISE"
        elif net_edge <= -0.08 and p_fall >= 0.36:
            signal = "BEARISH_FALL"
        else:
            signal = "NEUTRAL_SIDEWAYS"

        last_close = float(feat_df["close"].iloc[-1])
        atr_val = float(feat_df["atr_14"].iloc[-1]) if pd.notna(feat_df["atr_14"].iloc[-1]) else last_close * 0.015
        atr_pct = float(feat_df["atr_pct"].iloc[-1]) if pd.notna(feat_df["atr_pct"].iloc[-1]) else 1.5
        horizon_vol_pct = atr_pct * np.sqrt(horizon_days)
        expected_low = round(last_close * (1.0 - horizon_vol_pct / 100.0), 2)
        expected_high = round(last_close * (1.0 + horizon_vol_pct / 100.0), 2)
        median_move_pct = round(net_edge * horizon_vol_pct, 2)
        expected_mid = round(last_close * (1.0 + median_move_pct / 100.0), 2)

        drivers = self._extract_top_drivers(fitted_models, X, latest_row, top_n=5)

        # Equity Risk Plan for bullish swing/positional setup
        cap = capital or stock_ai_settings.EQUITY_DEFAULT_CAPITAL
        eq_engine = EquityRiskEngine(EquitySpecs(symbol=clean_sym, exchange="NSE", tick_size=0.05, product="CNC"))
        sl_dist = max(atr_val * 1.5, last_close * 0.02)
        tgt_dist = max(atr_val * 2.5, last_close * 0.04)
        sizing = eq_engine.calculate_position_sizing(
            capital=cap,
            entry_price=last_close,
            stop_loss_price=max(0.05, last_close - sl_dist),
            target_price=last_close + tgt_dist,
            risk_pct_of_capital=stock_ai_settings.EQUITY_RISK_PCT,
        )

        result = {
            "symbol": clean_sym,
            "as_of_date": latest_date,
            "horizon_days": horizon_days,
            "last_close": round(last_close, 2),
            "predicted_signal": signal,
            "prob_rise_pct": round(p_rise * 100.0, 1),
            "prob_neutral_pct": round(p_neutral * 100.0, 1),
            "prob_fall_pct": round(p_fall * 100.0, 1),
            "net_bullish_edge_pct": round(net_edge * 100.0, 1),
            "move_threshold_pct": round(float(thresh.iloc[-1]) * 100.0, 2),
            "expected_range": {
                "low": expected_low,
                "mid": expected_mid,
                "high": expected_high,
                "expected_move_pct": median_move_pct,
            },
            "walk_forward_metrics": wf_metrics,
            "top_drivers": drivers,
            "training_samples": int(len(X)),
            "models_used": [m[0] for m in fitted_models],
            "equity_trade_plan": sizing,
        }

        if use_cache:
            try:
                joblib.dump(result, cache_file)
            except Exception as exc:
                logger.debug("Cache write skipped: %s", exc)

        return result

    def predict_multi_horizon(
        self,
        symbol: str,
        horizons: Optional[List[int]] = None,
        period: str = "5y",
        capital: Optional[float] = None,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        """Runs predictions across 5d, 10d, 20d horizons sharing one OHLCV + feature pass."""
        horizons = horizons or stock_ai_settings.DEFAULT_HORIZONS
        clean_sym = strip_exchange_suffix(symbol)

        stock_df = self.data_provider.fetch_daily_ohlcv(symbol, period=period)
        if stock_df.empty or len(stock_df) < 220:
            return {
                "symbol": clean_sym,
                "error": f"Insufficient historical data ({len(stock_df)} bars) for {clean_sym}. Need >= 220 trading days.",
            }
        ctx = self.data_provider.fetch_market_context(period=period)
        feat_df = StockFeatureEngine.build_features(stock_df, ctx["nifty"], ctx["vix"])
        tech_summary = StockFeatureEngine.summarize_technical_state(feat_df)

        forecasts: Dict[str, Any] = {}
        for h in horizons:
            forecasts[f"{h}d"] = self.predict_horizon(
                symbol=symbol,
                horizon_days=h,
                period=period,
                capital=capital,
                use_cache=use_cache,
                feat_df=feat_df,
            )

        return {
            "symbol": clean_sym,
            "technical_state": tech_summary,
            "forecasts": forecasts,
        }

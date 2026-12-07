# Python Quantitative Analytics Engine — Execution Guide & Deep Reference
## Gemini USDINR Trading Intelligence System (Version 4.0)

A modular, deterministic, timezone-aware (`Asia/Kolkata`), institutional-grade Python quantitative analytics library built strictly to fulfill the **Python Analytics Implementation Contract** and **Master System Prompt V4.0**.

> **Analytical Boundary Notice:** This Python engine is strictly analytical and diagnostic. It calculates indicators, evaluates strategies, audits monetary risk, persists observer/journal states, and runs historical validations. It **cannot independently authorize or submit live broker orders**. Live execution requires explicit per-ticket user approval through a separate Zerodha Kite MCP Execution Controller.

**Related Guides (Relative Links):**
- [Root Setup & Stock AI README](../README.md)
- [Dashboard, CLI & Stock AI Predictor README](../Dashbord%20project/README.md)
- [Master System Prompt V4.0](../GEMINI_USDINR_TRADING_INTELLIGENCE_SYSTEM_V4.md)
- [Package Exports (`__init__.py`)](__init__.py) | [Verification Suite (`test_engine.py`)](test_engine.py)

---

## Table of Contents

1. [System Architecture & 5-Engine Design](#1-system-architecture--5-engine-design)
2. [End-to-End Execution Pipeline (Step-by-Step)](#2-end-to-end-execution-pipeline-step-by-step)
3. [Deep Module-by-Module Technical Reference](#3-deep-module-by-module-technical-reference)
   - [3.1 `data_validation.py` — Session & Integrity Gate](#31-data_validationpy--session--integrity-gate)
   - [3.2 `candle_builder.py` — Multi-Timeframe Session Resampling](#32-candle_builderpy--multi-timeframe-session-resampling)
   - [3.3 `market_data.py` — Zero-Lookahead Point-in-Time Store](#33-market_datapy--zero-lookahead-point-in-time-store)
   - [3.4 `indicators.py` — Wilder & Standard Technical Math](#34-indicatorspy--wilder--standard-technical-math)
   - [3.5 `pivots.py` — Floor Pivots, CPR & Fibonacci Levels](#35-pivotspy--floor-pivots-cpr--fibonacci-levels)
   - [3.6 `avwap.py` — Event-Anchored VWAP & Volatility Bands](#36-avwappy--event-anchored-vwap--volatility-bands)
   - [3.7 `market_regime.py` — 8-State Multi-Timeframe Classifier](#37-market_regimepy--8-state-multi-timeframe-classifier)
   - [3.8 `strategy_engine.py` — 8 Canonical Strategies & Scoring Contract](#38-strategy_enginepy--8-canonical-strategies--scoring-contract)
   - [3.9 `risk_engine.py` — ₹6,000 Capital Protection & Friction Math](#39-risk_enginepy--6000-capital-protection--friction-math)
   - [3.10 `backtester.py` — Out-of-Sample & Walk-Forward Validation](#310-backtesterpy--out-of-sample--walk-forward-validation)
   - [3.11 `observer.py` — 17-State Lifecycle & Immutable Versioning](#311-observerpy--17-state-lifecycle--immutable-versioning)
   - [3.12 `trade_journal.py` — Trade Ledger & Daily/Weekly Circuit Breakers](#312-trade_journalpy--trade-ledger--dailyweekly-circuit-breakers)
4. [Practical Execution Workflows (Copy-Paste Examples)](#4-practical-execution-workflows-copy-paste-examples)
   - [Workflow A: Full Live / Point-in-Time Market Audit](#workflow-a-full-live--point-in-time-market-audit)
   - [Workflow B: Out-of-Sample Backtest & Walk-Forward Validation](#workflow-b-out-of-sample-backtest--walk-forward-validation)
   - [Workflow C: Paper Trading & Trade Journal Lifecycle](#workflow-c-paper-trading--trade-journal-lifecycle)
5. [7-Phase Production Activation Gates](#5-7-phase-production-activation-gates)
6. [Running the Verification Suite](#6-running-the-verification-suite)

---

## 1. System Architecture & 5-Engine Design

Master Prompt V4.0 separates decision intelligence into five decoupled engines. This Python package implements **Engines A, B, C, and D**, while maintaining a strict firewall ahead of **Engine E (Kite Execution Controller)**:

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ ENGINE A: MARKET DATA ENGINE                                                │
│  data_validation.py ──► candle_builder.py ──► market_data.py                │
│  (IST timestamps, session filter, incomplete bar removal, as_of guard)      │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ ENGINE B: PYTHON QUANTITATIVE ENGINE                                        │
│  indicators.py       pivots.py           avwap.py                           │
│  (Wilder ADX/RSI/ATR)(Floor/CPR/Fib)     (Session/Swing/Event AVWAP & SD)   │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ ENGINE C: STRATEGY INTELLIGENCE & RISK ENGINE                               │
│  market_regime.py ──► strategy_engine.py ──► risk_engine.py                 │
│  (8 Regimes)          (8 Strategies, 0-100)  (Charges, Slippage, ₹60 Gate)  │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ ENGINE D: OBSERVER, VALIDATION & PERSISTENT JOURNAL                         │
│  backtester.py        observer.py             trade_journal.py              │
│  (OOS & Walk-Forward) (17-State, Versions)    (SQLite Ledger, ₹100/₹200)    │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     ▼
                     [ EXPLICIT USER APPROVAL TICKET ]
                                     │
                                     ▼  (External / Separate Process Only)
┌─────────────────────────────────────────────────────────────────────────────┐
│ ENGINE E: ZERODHA KITE MCP EXECUTION CONTROLLER (NOT IN THIS PACKAGE)       │
│  Inspects schemas, verifies margin & duplicate orders, submits only         │
│  explicitly approved limit + SL orders, reconciles fills & protective stops.│
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. End-to-End Execution Pipeline (Step-by-Step)

Whenever a market evaluation cycle runs (either manually, on a 1H candle close, or inside a historical simulation), execution must proceed in this exact order:

1. **Ingest & Validate Raw Data (`data_validation.py`)**:
   - Localize/convert all timestamps to `Asia/Kolkata` (`IST_TZ`).
   - Enforce mathematical OHLCV invariants (`high >= max(open, close, low)`, `low <= min(open, close, high)`, `open/close > 0`, `volume >= 0`).
   - Filter out weekend or off-session ticks (`09:00–17:00 IST` for CDS currency derivatives).
   - Drop any unclosed/in-progress latest candle when `drop_incomplete=True`.
2. **Build Session-Aligned Timeframes (`candle_builder.py`)**:
   - Resample validated 1-minute data into `15M`, `1H`, `4H`, and `1D` bundles.
   - Intraday resampling anchors its `origin` to the exact exchange session start (`09:00 IST` for CDS) per trading day, producing clean 4H bars (`09:00–13:00` and `13:00–17:00`) and preventing overnight leakage.
   - Attach `close_timestamp` and `is_complete` to every bar.
3. **Serve Point-in-Time Snapshot (`market_data.py`)**:
   - Retrieve multi-timeframe bars via `get_multitimeframe_snapshot(as_of=...)`.
   - Filtering uses `close_timestamp <= as_of`, ensuring an intraday timestamp (e.g., `12:00 IST`) can **never** see that day's incomplete `1D` or `4H` bar.
4. **Compute Quantitative Indicators & Reference Levels (`indicators.py`, `pivots.py`, `avwap.py`)**:
   - Compute `EMA (20, 50, 200)`, Wilder `ADX(14)`/`+DI`/`-DI`, Wilder `RSI(14)`, Wilder `ATR(14)`, `MACD(12, 26, 9)`, `Volume SMA(20)`, `RVOL`, and `HV(20)`.
   - Compute previous completed session Floor Pivots and Central Pivot Range (`CPR`).
   - Compute Session VWAP and Swing-Anchored AVWAP with $\pm 1\sigma$ / $\pm 2\sigma$ bands.
5. **Classify Market Regime (`market_regime.py`)**:
   - Do **not** search for BUY/SELL signals blindly. Classify the environment first into one of the 8 regimes using `1D`, `4H`, `1H`, and `CPR` structure.
6. **Evaluate & Rank All 8 Strategies (`strategy_engine.py`)**:
   - Independently call `evaluate_all_strategies(...)`.
   - Score each valid candidate out of 100 across the 7 weighted evidence categories.
   - Output standardized strategy dictionaries (`null` for missing fields—never fabricated).
7. **Audit Monetary Risk & Capital Affordability (`risk_engine.py`)**:
   - Round entry, SL, and targets to `0.0025` tick multiples.
   - Compute Gross Risk + Transaction Costs (~₹33–35 round-trip) + 2-tick Slippage (₹5.00).
   - Run Mandatory Hard Gates: reject if Net Risk $> ₹60.00$, Margin $< \text{Required Margin}$, or Daily ($₹100$) / Weekly ($₹200$) loss limits would be breached.
8. **Update Observer Register & Versions (`observer.py`)**:
   - Register new qualifying setups (`SETUP-YYYYMMDD-HHMMSS-STRAT`) or append an immutable version row if price/score/status changed.
9. **Validate & Log (`backtester.py`, `trade_journal.py`)**:
   - Before live deployment, run out-of-sample backtests + walk-forward folds and log 30–50 paper trades in `trade_journal.db`.

---

## 3. Deep Module-by-Module Technical Reference

### 3.1 [`data_validation.py`](data_validation.py) — Session & Integrity Gate

* **Timezone**: Uses Python standard library `zoneinfo.ZoneInfo("Asia/Kolkata")` (`IST_TZ`). Naive timestamps are localized to IST; foreign timezones are converted to IST.
* **Supported Exchange Sessions (`SESSION_TIMINGS`)**:
  * `CDS`: `09:00` – `17:00` IST (Mon–Fri)
  * `NSE_EQUITY`: `09:15` – `15:30` IST (Mon–Fri)
  * `MCX`: `09:00` – `23:30` IST (Mon–Fri)
* **Integrity Checks**:
  * Deduplicates timestamps (`keep="last"`), sorts strictly ascending.
  * Prunes rows violating `high >= low`, `high >= open/close`, `low <= open/close`, `open/close > 0`, or `volume < 0`.
  * **Incomplete Candle Pruning**: Checks `current_time < latest_candle_time + timedelta(minutes=expected_timeframe_minutes)` and drops the active unclosed bar when `drop_incomplete=True`.
* **Key Symbols**: `DataValidator`, `DataValidationError`, `IST_TZ`, `SESSION_TIMINGS`.

### 3.2 [`candle_builder.py`](candle_builder.py) — Multi-Timeframe Session Resampling

* **Timeframe Mapping (`TIMEFRAME_MAP`)**:
  * `15M` (`15min`, 15 mins) — Entry refinement only
  * `1H` (`1h`, 60 mins) — Setup confirmation
  * `4H` (`4h`, 240 mins) — Positional trend & structure
  * `1D` (`1D`, 480 mins for CDS) — Major trend context
* **Why Session-Anchored Resampling Matters**:
  Standard pandas `resample("4h")` anchors to `00:00`, which wrongly splits a `09:00–17:00` CDS session into `08:00`, `12:00`, and a 1-hour stub at `16:00`. `CandleBuilder` groups by calendar date and sets `origin = pd.Timestamp.combine(date_val, session_start).tz_localize(IST_TZ)`, producing two exact 4-hour candles (`09:00–13:00` and `13:00–17:00`).
* **Completion Metadata**: Every resampled bar includes `close_timestamp` (`min(bar_open + tf_mins, session_end)`) and boolean `is_complete`.
* **Key Symbols**: `CandleBuilder.resample_to_timeframe()`, `CandleBuilder.build_multitimeframe_bundle()`.

### 3.3 [`market_data.py`](market_data.py) — Zero-Lookahead Point-in-Time Store

* **Data Ingestion**: `load_from_dataframe()`, `load_from_csv()`, `load_from_sqlite(db_path, table_name)`.
* **Zero-Lookahead Mechanism (`get_bars(timeframe, as_of=...)`)**:
  When `as_of` is supplied and `close_timestamp` exists, bars are filtered via `target_df["close_timestamp"] <= as_of_ist`. A `1D` candle opened at `09:00` only closes at `17:00`, so querying `get_bars("1D", as_of="... 12:00")` strictly returns prior days' completed candles only.
* **Key Symbols**: `MarketDataStore`, `get_multitimeframe_snapshot()`, `update_quote()`, `get_latest_quote()`.

### 3.4 [`indicators.py`](indicators.py) — Wilder & Standard Technical Math

All indicators are deterministic, vectorized, and computed without future values:

| Indicator | Exact Mathematical Formula | Output Columns |
| :--- | :--- | :--- |
| **Wilder Smoothing** | $S_t = \frac{S_{t-1}(N-1) + X_t}{N}$ (`ewm(alpha=1/N, adjust=False)`) | Used internally by ATR, DMI/ADX, RSI |
| **EMA** | Standard exponential moving average (`ewm(span=N, adjust=False)`) | `ema_20`, `ema_50`, `ema_200` |
| **ATR (14)** | $TR = \max(H-L, \|H-C_{t-1}\|, \|L-C_{t-1}\|)$, Wilder smoothed ($N=14$) | `atr_14`, `atr_pct` |
| **ADX / DMI (14)** | $+DM$, $-DM$, $TR$ Wilder smoothed $\rightarrow$ $+DI, -DI, DX \rightarrow$ Wilder smoothed $ADX$ | `plus_di`, `minus_di`, `adx`, `directional_spread`, `adx_slope` |
| **RSI (14)** | $\Delta C$ split into $U, D$, Wilder smoothed $\rightarrow 100 - \frac{100}{1 + AvgU/AvgD}$ | `rsi_14` |
| **MACD (12,26,9)** | $EMA_{12} - EMA_{26}$, Signal $= EMA_9(\text{MACD})$, Hist $= \text{MACD} - \text{Signal}$ | `macd_line`, `macd_signal`, `macd_hist` |
| **Volume & RVOL** | $SMA_{20}(\text{Vol})$, $\text{RVOL} = \text{Vol} / SMA_{20}$ (Expansion $\ge 1.2$, Contraction $< 0.7$) | `volume_sma_20`, `rvol`, `vol_expansion`, `vol_contraction` |
| **Volatility** | 20-period log-return $\sigma \times \sqrt{252} \times 100$; 100-period percentile rank | `hv_20`, `hv_percentile` |

* **Key Symbols**: `IndicatorEngine`, `calculate_all_indicators(df)`.

### 3.5 [`pivots.py`](pivots.py) — Floor Pivots, CPR & Fibonacci Levels

Computed exclusively from the **most recent completed** Daily (and optional Weekly) candle (`H, L, C`):

* **Classical Floor Pivots**:
  $$P = \frac{H + L + C}{3}, \quad R_1 = 2P - L, \quad S_1 = 2P - H$$
  $$R_2 = P + (H - L), \quad S_2 = P - (H - L), \quad R_3 = H + 2(P - L), \quad S_3 = L - 2(H - P)$$
* **Central Pivot Range (CPR)**:
  $$BC = \frac{H + L}{2}, \quad TC = 2P - BC, \quad \text{Width} = |TC - BC|, \quad \text{Width \%} = \frac{|TC - BC|}{P} \times 100$$
  * `NARROW_CPR_TRENDING`: Width % $< 0.05\%$ (signals potential breakout expansion)
  * `AVERAGE_CPR_NORMAL`: $0.05\% \le \text{Width \%} \le 0.15\%$
  * `WIDE_CPR_RANGEBOUND`: Width % $> 0.15\%$ (signals choppy/range conditions)
* **Key Symbols**: `PivotEngine.calculate_floor_pivots()`, `PivotEngine.calculate_cpr()`, `PivotEngine.calculate_fibonacci_pivots()`, `PivotEngine.get_latest_pivots()`.

### 3.6 [`avwap.py`](avwap.py) — Event-Anchored VWAP & Volatility Bands

$$\text{AVWAP}(t_0, T) = \frac{\sum_{t=t_0}^{T} TP_t \times V_t}{\sum_{t=t_0}^{T} V_t}, \quad TP_t = \frac{H_t + L_t + C_t}{3}$$

$$\sigma_T = \sqrt{\frac{\sum_{t=t_0}^{T} V_t (TP_t - \text{AVWAP}_t)^2}{\sum_{t=t_0}^{T} V_t}}$$

* **Supported Anchors**:
  * `calculate_session_vwap(df)`: Resets automatically each calendar day in IST.
  * `calculate_anchored_vwap(df, anchor_timestamp, calc_bands=True)`: Anchors to any event timestamp (RBI policy, US CPI, major breakout candle), returning `avwap`, `upper_1sd`, `lower_1sd`, `upper_2sd`, `lower_2sd`.
  * `calculate_swing_anchored_vwap(df, lookback=50, anchor_type="high"|"low")`: Dynamically finds the highest high or lowest low within `lookback` bars and anchors from there.
  * `get_avwap_metrics(price, avwap_val, avwap_prev)`: Computes exact distance in points/paise, percentage distance, slope, and relative position (`ABOVE_AVWAP`, `BELOW_AVWAP`, `AT_AVWAP`).

### 3.7 [`market_regime.py`](market_regime.py) — 8-State Multi-Timeframe Classifier

`MarketRegimeEngine.classify_regime(daily_indicators, four_hour_indicators, one_hour_indicators, cpr_info=None)` requires $\ge 20$ bars on Daily and 4H (otherwise cleanly returns `UNCERTAIN`) and evaluates a deterministic hierarchy across the 8 canonical regimes:

1. `STRONG_BULLISH_TREND`: 1D close > EMA 50, 4H EMA 20 > EMA 50, price > 4H EMA 20, $+DI > -DI$ on 4H & 1H, 1H `ADX >= 24.0`, `spread >= 6.0`.
2. `STRONG_BEARISH_TREND`: Inverse alignment across 1D/4H/1H with `ADX >= 24.0`, `spread >= 6.0`.
3. `WEAK_BULLISH_TREND`: Bullish 1D or 4H bias, $+DI > -DI$, 1H `ADX >= 18.0`.
4. `WEAK_BEARISH_TREND`: Bearish 1D or 4H bias, $-DI > +DI$, 1H `ADX >= 18.0`.
5. `HIGH_VOLATILITY`: `hv_percentile >= 85.0` with weakening direction (`ADX < 20.0` or `spread < 4.0`).
6. `SIDEWAYS_RANGE`: `ADX < 18.0` and `spread < 5.0` with wide CPR or flat DI spread ($< 3.0$).
7. `TREND_TRANSITION`: Divergence between Daily and 4H bias, or narrow spread ($< 4.0$) with `ADX >= 20.0`.
8. `UNCERTAIN`: Insufficient bars or conflicting structural conditions.

### 3.8 [`strategy_engine.py`](strategy_engine.py) — 8 Canonical Strategies & Scoring Contract

Each strategy is evaluated independently via `evaluate_strategy(market_data, indicators, instrument, configuration)` or collectively via `evaluate_all_strategies(...)`.

| ID | Strategy Key (`configuration["strategy_name"]`) | Core Trigger Logic | Primary Rejection Filter |
| :---: | :--- | :--- | :--- |
| **1** | `STRATEGY_1` (EMA Trend Pullback) | 4H & 1H EMA 20/50 trend aligned + DMI aligned + 1H close within $0.5 \times ATR$ of EMA 20/50 | No pullback into EMA zone or misaligned HTF |
| **2** | `STRATEGY_2` (CPR & Pivot Breakout) | 1H close beyond CPR `TC`/`BC` with `RVOL >= 1.1` & DMI direction alignment | Price inside CPR or low-volume breakout |
| **3** | `STRATEGY_3` (AVWAP Pullback) | Price within $0.6 \times ATR$ of Swing-Low AVWAP, positive slope, reclaimed on close | Distance too wide or negative AVWAP slope |
| **4** | `STRATEGY_4` (ADX/DMI Continuation) | `+DI` vs `-DI` spread $\ge 5.0$, `ADX >= 22.0`, `adx_slope >= -0.5` | Weak trend (`ADX < 22`) or narrow spread ($< 5$) |
| **5** | `STRATEGY_5` (S/R Reversal) | Wick rejection at Daily `S1/S2` or `R1/R2` + candle confirmation + RSI exiting extremes | Overbought/oversold RSI alone without rejection |
| **6** | `STRATEGY_6` (Breakout/Retest) | Break & retest of prior 20-bar high/low within $0.2 \times ATR$, confirmed by close | Insufficient lookback or failed retest |
| **7** | `STRATEGY_7` (Mean Reversion) | Extreme $\ge 1.8 \times ATR$ deviation from EMA 20 + RSI extreme ($\le 28$ / $\ge 72$) + reversal candle | Disabled whenever `ADX >= 28.0` (strong trend) |
| **8** | `STRATEGY_8` (Range Trading) | Price in bottom/top 25% of 30-bar range with rejection candle | Disabled whenever `ADX >= 20.0` (trending) |

#### Section 5 Heuristic Scoring Breakdown (100 Points Max)
* **Daily / 4H Alignment**: 20 pts (10 pts each)
* **ADX / DMI Spread & Velocity**: 15 pts
* **Pivot & Price Structure**: 15 pts
* **AVWAP / VWAP Alignment**: 15 pts
* **Volume & Volume-SMA**: 15 pts
* **Price Action & Candle Form**: 10 pts
* **Risk / Reward Quality**: 10 pts

**Classification Statuses**: `80–100` $\rightarrow$ `STRONG_CANDIDATE` | `70–79` $\rightarrow$ `QUALIFIED` | `60–69` $\rightarrow$ `WATCHLIST` | `< 60` $\rightarrow$ `REJECTED`.

> **Important Note on `risk_amount`**: `evaluate_strategy(...)` intentionally sets `"risk_amount": null` (and uses `None` for any unavailable price). Monetary risk is **only** calculated using verified contract specs and transaction friction inside `risk_engine.py`.

### 3.9 [`risk_engine.py`](risk_engine.py) — ₹6,000 Capital Protection & Friction Math

* **Default Verified USDINR Contract Specs (`ContractSpecs`)**:
  * `symbol`: `"USDINR26DECFUT"`, `exchange`: `"CDS"`
  * `lot_size`: `1000`, `contract_multiplier`: `1000.0`, `tick_size`: `0.0025`, `approx_margin_per_lot`: `₹2,300.00`
* **Friction Breakdown (1 Lot USDINR @ ~₹84.50)**:
  * **Brokerage** (`brokerage_per_order = ₹12.50` default): `₹25.00` round-trip
  * **Exchange Turnover** (`0.0009%` of buy+sell turnover): `~₹1.52`
  * **GST** (`18%` on brokerage + exchange charges): `~₹4.77`
  * **SEBI Turnover Fee** (`₹10 / crore`): `~₹0.17`
  * **Stamp Duty** (`0.002%` on buy turnover): `~₹1.69`
  * **Total Transaction Costs**: `~₹33.15` (matches Master Prompt ~₹35 estimate)
  * **Slippage (`calculate_estimated_slippage`)**: 1 tick entry + 1 tick exit ($2 \times 0.0025 \times 1000 = ₹5.00$)
  * **Total Friction Floor**: **`~₹38.15` per 1-lot round trip**

#### Critical Mathematical Insight for ₹6,000 Accounts
Because total round-trip friction is `~₹38.15`:
$$\text{Net Risk} = \underbrace{|Entry - SL| \times 1000}_{\text{Gross Risk}} + \underbrace{₹38.15}_{\text{Costs + Slippage}}$$
$$\text{Net Reward} = \underbrace{|Target_1 - Entry| \times 1000}_{\text{Gross Reward}} - \underbrace{₹38.15}_{\text{Costs + Slippage}}$$

* Under the **₹60.00 absolute risk ceiling**, any 1-lot USDINR trade with a stop wider than **~2.18 paise** (`₹21.85 + ₹38.15 = ₹60.00`) automatically triggers:
  **`CAPITAL_INSUFFICIENT_FOR_CONTRACT_RISK`**.
* Similarly, micro-targets (e.g., 4 paise = ₹40 gross) yield less than ₹2 net profit after friction—which is why the system prioritizes **2–20 day positional/swing setups** with structural targets of 10–30+ paise rather than intraday micro-scalping.

#### Mandatory Hard Gates (`audit_trade_risk`)
1. `quantity_lots <= 1` (`MAX_PERMITTED_LOTS`)
2. `net_risk <= ₹60.00` (`ABSOLUTE_MAX_RISK_LIMIT`)
3. `available_margin >= required_margin`
4. `realized_daily_pnl > -₹100.00` AND `realized_daily_pnl - net_risk >= -₹100.00`
5. `realized_weekly_pnl > -₹200.00`

### 3.10 [`backtester.py`](backtester.py) — Out-of-Sample & Walk-Forward Validation

* **Chronological Split (`Backtester.run_backtest`)**: Splits `df_1h` chronologically (default `70%` in-sample / `30%` out-of-sample). Never shuffles time series.
* **Strict Causal Loop (`_simulate_dataset`)**:
  1. At bar `i` close (`close_timestamp`), slices `1H` up to `i`, and slices `4H` and `1D` strictly where `close_timestamp <= curr_close_ts`.
  2. Evaluates strategy + `RiskEngine.audit_trade_risk()`.
  3. If approved, sets a pending order to fill at **bar `i+1`'s open** (re-anchoring SL/TP distances to the actual fill price).
  4. Checks bar `i+1` (and subsequent bars) using conservative intra-bar collision logic (**Stop-Loss checked before Target**).
  5. Deducts exact round-trip `transaction_costs` + `slippage` on close.
* **Walk-Forward Validation (`WalkForwardValidator`)**: Slides rolling `(train_bars, test_bars)` folds across the historical series and evaluates fold-by-fold stability.

### 3.11 [`observer.py`](observer.py) — 17-State Lifecycle & Immutable Versioning

* **SQLite Persistence (`observer_state.db`)**: Maintains three tables: `setups`, `recommendation_versions`, and `alerts`.
* **17 Canonical Setup States (`SetupStatus`)**:
  ```text
  DETECTED ─► UNDER_OBSERVATION ─► DEVELOPING ─► CONFIRMATION_PENDING ─► ENTRY_READY
     ─► APPROVAL_REQUESTED ─► APPROVED ─► ORDER_SUBMITTED ─► PARTIALLY_FILLED
     ─► POSITION_OPEN ─► [ TARGET_1_REACHED | TARGET_2_REACHED | STOP_LOSS_HIT | EXIT_RECOMMENDED ]
     ─► CLOSED   (Alternative terminal states: SETUP_INVALIDATED, EXPIRED)
  ```
* **Immutability**: Calling `update_setup_version(setup_id, updated_eval, current_ltp, change_summary)` updates the master status while inserting a brand new `version = N + 1` row in `recommendation_versions`—previous recommendations are never overwritten.

### 3.12 [`trade_journal.py`](trade_journal.py) — Trade Ledger & Daily/Weekly Circuit Breakers

* **SQLite Persistence (`trade_journal.db`)**: Maintains `trades`, `daily_snapshots`, and `risk_limit_events`.
* **Automatic Loss Limit Auditing**: After every `log_trade_exit(...)`, `check_loss_limits()` queries today's and this week's (since Monday IST) closed `net_pnl`:
  * If Daily Loss $\ge ₹100.00$ or Weekly Loss $\ge ₹200.00$, logs a `CRITICAL` event into `risk_limit_events` and returns `"trading_allowed": False`.

---

## 4. Practical Execution Workflows (Copy-Paste Examples)

> Run all commands from the repository root (`.`) or from inside `./Python logic`.

### Workflow A: Full Live / Point-in-Time Market Audit

```python
import sys
from pathlib import Path
_logic_dir = Path("Python logic") if Path("Python logic").exists() else Path(".")
sys.path.insert(0, str(_logic_dir.resolve()))

import pandas as pd
from market_data import MarketDataStore
from indicators import calculate_all_indicators
from pivots import PivotEngine
from avwap import AVWAPEngine
from market_regime import MarketRegimeEngine
from strategy_engine import evaluate_all_strategies
from risk_engine import RiskEngine, ContractSpecs
from observer import ObserverEngine

# 1. Load 1-minute OHLCV data (from CSV or SQLite)
store = MarketDataStore(instrument="USDINR26DECFUT", instrument_type="CDS")
# Expected columns: timestamp, open, high, low, close, volume
store.load_from_csv("usdinr_1m.csv", complete_only=True)

# 2. Retrieve zero-lookahead multi-timeframe snapshot (completed candles only)
snapshot = store.get_multitimeframe_snapshot()

# 3. Calculate all technical indicators per timeframe
indicators = {
    tf: calculate_all_indicators(df)
    for tf, df in snapshot.items()
}

# 4. Calculate Daily Pivots & CPR + Swing AVWAP
pivots = PivotEngine.get_latest_pivots(snapshot["1D"])
cpr_info = pivots.get("daily_cpr", {})
anchor_ts, avwap_dict = AVWAPEngine.calculate_swing_anchored_vwap(
    indicators["1H"], lookback=35, anchor_type="low"
)

# 5. Classify Market Regime FIRST
regime = MarketRegimeEngine.classify_regime(
    daily_indicators=indicators["1D"],
    four_hour_indicators=indicators["4H"],
    one_hour_indicators=indicators["1H"],
    cpr_info=cpr_info,
)
print(f"Market Regime: {regime['regime']} (Confidence: {regime['confidence_score']}%)")

# 6. Evaluate & Rank All 8 Strategies
config = {"tick_size": 0.0025}
eval_summary = evaluate_all_strategies(snapshot, indicators, "USDINR26DECFUT", config)
print(f"Strategy Verdict: {eval_summary['verdict']}")

best = eval_summary["best_candidate"]
if best:
    # 7. Run Monetary Risk & Capital Affordability Hard Gates
    risk_engine = RiskEngine(ContractSpecs(symbol="USDINR26DECFUT"))
    audit = risk_engine.audit_trade_risk(
        direction=best["direction"],
        entry_price=best["entry"],
        stop_loss_price=best["stop_loss"],
        target_1_price=best["target_1"],
        target_2_price=best["target_2"],
        account_equity=6000.0,
        available_margin=6000.0,
        realized_daily_pnl=0.0,
        realized_weekly_pnl=0.0,
        quantity_lots=1,
    )
    print("Risk Audit Verdict:", audit["verdict"], "| Net Risk: ₹", audit["net_risk"])

    # 8. Register Setup in Persistent Observer State (never submits orders!)
    if audit["approved"]:
        observer = ObserverEngine(db_path="observer_state.db")
        setup_id = observer.register_new_setup(best, instrument="USDINR26DECFUT")
        print(f"Setup Registered for User Approval Review: {setup_id}")
```

### Workflow B: Out-of-Sample Backtest & Walk-Forward Validation

```python
import sys
from pathlib import Path
_logic_dir = Path("Python logic") if Path("Python logic").exists() else Path(".")
sys.path.insert(0, str(_logic_dir.resolve()))

from indicators import calculate_all_indicators
from backtester import Backtester, WalkForwardValidator
from risk_engine import ContractSpecs

# Assume `snapshot` is loaded from MarketDataStore
df_1h_ind = calculate_all_indicators(snapshot["1H"])
df_4h_ind = calculate_all_indicators(snapshot["4H"])
df_1d_ind = calculate_all_indicators(snapshot["1D"])

for strat in ["STRATEGY_1", "STRATEGY_2", "STRATEGY_3", "STRATEGY_4",
              "STRATEGY_5", "STRATEGY_6", "STRATEGY_7", "STRATEGY_8"]:
    bt = Backtester(
        specs=ContractSpecs(symbol="USDINR26DECFUT"),
        strategy_name=strat,
        account_capital=6000.0,
    )
    res = bt.run_backtest(df_1h_ind, df_4h_ind, df_1d_ind, train_test_split_ratio=0.7)
    print(f"\n=== {strat} OUT-OF-SAMPLE ===")
    print(res["out_of_sample"]["metrics"])

    # Walk-Forward Cross-Validation
    wfv = WalkForwardValidator(bt, train_bars=120, test_bars=40)
    folds = wfv.validate(df_1h_ind)
    print(f"Walk-Forward Folds ({len(folds)}):", folds)
```

### Workflow C: Paper Trading & Trade Journal Lifecycle

```python
import sys
from pathlib import Path
_logic_dir = Path("Python logic") if Path("Python logic").exists() else Path(".")
sys.path.insert(0, str(_logic_dir.resolve()))

from risk_engine import RiskEngine
from trade_journal import TradeJournal
from observer import ObserverEngine, SetupStatus

journal = TradeJournal(db_path="trade_journal.db")
observer = ObserverEngine(db_path="observer_state.db")
risk_engine = RiskEngine()

# Check daily/weekly loss gates before logging a paper trade
limits = journal.check_loss_limits()
if limits["trading_allowed"]:
    trade_id = journal.log_trade_entry(
        setup_id="SETUP-20261125-120000-ADX_DMI",
        strategy="STRATEGY 4 – ADX/DMI TREND CONTINUATION",
        direction="BUY",
        entry_price=84.5000,
        stop_loss=84.4825,
        target_1=84.6000,
        target_2=84.6500,
        quantity_lots=1,
        approval_ref="PAPER_TRADE_SIMULATION",
    )
    observer.transition_state("SETUP-20261125-120000-ADX_DMI", SetupStatus.POSITION_OPEN, "Paper entry filled")

    # Later, when Target 1 or SL is hit:
    exit_price = 84.6000
    gross_pnl = (exit_price - 84.5000) * 1000  # ₹100.00
    costs = risk_engine.calculate_transaction_costs(84.5000, exit_price, quantity_lots=1)
    slippage = risk_engine.calculate_estimated_slippage(quantity_lots=1)
    net_pnl = gross_pnl - costs["total_transaction_costs"] - slippage

    journal.log_trade_exit(
        trade_id=trade_id,
        exit_price=exit_price,
        exit_reason="TARGET_1_REACHED",
        gross_pnl=gross_pnl,
        transaction_costs=costs["total_transaction_costs"],
        slippage=slippage,
        net_pnl=net_pnl,
    )
    print(journal.export_to_dataframe())
```

---

## 5. 7-Phase Production Activation Gates

Do **not** enable live order routing until every gate below is completed and reviewed:

- [ ] **Phase 1** — Connect Zerodha Kite MCP and validate live contract master, quotes, margins, and historical candles.
- [x] **Phase 2** — Implement and verify Python quantitative indicators, session resampling, pivots, and AVWAP (`test_engine.py`).
- [x] **Phase 3** — Implement all 8 canonical strategies, Section 5 scoring, and `evaluate_strategy()` contract.
- [x] **Phase 4** — Build persistent SQLite Observer Register (`observer.py`) and Trade Journal (`trade_journal.py`).
- [ ] **Phase 5** — Run out-of-sample + walk-forward backtests on real historical USDINR data and log **30–50 paper trades**.
- [ ] **Phase 6** — Verify actual 1-lot contract affordability, broker margin, and net risk $\le ₹60$ on live quotes.
- [ ] **Phase 7** — Enable individually approved live execution only after passing Phases 1–6.

---

## 6. Running the Verification Suite

Run the integrated 13-stage deterministic verification test suite:

```powershell
python "Python logic\test_engine.py"
```

### What `test_engine.py` Verifies
1. Synthetic CDS session (`09:00–17:00 IST`) 1-minute bar generation with `0.0025` tick rounding (`seed=42`).
2. `DataValidator` IST conversion, OHLCV math integrity, and session enforcement.
3. `CandleBuilder` session-origin aligned `1D` (32 bars), `4H` (`09:00` and `13:00` bars), `1H`, and `15M` resampling.
4. `MarketDataStore` point-in-time `as_of` lookahead protection (confirming midday queries never leak the unclosed daily candle).
5. `IndicatorEngine` Wilder smoothing (`ADX`, `+DI`, `-DI`, `RSI`, `ATR`), `EMA`, `MACD`, `RVOL`, `HV`.
6. `PivotEngine` Daily Floor Pivots and CPR regime classification.
7. `AVWAPEngine` Session VWAP and Swing-Anchored AVWAP calculation.
8. `MarketRegimeEngine` 8-regime multi-timeframe classification.
9. `StrategyEngine` evaluation across all 8 strategies and strict schema verification.
10. `RiskEngine` positive approval (`₹17.50` gross / `₹55.65` net $\le ₹60$) and hard gate rejection (`₹100` gross / `₹138.15` net $> ₹60$).
11. `Backtester` chronological 70/30 out-of-sample execution + `WalkForwardValidator` rolling folds.
12. `ObserverEngine` setup registration and immutable SQLite version incrementation.
13. `TradeJournal` entry/exit accounting and daily/weekly loss limit checks.

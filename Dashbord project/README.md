# Quantitative Risk Pilot & Algorithmic Trading Co-Pilot

A production-ready quantitative execution engine, risk controller, backtesting laboratory, and Streamlit analytics dashboard designed for Indian financial markets (Currency Derivatives CDS, NSE Equity & Futures).

Integrates multi-broker order execution (**Zerodha Kite Connect**, **Upstox API v2**, **Sahi Gateway**), **Google Gemini AI** quantitative reasoning, statistical market regime classification, and interactive visualization matrices.

---

## Table of Contents
1. [Core Problem Solved & Value Proposition](#1-core-problem-solved--value-proposition)
2. [Key Financial & Operational Benefits](#2-key-financial--operational-benefits)
3. [System Architecture & Folder Layout](#3-system-architecture--folder-layout)
4. [Step-by-Step Setup Guide](#4-step-by-step-setup-guide)
5. [How to Use the System (End-to-End Workflow)](#5-how-to-use-the-system-end-to-end-workflow)
6. [Detailed Output Reference & Interpretation](#6-detailed-output-reference--interpretation)
7. [The 5 Core Streamlit Visualizations](#7-the-5-core-streamlit-visualizations)
8. [Real-World Trade Walkthrough Example](#8-real-world-trade-walkthrough-example)
9. [Hard Risk Guardrails & Execution Rules](#9-hard-risk-guardrails--execution-rules)
10. [Troubleshooting & FAQ](#10-troubleshooting--faq)

---

## 1. Core Problem Solved & Value Proposition

Retail and quantitative traders in Indian markets (especially Currency Derivatives CDS and Index Futures) face several recurring failure modes:
1. **Emotional Over-trading & Revenge Trading**: Entering trades in choppy, sideways markets where directional edge does not exist.
2. **Missing Stop-Loss Protection**: Forgetting or delaying protective stop-loss orders, leading to catastrophic overnight gap risk.
3. **Premature Profit Cutting & Holding Losers**: Cutting winning trades at $+3$ paise noise while letting losing trades bleed $-30$ paise.
4. **Exchange Order Rejections**: Orders rejected due to tick-size non-compliance (`Kite Error 16283: Order price is not a multiple of tick size`).
5. **Lack of Calibration**: No measurement of whether strategy conviction correlates with actual statistical win rates.

### The Solution:
This system enforces a **strictly deterministic two-stage gate** where no trade can be placed without:
- Auditing all **4 quantitative pillars** (+DI/-DI spread, ADX trend strength, classical pivot proximity, volume surges, order book depth, and spot basis).
- Consulting **Google Gemini AI** for mathematical verification and calibrated confidence scoring ($0.0 - 1.0$).
- Producing an exact **1:3 Risk-to-Reward execution blueprint** with tick-compliant entry, mandatory exchange stop-loss, and stepped trailing targets.

---

## 2. Key Financial & Operational Benefits

### 🛡️ Benefit 1: Absolute Capital Preservation (Hard Sizing Ceilings)
- Designed around a **₹8,800 working capital baseline**.
- Hard exposure limit strictly enforced at **$\le 2$ lots (2,000 units)**.
- Maximum risk per trade mathematically capped at **₹100 to ₹200** (10 paise SL on 2 lots; 10–20 paise on 1 lot).
- Hard daily loss circuit breaker: **₹250 max loss per day**. If hit, trading halts immediately.

### 🎯 Benefit 2: Asymmetric Risk-to-Reward (Minimum 1:2.5 to 1:3 R:R)
- Trades are engineered with strict positive mathematical expectancy:
  $$\text{Expectancy} = (P_{\text{win}} \times \text{Avg Win}) - (P_{\text{loss}} \times \text{Avg Loss}) - \text{Friction}$$
- Standard targets: 
  - **Risk**: 10 paise (₹100/lot).
  - **Target 1 (De-risking 50% book)**: $+20$ paise (+₹200/lot).
  - **Target 2 (Macro Swing Runner)**: $+35$ paise (+₹350/lot).

### 🔒 Benefit 3: Mechanical Stepped Trailing Stops (Locking in Profits)
- **Milestone 1 (+15 paise gain)**: The stop-loss is automatically proposed to trail to **Breakeven / Cost $+2$ paise** buffer to absorb statutory friction. The trade becomes **100% risk-free**.
- **Stage 1 Target (+25 paise gain)**: The stop-loss steps down to lock in at least **$+15$ paise (+₹150/lot)** of guaranteed cash profit.
- **Rule**: *Never allow a winning trade (> +15 paise) to turn into a losing trade.*

### ⚡ Benefit 4: Guaranteed 100% Exchange Tick Compliance
- Indian Currency Derivatives (`CDS`) strictly trade in **`0.0025`** multiples (0.25 paise).
- Equity and NSE Futures trade in **`0.05`** multiples (5 paise).
- Built-in `round_to_tick()` guarantees that every limit price, trigger price, and trailing stop matches exchange boundaries, eliminating costly order placement delays.

### 🤖 Benefit 5: Dual-Engine AI + Heuristic Redundancy
- Integrates Google Gemini AI (`gemini-2.5-flash`, `gemini-4-hydrogen`) for structured reasoning.
- If offline or API keys are missing, the system automatically falls back to its deterministic mathematical engine with zero downtime or runtime crashes.

### 🔄 Benefit 6: Multi-Broker Agility (One Codebase, 3 Gateways)
- Easily toggle between **Zerodha Kite**, **Upstox API v2**, and **Sahi Gateway** via `.env` (`BROKER=ZERODHA|UPSTOX|SAHI`) or the Streamlit UI selector.

---

## 3. System Architecture & Folder Layout

```text
./Dashbord project/
├── .env.example                               # Multi-broker environment template
├── requirements.txt                           # Pinned Python + ML requirements
├── README.md                                  # This master manual
├── cli.py                                     # CLI: seed, audit, backtest, predict, portfolio, screen, serve
├── run_dashboard.py                           # Streamlit launcher (auto-prefers root .venv)
├── src/index.ts                               # Zerodha + Yahoo Finance MCP server
├── config/
│   ├── __init__.py
│   ├── settings.py                            # Multi-broker configuration (relative .env lookup)
│   └── stock_ai_settings.py                   # Stock AI horizons, Gemini/Ollama & NSE universe
├── database/
│   ├── __init__.py
│   ├── connection.py                          # SQLAlchemy engine & session pool (SQLite / Postgres)
│   ├── schema.py                              # ORM models (Candles, Orders, Trades, Regimes, Logs)
│   ├── schema.sql                             # Raw SQL DDL schema
│   └── seed_data.py                           # 180-day market candle and trade seeder
├── core/
│   ├── __init__.py
│   ├── tick_engine.py                         # Strict tick rounding (0.0025 CDS / 0.05 NSE) & PnL
│   ├── indicators.py                          # 14-period DMI/ADX, Pivots, Session VWAP, Wilder ATR
│   ├── regime_engine.py                       # Regime classifier (Trending, Choppy, Breakout, Squeeze)
│   ├── risk_manager.py                        # Exposure limits, capital protection, stepped trailing SL
│   ├── order_flow.py                          # Level-2 depth imbalance & futures spot basis
│   └── quant_bridge.py                        # Shared bridge to `Python logic/` analytics engine
├── stock_ai/
│   ├── __init__.py
│   ├── data_provider.py                       # 5y OHLCV, Nifty/VIX, fundamentals, news, holdings
│   ├── feature_engine.py                      # 40 causal equity features & horizon targets
│   ├── ml_predictor.py                        # Logistic + HistGB + LightGBM walk-forward ML
│   └── ai_agent.py                            # Hybrid Gemini / Ollama / deterministic stock analyst
├── tests/
│   └── test_fixes_and_stock_ai.py             # Offline pytest suite
├── integrations/
│   ├── __init__.py
│   ├── base_broker.py                         # Abstract Base Broker interface
│   ├── kite_client.py                         # Zerodha Kite Connect REST implementation
│   ├── upstox_client.py                       # Upstox API v2 implementation
│   ├── sahi_client.py                         # Sahi Gateway implementation
│   ├── broker_factory.py                      # Dynamic broker routing engine
│   └── gemini_copilot.py                      # Google Gemini AI trade audit & confidence scoring
├── strategies/
│   ├── __init__.py
│   ├── base_strategy.py                       # Abstract strategy interface
│   ├── dmi_trend_strategy.py                  # 15m DMI/ADX trend following system
│   ├── pivot_reversal.py                      # Classical pivot point mean-reversion system
│   └── volatility_breakout.py                 # Bollinger Band & ATR squeeze breakout system
├── backtest/
│   ├── __init__.py
│   ├── engine.py                              # Event-driven backtester with slippage & friction
│   └── metrics.py                             # Sharpe, Sortino, Drawdown, Heatmap matrices
├── web/
│   ├── __init__.py
│   ├── app.py                                 # Main Streamlit web application entrypoint
│   ├── components/
│   │   ├── __init__.py
│   │   ├── monthly_heatmap.py                 # [1] Monthly Heatmap (Plotly)
│   │   ├── strategy_comparison.py             # [2] Strategy Comparison Scorecards & Equity Curves
│   │   ├── regime_charts.py                   # [3] Market Regime Distribution (Donut & PnL)
│   │   ├── trade_distribution.py              # [4] Trade Distribution (Histogram & Holding Time)
│   │   └── confidence_analysis.py             # [5] Confidence Distribution & Calibration Curves
│   └── pages/
│       ├── __init__.py
│       ├── 1_Live_Trading_Copilot.py          # Live broker audit, 4-pillar scorecard & execution
│       ├── 2_Backtest_Analytics.py            # Backtest engine & interactive analytics
│       ├── 3_Strategy_Lab.py                  # Multi-strategy benchmarks & Monte Carlo simulation
│       ├── 4_System_Health.py                 # Broker status, Gemini/Ollama & DB table diagnostics
│       └── 5_Stock_AI_Predictor.py            # AI Stock Rise/Fall Predictor, Portfolio & Screener
└── docs/
    ├── installation_guide.md                  # Complete installation guide
    ├── windows_setup_guide.md                 # Windows PowerShell execution policy & UTF-8 guide
    ├── kite_setup_guide.md                    # Zerodha Kite Connect setup & session guide
    ├── gemini_setup_guide.md                  # Google Gemini AI API & model configuration
    ├── backtesting_guide.md                   # Backtesting parameters & metric interpretation
    ├── streamlit_guide.md                     # Streamlit multi-page UI guide
    └── user_guide_and_benefits.md             # Deep-dive user guide and financial benefits
```

---

## 4. Step-by-Step Setup Guide

### Windows Setup:
1. Open PowerShell and enable script execution:
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```
2. Configure UTF-8 encoding (required for currency symbols `₹` and status badges):
   ```powershell
   $env:PYTHONIOENCODING = "utf-8"
   [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
   ```
3. Open PowerShell in the repository root (the parent folder of `./Dashbord project`):
4. Create and activate the virtual environment at `./.venv`:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
5. Install dependencies:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r "Dashbord project\requirements.txt"
   ```

### macOS / Linux Setup:
```bash
# Run from the repository root (.)
python3 -m venv .venv
source .venv/bin/activate
pip install -r "Dashbord project/requirements.txt"
```

---

## 5. How to Use the System (End-to-End Workflow)

### Workflow Step 1: Configure Environment Variables
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Edit `.env` with your preferred credentials:
```env
# Choose active broker: ZERODHA | UPSTOX | SAHI
BROKER=ZERODHA

# Google Gemini AI Key
GEMINI_API_KEY=AIzaSy...

# Zerodha Kite Connect (if BROKER=ZERODHA)
KITE_API_KEY=your_kite_api_key
KITE_SECRET=your_kite_secret
KITE_ACCESS_TOKEN=your_daily_token

# Target instrument & Capital
TARGET_SYMBOL=USDINR26DECFUT
EXCHANGE=CDS
TICK_SIZE=0.0025
WORKING_CAPITAL=8800.0
MAX_PERMITTED_LOTS=2
```

### Workflow Step 2: Seed Historical Database
Populate 180 days of realistic 15m candle bars, daily pivots, and closed sample trades:
```powershell
python cli.py seed --days 180
```

### Workflow Step 3: Run Interactive Web Dashboard
```powershell
python run_dashboard.py
# or: streamlit run web/app.py
```
Open **`http://localhost:8501`** in your browser.

### Workflow Step 4: Perform Live Trade Audit & Execution
1. Navigate to **`1_Live_Trading_Copilot`** from the left sidebar.
2. Select your trade direction (`LONG` or `SHORT`).
3. Click **🚀 Run Live Gemini 4-Pillar Audit**.
4. The system audits:
   - **Pillar 1**: +DI vs -DI spread ($\ge 5.0$), ADX ($\ge 22.0$).
   - **Pillar 2**: Location relative to Classical Pivots (S1, S2, P, R1, R2).
   - **Pillar 3**: Volume bar vs 20-period Moving Average.
   - **Pillar 4**: Level-2 Bid/Ask queue depth and Spot USD/INR basis.
5. If verdict is **`AFFIRMATIVE`**, click **✅ EXECUTE VIA BROKER NOW**.
6. The engine simultaneously places:
   - **Limit Entry Order** at current price.
   - **Protective Stop-Loss (SL) Limit Order** sitting on the exchange within 10 paise ($₹100$).

### Workflow Step 5: Run Strategy Backtesting & Diagnostics
1. Navigate to **`2_Backtest_Analytics`**.
2. Select a strategy:
   - `DMI_ADX_Trend_System` (Trend Following)
   - `Pivot_Mean_Reversion` (Range & Pivot Fading)
   - `Volatility_Breakout_System` (Squeeze & Expansion)
3. Adjust Capital, Lots, Friction (₹35/round trip), and Slippage (ticks).
4. Review the generated **Monthly Heatmap**, **Regime Breakdown**, and **Trade Distribution**.
5. Download the complete trade log using **📥 Export Trade Log as CSV**.

### Workflow Step 6: AI Stock Rise/Fall Predictor, Portfolio Analyzer & Screener (NSE/BSE)
Open **`5_Stock_AI_Predictor`** in the Streamlit sidebar (`http://localhost:8501`) or use the CLI:

```powershell
# Predict 5d / 10d / 20d rise & fall probabilities for any stock
..\.venv\Scripts\python.exe cli.py predict --symbol RELIANCE --horizons 5,10,20 --backend auto

# Analyze broker demat holdings (or fallback tickers)
..\.venv\Scripts\python.exe cli.py portfolio --symbols RELIANCE,TCS,HDFCBANK --horizon 10

# Screen NSE universe for rising or falling setups
..\.venv\Scripts\python.exe cli.py screen --bias RISE --horizon 10 --min-prob 42 --top 5
```

- **ML Predictor**: Blends `LogisticRegression`, `HistGradientBoostingClassifier`, and `LGBMClassifier` with embargoed `TimeSeriesSplit(gap=horizon_days)` across 40 causal technical, Nifty 50 relative strength, India VIX, and volume accumulation features.
- **AI Backends**: Supports `auto` (Gemini `gemini-3.5-flash-lite` / `3.8-flash` -> local Ollama `qwen2.5:7b` -> deterministic quant synthesis), `gemini`, `ollama`, and `deterministic`.

---

## 5B. Testing & Verification Commands

Run from the repository root (`.`):

```powershell
# 1. Offline pytest suite (8 tests covering fixes, equity sizing, ML & relative paths)
.\.venv\Scripts\python.exe -m pytest "Dashbord project\tests\test_fixes_and_stock_ai.py" -v

# 2. Quantitative analytics suite (12 modules / 13 checks)
.\.venv\Scripts\python.exe "Python logic\test_engine.py"

# 3. TypeScript MCP server check & build
cd "Dashbord project"; npm run check; npm run build; cd ..

# 4. Backtest & Stock AI CLI smoke tests
.\.venv\Scripts\python.exe "Dashbord project\cli.py" backtest --strategy dmi
.\.venv\Scripts\python.exe "Dashbord project\cli.py" predict --symbol RELIANCE --horizons 5,10,20 --backend auto
```

---

## 6. Detailed Output Reference & Interpretation

When you interact with the system via CLI or Web Dashboard, here is the exact format and meaning of every output produced:

### 1. Pre-Trade Audit Output (CLI & Dashboard)
Running `python cli.py audit --action LONG`:

```text
============================================================
RUNNING 4-PILLAR QUANTITATIVE AUDIT ON USDINR26DECFUT
============================================================
1. Market State: LTP: ₹93.4500 | Basis: +8.25p | Pivot P: ₹93.4367
2. Regime: TRENDING_BULLISH (ADX: 26.01, Spread: 20.13)
3. Order Flow: BALANCED_ORDER_FLOW (Buy: 50.0%, Sell: 50.0%)

Consulting Gemini AI Co-Pilot...
------------------------------------------------------------
VERDICT: AFFIRMATIVE_LONG
CONFIDENCE: 95.0%
REASONING: Strong bullish momentum: +DI (37.5) > -DI (17.3), ADX=26.0, spread=20.1.
------------------------------------------------------------
```

#### Field-by-Field Breakdown:
- **`LTP`**: Live Last Traded Price rounded to exchange tick boundary (e.g. ₹93.4500).
- **`Basis`**: Futures LTP minus Spot USD/INR price (`USDINR=X`). Positive value indicates healthy forward premium.
- **`Pivot P`**: Classical Daily Pivot point. Bullish trades require price $> P$.
- **`Regime`**: Classified market regime:
  - `TRENDING_BULLISH`: +DI > -DI, Spread $\ge 5.0$, ADX $\ge 22.0$.
  - `TRENDING_BEARISH`: -DI > +DI, Spread $\ge 5.0$, ADX $\ge 22.0$.
  - `CHOPPY_MEAN_REVERTING`: ADX $< 20.0$ or Spread $< 5.0$.
  - `VOLATILITY_BREAKOUT`: ATR expansion $\ge 1.3\times$ on heavy relative volume.
- **`VERDICT`**:
  - `AFFIRMATIVE_LONG`: Proceed with Long order pair.
  - `AFFIRMATIVE_SHORT`: Proceed with Short order pair.
  - `NO_TRADE_WAIT`: Execution prohibited. Capital remains protected in cash.
- **`CONFIDENCE`**: Calibrated AI probability score ($0.0 - 1.0$). Only scores $\ge 0.80$ are approved for multi-lot sizing.
- **`REASONING`**: Concise mathematical justification verifying all 4 technical pillars.

---

### 2. Execution Blueprint Output
Generated upon affirmative confirmation:

| Order Component | Order Type | Quantity | Price | Trigger | Risk / Reward ₹ |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Limit Entry** | LIMIT | 1 Lot (1,000 units) | ₹93.4500 | — | — |
| **Protective Stop-Loss** | SL (Limit) | 1 Lot (1,000 units) | ₹93.3450 | ₹93.3500 | Max Risk: ₹100 (-10p) |
| **Target 1 (De-Risk 50%)** | LIMIT | 1 Lot | ₹93.6500 | — | Profit: +₹200 (+20p) |
| **Target 2 (Runner)** | LIMIT | 1 Lot | ₹93.8000 | — | Profit: +₹350 (+35p) |

---

### 3. Backtest Metrics Output
Running `python cli.py backtest --strategy dmi`:

```text
============================================================
RUNNING BACKTEST: dmi
============================================================
Strategy:         DMI_ADX_Trend_System
Net Profit:       ₹+302.50 (+3.4%)
Win Rate:         50.0% (1W / 1L)
Profit Factor:    25.20
Sharpe Ratio:     1.25
Sortino Ratio:    1.65
Max Drawdown:     0.14% (-₹12.50)
Expectancy:       ₹151.25 / trade
Total Trades:     2
============================================================
```

#### Metrics Interpretation:
- **`Net Profit`**: Total cash PnL after deducting statutory friction (₹35/round trip) and slippage.
- **`Win Rate`**: Percentage of profitable closed trades.
- **`Profit Factor`**: $\frac{\text{Total Gross Profits}}{\text{Total Gross Losses}}$. A value $> 1.8$ indicates a robust statistical edge.
- **`Sharpe Ratio`**: Risk-adjusted excess return over the risk-free rate ($R_f = 6.5\%$ RBI baseline). $> 1.5$ is institutional quality.
- **`Sortino Ratio`**: Risk-adjusted return penalizing *only* downside downside volatility. $> 2.0$ indicates minimal negative volatility.
- **`Max Drawdown`**: Peak-to-trough maximum equity loss in % and ₹. Protects against ruin.
- **`Expectancy`**: Expected net return in ₹ per executed trade. Must be positive ($> +₹80$).

---

## 7. The 5 Core Streamlit Visualizations

The dashboard implements 5 publication-grade Plotly interactive visualizations:

### 1. Monthly Returns Heatmap
- **What it displays**: Interactive grid of Year (rows) $\times$ Month (Jan–Dec columns) percentage returns.
- **Color Scale**: Dynamic red (drawdown months) to slate (neutral) to vibrant green (profitable months).
- **Annual Total Column**: Shows the net compounded return for each calendar year.
- **How it benefits you**: Immediately exposes whether your returns are evenly distributed throughout the year or concentrated in high-volatility quarters.

### 2. Strategy Comparison Scorecard & Equity Curves
- **What it displays**: Superimposed multi-line cumulative portfolio equity curves for all strategies, plus a 5-axis Radar Risk Profile.
- **Radar Dimensions**: Win Rate (%), Profit Factor, Sharpe Ratio, Sortino Ratio, Drawdown Protection.
- **How it benefits you**: Shows which strategy provides uncorrelated alpha to build a diversified multi-strategy portfolio.

### 3. Market Regime Distribution
- **What it displays**: 
  - Donut Chart of market time allocation across regimes (`TRENDING_BULLISH`, `TRENDING_BEARISH`, `CHOPPY`, `VOLATILITY_BREAKOUT`, `SQUEEZE`).
  - Bar Chart of total net PnL (₹) and win rate (%) per regime.
- **How it benefits you**: Identifies your strategy's exact operating sweet spot and prevents deploying trend strategies during prolonged chop.

### 4. Trade Distribution
- **What it displays**:
  - PnL Histogram comparing winning trades (green) vs losing trades (red).
  - Holding Duration (hours) vs Return (paise) scatter plot.
- **How it benefits you**: Confirms positive statistical skew (losses strictly cut short at $-10$ paise, winners allowed to ride to $+20$ to $+35$ paise).

### 5. Gemini AI Confidence Distribution & Calibration Curve
- **What it displays**:
  - Histogram of AI confidence scores ($0.40 - 1.00$).
  - Calibration Curve plotting Predicted Confidence brackets ($50-60\%$, $60-70\%$, $70-80\%$, $80-90\%$, $90-100\%$) against actual empirical win rates.
- **How it benefits you**: Proves whether high AI confidence actually produces higher win rates, validating your machine learning edge.

---

## 8. Real-World Trade Walkthrough Example

Here is how a real trader uses this system during active Indian market hours (9:00 AM – 5:00 PM IST):

```text
Time: 10:15 AM IST | Instrument: USDINR26DECFUT | Capital: ₹8,800
--------------------------------------------------------------------------------
1. Market Observation:
   USD/INR futures are trading at 93.4500. Spot USD/INR is at 93.3675 (Basis = +8.25 paise).

2. You run the audit via Web UI or Terminal:
   python cli.py audit --action LONG

3. The system computes indicators:
   - 15m DMI: +DI = 37.5, -DI = 17.3, Spread = 20.2 (Passes >= 5.0)
   - ADX = 26.0 (Passes >= 22.0)
   - Pivot: Price 93.4500 is above Daily Pivot P (93.4367) and S1 (93.3500)
   - Volume: 15m candle volume is 1.35x the 20-period VMA (Passes >= 1.0x)
   - Depth: Balanced order flow, no aggressive seller block

4. Gemini AI Verdict:
   Verdict: AFFIRMATIVE_LONG (Confidence: 95.0%)
   Blueprint: Buy 1 Lot @ 93.4500 | Stop-Loss Trigger 93.3500 | Target 1 93.6500

5. Execution:
   You click 'EXECUTE'. The system places:
   - Order #1: Buy LIMIT 1 Lot USDINR26DECFUT @ 93.4500 (Filled)
   - Order #2: Sell SL USDINR26DECFUT Trigger 93.3500, Limit 93.3450 (Trigger Pending)
   Total Risk at stake: Exactly 10 paise = ₹100.

6. Market Moves to 93.6000 (+15 paise gain, +₹150 profit):
   - The Risk Manager alerts: "Milestone 1 reached (+15p)".
   - You click "Trail to Breakeven": SL Order #2 is modified to 93.4700 (Cost + 2p).
   - Your trade is now 100% mathematically risk-free.

7. Market hits Target 1 at 93.6500 (+20 paise gain, +₹200 gross):
   - 50% profit booked or SL stepped down to lock in +15 paise (+₹150 net cash).
```

---

## 9. Hard Risk Guardrails & Execution Rules

| Risk Parameter | Hard Rule | System Enforcement |
| :--- | :--- | :--- |
| **Max Lots Exposure** | Strictly $\le 2$ Lots (2,000 units) | Orders exceeding 2 lots total active + pending are rejected. |
| **Max Risk per Trade** | Strictly ₹100 to ₹200 max | Stop-loss distance is constrained to 10–20 paise. |
| **Daily Loss Limit** | Hard circuit breaker at ₹250 | All order placement disabled for the day if net PnL $\le -₹250$. |
| **Exchange Tick Rounding** | Exact 0.0025 multiples for CDS | All prices rounded via `round_to_tick()`. Prevents Error 16283. |
| **Mandatory Exchange SL** | SL order must sit in order book | Every entry triggers an immediate opposite SL order. |
| **Forbidden Action** | Never average down a loser | Adding to an open losing position is blocked by code constraint. |

---

## 10. Troubleshooting & FAQ

### Q: Why did the audit return `NO_TRADE_WAIT`?
**A**: One of the 4 quantitative pillars failed (e.g. ADX was $< 20.0$, the DMI spread was $< 5.0$, or price was pushing directly into an opposing pivot level). The system is designed to keep you in cash during low-probability regimes.

### Q: How do I trade with real money instead of paper simulation?
**A**: 
1. Obtain your daily access token from your broker developer portal and configure it in `.env`.
2. Set `ENABLE_LIVE_ORDER_ROUTING=true` in `.env`.
3. The system will route live orders directly to your broker exchange terminal.

### Q: What database is used?
**A**: By default, the engine uses local high-speed SQLite (`market_data.db`). For institutional setups, set `DATABASE_URL=postgresql://user:pass@host:5432/db` in `.env` to connect to PostgreSQL.

---

## Documentation Links (Relative Paths)
- [Root Setup & Stock AI Guide](../README.md)
- [Python Analytics Engine Guide](../Python%20logic/README.md)
- [Installation Guide](docs/installation_guide.md)
- [Windows Setup Guide](docs/windows_setup_guide.md)
- [Gemini Setup Guide](docs/gemini_setup_guide.md)
- [Backtesting Guide](docs/backtesting_guide.md)
- [Streamlit Guide](docs/streamlit_guide.md)
- [User Guide & Benefits Deep-Dive](docs/user_guide_and_benefits.md)
- [Stock AI Predictor Page](web/pages/5_Stock_AI_Predictor.py) | [ML Predictor](stock_ai/ml_predictor.py) | [AI Analyst Agent](stock_ai/ai_agent.py)
- [Environment Template](.env.example) | [Requirements](requirements.txt) | [CLI](cli.py)

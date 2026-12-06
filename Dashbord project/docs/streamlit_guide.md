# Streamlit Web Dashboard Guide

Comprehensive manual for navigating, interacting with, and extending the Quantitative Trading & Risk Co-Pilot Streamlit application.

---

## 1. Launching the Dashboard

From the project root directory (`D:\Work\zerodha-mcp`):

```bash
# Using the bootstrap launcher:
python run_dashboard.py

# Or directly with Streamlit:
streamlit run web/app.py
```

The application will start and open automatically at:
```text
Local URL: http://localhost:8501
Network URL: http://192.168.x.x:8501
```

---

## 2. Multi-Page Architecture Overview

The dashboard is structured into 4 specialized pages accessible from the left sidebar:

```text
web/
├── app.py                      # Main Portfolio Overview & Dashboard Hub
└── pages/
    ├── 1_Live_Trading_Copilot.py # Live Account State, 4-Pillar Audit, Order Routing
    ├── 2_Backtest_Analytics.py   # Backtesting Suite, Monthly Heatmap, Distributions
    ├── 3_Strategy_Lab.py         # Multi-Strategy Benchmarking & Monte Carlo Modeling
    └── 4_System_Health.py        # Broker API, Gemini AI, Database & Risk Diagnostics
```

---

## 3. Page-by-Page Feature Tour

### Page 1: Main Portfolio Overview (`app.py`)
- **Key Metric Cards**: Working Capital (₹8,800), Realized Net Profit, Win Rate, Total Trades Recorded, Max Exposure Ceiling.
- **Sidebar Status Pills**:
  - `Kite Broker`: Shows `Connected` when access token is active, or `Simulated Mode` for risk-free sandbox testing.
  - `Gemini AI`: Shows `Online` when `GEMINI_API_KEY` is loaded, or `Heuristic Fallback` for local calculation.
- **Performance & Visualizations Tab**:
  - Interactive **Monthly Heatmap** matrix.
  - **Market Regime Distribution** and **Trade Distribution** side-by-side.
  - **AI Confidence Distribution** calibration curve.
- **Recent Trade Ledger**: Paginated, sortable table of all executed trades with PnL, exit reasons, and timestamps.
- **Reseed Sample Data Button**: Seeds 180 days of realistic market data with one click.

---

### Page 2: Live Trading Co-Pilot (`1_Live_Trading_Copilot.py`)
- **Live Account Audit**:
  - Queries active positions in Zerodha Kite, live CDS LTP, and free margin.
  - Audits pending orders sitting on the exchange order book.
- **Stage 1: 4-Pillar Technical & Order-Flow Scorecard**:
  - **Pillar 1**: 15m DMI (+DI, -DI), ADX, and Directional Spread.
  - **Pillar 2**: Candle structure and nearest Daily Pivots (S1, S2, P, R1, R2).
  - **Pillar 3**: Volume bar vs 20-period Volume Moving Average (VMA).
  - **Pillar 4**: Level-2 order book depth (Buy vs Sell queue) and Spot USDINR=X basis.
- **Stage 2: Gemini AI Double-Confirmation Gate**:
  - Select proposed action (`SHORT` or `LONG`).
  - Click **Run Live Gemini 4-Pillar Audit**.
  - Displays affirmative verdict or no-trade wait, calibrated confidence score, mathematical reasoning, and full execution blueprint.
  - If affirmative, click **EXECUTE AFFIRMATIVE ORDER PAIR NOW** to immediately place the Limit Entry order + mandatory exchange Stop-Loss.

---

### Page 3: Backtest Analytics (`2_Backtest_Analytics.py`)
- **Interactive Controls**:
  - Select trading strategy: `DMI_ADX_Trend_System`, `Pivot_Mean_Reversion`, `Volatility_Breakout_System`.
  - Adjust Initial Capital, Lots per trade, Statutory Friction (₹/trade), and Slippage (ticks).
- **Executive KPIs**: Net Profit, Win Rate, Sharpe Ratio (Rf = 6.5%), Sortino Ratio, Max Drawdown %, Profit Factor, Expectancy.
- **Dedicated Analytical Tabs**:
  1. **Monthly Heatmap**: Interactive Plotly heatmap with custom green-to-red color grading.
  2. **Strategy Equity Curve**: High-resolution portfolio equity progression.
  3. **Market Regime Distribution**: Donut breakdown of market conditions and PnL contribution per regime.
  4. **Trade Distribution**: Histogram of winners vs losers and trade duration vs return scatter.
  5. **AI Confidence Distribution**: Gemini confidence score histogram and calibration curve.
- **Export**: One-click download of the complete backtested trade ledger as a CSV file.

---

### Page 4: Strategy Lab (`3_Strategy_Lab.py`)
- **Cross-Strategy Benchmarking Scorecard**: Side-by-side comparison of all three core strategies on the exact same dataset.
- **Multi-Line Equity Comparison**: Superimposed equity curves to assess alpha diversification.
- **Strategy Radar Profile**: Multi-dimensional risk scorecard (Win Rate, Profit Factor, Sharpe, Sortino, Drawdown Protection).
- **Monte Carlo Simulation**: Runs 500 stochastic portfolio projections to model sequence risk and determine 5th-to-95th percentile drawdown depth.

---

### Page 5: System Health (`4_System_Health.py`)
- **Broker Diagnostics**: Inspects API key status, token validity, user profile, and base URL.
- **Gemini AI Diagnostics**: Tests model connectivity and measures round-trip inference latency in seconds.
- **Database Storage Health**: Displays real-time record counts for candles, orders, trades, regimes, backtest runs, and AI audit logs.
- **Configuration Inspector**: Audits all active risk guardrails, tick sizes, and environment variables.

---

## 4. UI Customization & Theming

The dashboard uses Streamlit's native dark theme with custom CSS styling located in `web/app.py`.

To modify the theme manually, edit or create `.streamlit/config.toml`:

```toml
[theme]
base = "dark"
primaryColor = "#38bdf8"
backgroundColor = "#0f172a"
secondaryBackgroundColor = "#1e293b"
textColor = "#f8fafc"
font = "sans serif"

[server]
headless = false
port = 8501
enableCORS = false
```

# Comprehensive User Guide & Quantitative Benefits Manual

This document provides a deep dive into using the Quantitative Trading Risk Pilot & Copilot, interpreting every output, and understanding the financial and mathematical advantages of this system.

---

## 1. How This System Benefits You (The Quantitative Edge)

Most retail and discretionary algorithmic traders lose capital not because of poor entries, but because of **poor risk architecture and emotional decision-making**. Here is how this platform alters that dynamic:

### Comparison: Traditional Trading vs. The Quantitative Risk Pilot

| Trading Dimension | Traditional Discretionary Trading | With Quantitative Risk Pilot |
| :--- | :--- | :--- |
| **Trade Selection** | Subjective, based on gut feeling, news, or twitter noise. | **4-Pillar Quantitative Gate**: Must pass 15m DMI/ADX, Pivots, Volume, and Order Depth. |
| **Risk per Trade** | Random, often 5%–20% of account, leading to blow-ups. | **Strictly capped at ₹100–₹200** per trade (10 paise Stop-Loss on ₹8,800 capital). |
| **Stop-Loss Discipline**| Mental stops that get moved or ignored when price drops. | **Mandatory Exchange SL Limit Order** placed automatically at the moment of entry. |
| **Profit Taking** | Panic-closing early at +3 paise profit; missing runners. | **Mechanical Stepped Targets**: T1 (+20p) for 50% book, T2 (+35p) for runners. |
| **Winning Trade Protection** | Watching a +20 paise gain reverse into a -15 paise loss. | **Stepped Trailing Stop**: At +15p, SL trails to Cost (+2p buffer). Trade is risk-free. |
| **Market Regime Awareness** | Trading trend strategies during low-volatility chop. | **Regime Classifier**: Blocks breakout trades when ADX < 20.0 or Spread < 5.0. |
| **Execution Errors** | Order rejections due to invalid tick sizes (0.0025 CDS). | **100% Tick Rounding**: Eliminates Kite Error 16283. |
| **Audit Trail & Learning**| Trades forgotten; no feedback loop on strategy quality. | **Full ORM & Plotly Analytics**: Monthly heatmaps, regime breakdowns, AI calibration. |

---

## 2. Daily Step-by-Step User Journey

### Morning Setup (8:45 AM – 9:00 AM IST)
1. **Open Terminal / PowerShell** in the `./Dashbord project` directory.
2. **Activate Virtualenv**:
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
3. **Generate Daily Broker Token**:
   - Open your browser to the login URL shown in `cli.py` or `web/pages/4_System_Health.py`.
   - Log into Zerodha/Upstox/Sahi with TOTP.
   - Paste the `request_token` into the session generation command to refresh `KITE_ACCESS_TOKEN` in `.env`.
4. **Launch Dashboard**:
   ```powershell
   python run_dashboard.py
   ```

---

### Active Market Hours (9:00 AM – 5:00 PM IST)

#### Scenario A: Auditing an Intraday Trade Opportunity
1. You notice USD/INR currency futures (`USDINR26DECFUT`) breaking out.
2. In the Streamlit UI, go to **`1_Live_Trading_Copilot`**.
3. Review the **Stage 1: 4-Pillar Scorecard**:
   - Is **Pillar 1** Green? (ADX $\ge 22.0$ and Directional Spread $\ge 5.0$).
   - Is **Pillar 2** Green? (Price is above Daily Pivot P and away from S1/S2 support).
   - Is **Pillar 3** Green? (Volume $\ge 1.0\times$ 20-VMA).
   - Is **Pillar 4** Green? (Buyers dominate order book; spot basis is positive).
4. Click **`Run Live Gemini 4-Pillar Audit`**.
5. Read Gemini's **Mathematical Reasoning**:
   - If verdict is `AFFIRMATIVE_LONG`: Review the generated 1:3 R:R blueprint.
   - If verdict is `NO_TRADE_WAIT`: **Do not trade**. The market is in chop.
6. Click **`EXECUTE VIA BROKER NOW`**:
   - Entry order filled at market/limit.
   - Protective SL order is sitting live on the exchange.

#### Scenario B: Managing an Active Position
1. Market rallies $+15$ paise in your direction (+₹150 gain).
2. The Risk Manager displays: **"Milestone 1 reached (+15p)"**.
3. Click **"Trail to Breakeven"**:
   - Stop-Loss is updated to Entry $+0.0200$ (covering brokerage and friction).
   - You can now step away from the screen; this trade cannot lose money.
4. Market hits Target 1 (+20 paise, +₹200):
   - 50% of position is closed.
   - SL is stepped down to lock in $+15$ paise (+₹150 net profit) on the remaining runner.

---

### Evening Review (5:30 PM IST)
1. Go to **`2_Backtest_Analytics`** or the main page.
2. Check the **Recent Trade Ledger**:
   - Review executed trades, exit reasons (`TARGET_1`, `TARGET_2`, `TRAILING_SL`, `STOP_LOSS`), and net PnL.
3. Inspect the **Monthly Heatmap** to confirm your month-to-date return progress.
4. Inspect the **Market Regime Distribution** to verify whether today's profits aligned with the prevailing regime.

---

## 3. Understanding the Outputs (Visual & Analytical)

### 1. Monthly Heatmap Matrix
- **Rows**: Calendar Years (e.g., 2025, 2026).
- **Columns**: Months Jan through Dec, plus **Year_Total**.
- **Values**: Percentage return on initial working capital ($₹8,800$).
- **Color Coding**:
  - Green ($>0\%$): Profitable months.
  - Dark Slate ($0\%$): Flat / Break-even months.
  - Red ($<0\%$): Drawdown months.
- **Diagnostic Action**: If multiple consecutive months are red, inspect the Regime Distribution to see if the market entered an extended low-volatility chop.

### 2. Strategy Radar Profile
- Five normalized dimensions ($0 - 10$ scale):
  1. **Win Rate**: Scaled from 0% to 100%.
  2. **Profit Factor**: Gross Profit / Gross Loss ratio.
  3. **Sharpe Ratio**: Excess return over risk-free rate.
  4. **Sortino Ratio**: Excess return over downside risk.
  5. **Drawdown Protection**: $10 - \text{Max Drawdown \%}$.
- **Diagnostic Action**: A balanced pentagon indicates an all-weather strategy; an asymmetric shape reveals high win-rate but large tail-risk losses.

### 3. Market Regime Distribution
- **Donut Chart**: Proportion of time spent in each market regime:
  - `TRENDING_BULLISH`
  - `TRENDING_BEARISH`
  - `CHOPPY_MEAN_REVERTING`
  - `VOLATILITY_BREAKOUT`
  - `LOW_VOLATILITY_SQUEEZE`
- **Bar Chart**: Net PnL (₹) and Win Rate (%) per regime.
- **Diagnostic Action**: Ensures you only deploy trend strategies when the regime is trending, and pivot mean-reversion strategies when the regime is choppy.

### 4. Trade PnL & Duration Distribution
- **Left Panel (Histogram)**: Visualizes the distribution of trade PnLs.
  - Losses should be sharply cut off at $-10$ paise ($-₹100$).
  - Wins should display a long right tail extending to $+20$ to $+35$ paise ($+₹200$ to $+₹350$).
- **Right Panel (Scatter Plot)**: Holding duration in hours vs PnL in paise.
  - Shows whether longer holding times yield larger swing profits or whether trades decay over time.

### 5. Gemini AI Calibration Curve
- **Left Panel**: Distribution of AI confidence scores ($0.40 - 1.00$).
- **Right Panel**: Calibration bars comparing predicted confidence brackets against actual realized win rates:
  - Bracket $70\% - 80\% \rightarrow \approx 70\% - 75\%$ empirical win rate.
  - Bracket $80\% - 90\% \rightarrow \approx 80\% - 85\%$ empirical win rate.
  - Bracket $90\% - 100\% \rightarrow \approx 90\%+$ empirical win rate.
- **Diagnostic Action**: Validates that Gemini's high conviction trades deliver a measurable statistical edge.

---

## 4. Database Schema Outputs (`market_data.db`)

All data is stored in standard relational tables accessible via Python ORM or raw SQL:

1. **`candles`**: 15m and 1d OHLCV data with Open Interest (`oi`).
2. **`orders`**: Complete audit trail of every Limit, SL, and Market order placed.
3. **`trades`**: Closed trades with gross PnL, statutory friction, net PnL, paise delta, exit reason, and AI confidence score.
4. **`market_regimes`**: Chronological log of classified regimes, ADX, DMI, and daily pivots.
5. **`strategy_performance`**: Daily performance snapshots (Sharpe, Sortino, Win Rate, Drawdown).
6. **`backtest_runs`**: Historical backtest experiments and parameter configurations.
7. **`copilot_audit_logs`**: Full record of every Gemini AI audit, scorecard ratings, and user confirmations.

---

## 5. Summary: Your Quantitative Edge

By replacing emotional discretionary execution with this two-stage quantitative gate:
1. **Your downside is mathematically limited** to ₹100–₹200 per trade.
2. **Your winners are systematically protected** through stepped trailing stops.
3. **You never trade in low-probability chop**, protecting your capital for high-momentum institutional trends.
4. **You maintain an institutional-grade visual ledger** to continuously refine your edge.

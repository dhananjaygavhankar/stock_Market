# Backtesting Guide

Comprehensive manual for quantitative backtesting, parameter optimization, risk modeling, and visual analytics interpretation.

---

## 1. Quantitative Backtesting Philosophy

Algorithmic trading models often look great in naive backtests only to fail in live markets due to unaccounted market frictions. This backtesting engine is built on **Realistic Execution Modeling**:

1. **Exchange Tick Boundaries**: All entries, stop losses, and target exits are strictly rounded to exchange tick boundaries (0.0025 for CDS, 0.05 for NSE).
2. **Statutory Friction & Slippage**: Every simulated trade incurs round-trip brokerage, STT, exchange fees, and GST (~₹35/trade), plus user-configurable slippage.
3. **No Lookahead Bias**: Technical indicators (DMI, ADX, VWAP, Pivots) use only closed candle data ($t-1$) before placing simulated orders on bar $t$.
4. **Realistic Stop-Loss Triggers**: High and Low extremes within each candle are checked to detect intrabar stop-loss hits accurately.

---

## 2. Core Strategies Included

### 1. DMI & ADX Trend Following (`DMITrendStrategy`)
- **Premise**: Captures institutional directional runs when ADX exceeds 22.0 and DMI spread exceeds 5.0.
- **Entry Long**: $+DI > -DI$, Spread $\ge 5.0$, $ADX \ge 22.0$, $Close \ge VWAP$.
- **Entry Short**: $-DI > +DI$, Spread $\ge 5.0$, $ADX \ge 22.0$, $Close \le VWAP$.
- **Default Risk**: 10 paise Stop-Loss, 20 paise T1, 35 paise T2.

### 2. Classical Pivot Reversal (`PivotReversalStrategy`)
- **Premise**: Fades extreme price extensions at S2/S3 and R2/R3 during low-ADX range regimes ($ADX < 20.0$).
- **Target**: Mean reversion back to Daily Pivot (P).

### 3. Volatility Breakout (`VolatilityBreakoutStrategy`)
- **Premise**: Enters high-momentum directional breakouts when price punches through Bollinger Bands accompanied by relative volume surges ($Vol \ge 1.3\times VMA$).

---

## 3. Interpreting Performance Metrics

| Metric | Formula / Meaning | Healthy Benchmark |
| :--- | :--- | :--- |
| **Win Rate** | $\frac{\text{Winning Trades}}{\text{Total Trades}} \times 100$ | $55\% - 75\%$ |
| **Profit Factor** | $\frac{\text{Gross Profits}}{\text{Gross Losses}}$ | $> 1.8$ |
| **Sharpe Ratio** | $\frac{R_p - R_f}{\sigma_p} \times \sqrt{252}$ ($R_f = 6.5\%$) | $> 1.5$ (Excellent if $> 2.0$) |
| **Sortino Ratio** | $\frac{R_p - R_f}{\sigma_{\text{downside}}} \times \sqrt{252}$ | $> 2.0$ |
| **Max Drawdown** | Peak-to-trough maximum equity loss in % | $< 8.0\%$ of capital |
| **Expectancy** | $(P_{\text{win}} \times \text{Avg Win}) - (P_{\text{loss}} \times \text{Avg Loss})$ | $> +₹80$ per lot |

---

## 4. Visual Diagnostics Tour

### 1. Monthly Heatmap
- Visualizes monthly returns across years in a color-coded matrix.
- **Green cells** reflect profitable months; **red cells** reflect drawdown months.
- Look for consistency across all quarters rather than single outlier windfalls.

### 2. Strategy Comparison
- Compares multiple strategies side-by-side using unified cumulative equity curves and radar profiles.
- Shows how combining a trend-following system with a mean-reverting system stabilizes portfolio drawdown.

### 3. Market Regime Distribution
- Displays which percentage of time the market spent in Trending, Choppy, or Breakout regimes.
- Illustrates whether strategy profits are concentrated in trending regimes or choppy ranges.

### 4. Trade Distribution
- Histogram of trade outcomes showing positive right-side skew (cut losses short at 10 paise, let runners ride to 35 paise).
- Scatter plot of holding duration vs return in paise.

### 5. Confidence Distribution
- Compares Gemini AI predicted confidence against actual realized win rates.
- Validates model calibration: higher confidence trades must demonstrate higher empirical win rates.

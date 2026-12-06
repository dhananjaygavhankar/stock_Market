"""
Market Regime Distribution Component.
Visualizes regime frequencies (Donut Chart) and strategy win rate/PnL distribution
across different macro and micro market regimes.
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from backtest.metrics import generate_market_regime_distribution

def render_market_regime_distribution(trades_df: pd.DataFrame) -> go.Figure:
    """
    Renders dual-panel Market Regime Distribution:
    1. Regime Share (Donut Chart)
    2. Realized Net PnL and Win Rate by Regime (Bar Chart)
    """
    regime_summary = generate_market_regime_distribution(trades_df)

    if regime_summary.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="No market regime data available",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color="#94a3b8")
        )
        fig.update_layout(template="plotly_dark", height=320)
        return fig

    fig = make_subplots(
        rows=1, cols=2,
        specs=[[{"type": "domain"}, {"type": "xy"}]],
        subplot_titles=("<b>Regime Frequency Breakdown</b>", "<b>Net PnL by Regime (₹)</b>")
    )

    color_map = {
        "TRENDING_BULLISH": "#10b981",
        "TRENDING_BEARISH": "#ef4444",
        "CHOPPY_MEAN_REVERTING": "#64748b",
        "VOLATILITY_BREAKOUT": "#f59e0b",
        "LOW_VOLATILITY_SQUEEZE": "#8b5cf6"
    }

    colors = [color_map.get(r, "#38bdf8") for r in regime_summary["market_regime"]]

    # Panel 1: Donut Chart
    fig.add_trace(
        go.Pie(
            labels=regime_summary["market_regime"],
            values=regime_summary["total_trades"],
            hole=0.55,
            marker=dict(colors=colors),
            textinfo="label+percent",
            hoverinfo="label+value+percent"
        ),
        row=1, col=1
    )

    # Panel 2: PnL by Regime Bar Chart
    fig.add_trace(
        go.Bar(
            x=regime_summary["market_regime"],
            y=regime_summary["net_pnl"],
            marker=dict(
                color=regime_summary["net_pnl"].apply(lambda x: "#10b981" if x >= 0 else "#ef4444")
            ),
            text=regime_summary.apply(lambda r: f"₹{r['net_pnl']:,.0f} ({r['win_rate']}%)", axis=1),
            textposition="auto",
            hovertemplate="<b>%{x}</b><br>Net PnL: ₹%{y:,.2f}<extra></extra>"
        ),
        row=1, col=2
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0)",
        plot_bgcolor="rgba(15, 23, 42, 0)",
        showlegend=False,
        margin=dict(l=30, r=30, t=50, b=40),
        height=340
    )
    fig.update_yaxes(gridcolor="#334155", row=1, col=2)
    fig.update_xaxes(tickangle=-15, gridcolor="#334155", row=1, col=2)

    return fig

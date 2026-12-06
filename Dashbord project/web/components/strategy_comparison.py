"""
Strategy Comparison Component.
Generates multi-strategy benchmark comparisons: cumulative equity trajectories,
radar risk scorecards, and key statistical ranking metrics.
"""

from typing import List, Dict, Any
import plotly.graph_objects as go
import pandas as pd

def render_strategy_equity_comparison(strategy_results: List[Dict[str, Any]]) -> go.Figure:
    """
    Renders multi-strategy cumulative equity curves on a single unified timeline.
    """
    fig = go.Figure()
    colors = ["#38bdf8", "#34d399", "#f472b6", "#fbbf24", "#a78bfa"]

    if not strategy_results:
        fig.add_annotation(
            text="No strategy comparison data available",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color="#94a3b8")
        )
        fig.update_layout(template="plotly_dark", height=350)
        return fig

    for idx, res in enumerate(strategy_results):
        strat_name = res.get("strategy_name", f"Strategy {idx+1}")
        eq_df = res.get("equity_curve", pd.DataFrame())
        if eq_df.empty:
            continue

        color = colors[idx % len(colors)]
        fig.add_trace(go.Scatter(
            x=eq_df["timestamp"],
            y=eq_df["equity"],
            mode="lines",
            name=strat_name,
            line=dict(color=color, width=2.5),
            hovertemplate="<b>%{fullData.name}</b><br>Date: %{x}<br>Equity: ₹%{y:,.2f}<extra></extra>"
        ))

    fig.update_layout(
        title=dict(
            text="<b>Cumulative Equity Curve by Strategy (₹)</b>",
            font=dict(size=16, color="#f8fafc")
        ),
        xaxis=dict(title="Timestamp", gridcolor="#334155"),
        yaxis=dict(title="Portfolio Equity (₹)", gridcolor="#334155"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0)",
        plot_bgcolor="rgba(15, 23, 42, 0)",
        margin=dict(l=40, r=40, t=60, b=40),
        height=380
    )

    return fig

def render_strategy_metrics_radar(strategy_results: List[Dict[str, Any]]) -> go.Figure:
    """
    Renders a Radar Chart comparing Win Rate, Profit Factor, Sharpe Ratio, Sortino Ratio, and Drawdown Protection.
    """
    fig = go.Figure()
    categories = ["Win Rate (%)", "Profit Factor", "Sharpe Ratio", "Sortino Ratio", "DD Protection (10 - DD%)"]
    colors = ["#38bdf8", "#34d399", "#f472b6", "#fbbf24"]

    for idx, res in enumerate(strategy_results):
        metrics = res.get("metrics", {})
        strat_name = res.get("strategy_name", f"Strategy {idx+1}")

        win_rate_norm = float(metrics.get("win_rate", 50.0)) / 10.0  # Scale 0-10
        pf_norm = min(10.0, float(metrics.get("profit_factor", 1.5)) * 2.0)
        sharpe_norm = min(10.0, float(metrics.get("sharpe_ratio", 1.0)) * 3.0)
        sortino_norm = min(10.0, float(metrics.get("sortino_ratio", 1.0)) * 2.5)
        dd_prot = max(0.0, 10.0 - float(metrics.get("max_drawdown_pct", 5.0)))

        values = [win_rate_norm, pf_norm, sharpe_norm, sortino_norm, dd_prot]
        values.append(values[0])  # Close radar loop

        fig.add_trace(go.Scatterpolar(
            r=values,
            theta=categories + [categories[0]],
            fill="toself",
            name=strat_name,
            line=dict(color=colors[idx % len(colors)], width=2),
            opacity=0.6
        ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 10], color="#94a3b8", gridcolor="#334155"),
            bgcolor="rgba(15, 23, 42, 0)"
        ),
        title=dict(
            text="<b>Risk-Adjusted Strategy Radar Profile</b>",
            font=dict(size=16, color="#f8fafc")
        ),
        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5),
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0)",
        margin=dict(l=40, r=40, t=50, b=60),
        height=380
    )

    return fig

"""
Confidence Distribution & Calibration Component.
Analyzes Google Gemini AI confidence scores: distribution histograms,
model calibration curves (predicted confidence vs realized win rate), and tier performance.
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from backtest.metrics import generate_confidence_distribution_data

def render_confidence_distribution(trades_df: pd.DataFrame) -> go.Figure:
    """
    Renders dual-panel AI Confidence Distribution:
    1. Confidence Score Histogram (0.4 - 1.0)
    2. Reliability / Calibration Curve (Predicted Confidence vs Actual Realized Win Rate)
    """
    if trades_df.empty or "ai_confidence" not in trades_df.columns:
        fig = go.Figure()
        fig.add_annotation(
            text="No AI confidence data available",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color="#94a3b8")
        )
        fig.update_layout(template="plotly_dark", height=340)
        return fig

    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=("<b>AI Confidence Score Histogram</b>", "<b>Model Calibration (Win Rate by Confidence)</b>")
    )

    conf_scores = trades_df["ai_confidence"]

    # Panel 1: Histogram of Confidence Scores
    fig.add_trace(
        go.Histogram(
            x=conf_scores,
            nbinsx=12,
            name="Confidence Scores",
            marker=dict(color="#6366f1", line=dict(color="#4338ca", width=1)),
            opacity=0.85,
            hovertemplate="Confidence: %{x:.2f}<br>Count: %{y}<extra></extra>"
        ),
        row=1, col=1
    )

    # Panel 2: Calibration Curve
    calib_df = generate_confidence_distribution_data(trades_df)

    if not calib_df.empty:
        fig.add_trace(
            go.Bar(
                x=calib_df["confidence_bin"].astype(str),
                y=calib_df["win_rate"],
                name="Realized Win Rate",
                marker=dict(color="#38bdf8"),
                text=calib_df.apply(lambda r: f"{r['win_rate']:.1f}%\n(N={r['trades_count']})", axis=1),
                textposition="auto",
                hovertemplate="Bin: %{x}<br>Win Rate: %{y:.1f}%<extra></extra>"
            ),
            row=1, col=2
        )

        # Baseline expected rate line
        fig.add_trace(
            go.Scatter(
                x=calib_df["confidence_bin"].astype(str),
                y=[55, 65, 75, 85, 95][:len(calib_df)],
                name="Theoretical Expected Rate",
                mode="lines+markers",
                line=dict(color="#fbbf24", dash="dash", width=2),
                hovertemplate="Target: %{y}%<extra></extra>"
            ),
            row=1, col=2
        )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0)",
        plot_bgcolor="rgba(15, 23, 42, 0)",
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=40, t=60, b=40),
        height=340
    )

    fig.update_xaxes(title="Gemini Confidence Score", gridcolor="#334155", row=1, col=1)
    fig.update_yaxes(title="Trade Count", gridcolor="#334155", row=1, col=1)

    fig.update_xaxes(title="Confidence Bracket", gridcolor="#334155", row=1, col=2)
    fig.update_yaxes(title="Realized Win Rate (%)", range=[0, 105], gridcolor="#334155", row=1, col=2)

    return fig

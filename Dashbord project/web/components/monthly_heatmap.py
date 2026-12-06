"""
Monthly Heatmap Component.
Renders an interactive Year x Month returns matrix using Plotly with custom color gradient,
cell annotations, and annual summary totals.
"""

import plotly.graph_objects as go
import pandas as pd
from backtest.metrics import generate_monthly_heatmap_data

def render_monthly_heatmap(trades_df: pd.DataFrame, initial_capital: float = 8800.0) -> go.Figure:
    """
    Builds Plotly Monthly Heatmap Figure.
    Shows monthly percentage returns across years with color scale from red (negative) to green (positive).
    """
    heatmap_df = generate_monthly_heatmap_data(trades_df, initial_capital)
    if heatmap_df.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="No trade data available for Monthly Heatmap",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color="#94a3b8")
        )
        fig.update_layout(template="plotly_dark", height=280)
        return fig

    # Separate Year_Total for distinct display if desired, or keep as right-most column
    z_values = heatmap_df.values
    x_labels = list(heatmap_df.columns)
    y_labels = [str(y) for y in heatmap_df.index]

    # Create formatted text annotations for each cell
    text_annotations = []
    for row in z_values:
        text_row = []
        for val in row:
            if pd.isna(val) or val == 0:
                text_row.append("0.0%")
            elif val > 0:
                text_row.append(f"+{val:.1f}%")
            else:
                text_row.append(f"{val:.1f}%")
        text_annotations.append(text_row)

    max_val = max(abs(heatmap_df.values.min()), abs(heatmap_df.values.max()), 5.0)

    fig = go.Figure(data=go.Heatmap(
        z=z_values,
        x=x_labels,
        y=y_labels,
        text=text_annotations,
        texttemplate="%{text}",
        textfont={"size": 12, "color": "white", "family": "Arial, sans-serif"},
        colorscale=[
            [0.0, "#dc2626"],   # Deep Red (negative)
            [0.5, "#1e293b"],   # Neutral Dark Slate (zero)
            [1.0, "#16a34a"]    # Vibrant Green (positive)
        ],
        zmid=0.0,
        zmin=-max_val,
        zmax=max_val,
        colorbar=dict(
            title="Return %",
            ticksuffix="%",
            thickness=14,
            tickcolor="#94a3b8"
        ),
        hoverongaps=False
    ))

    fig.update_layout(
        title=dict(
            text="<b>Monthly Returns Matrix (Heatmap)</b>",
            font=dict(size=16, color="#f8fafc")
        ),
        xaxis=dict(
            title="Month",
            tickangle=0,
            tickfont=dict(color="#cbd5e1"),
            gridcolor="#334155"
        ),
        yaxis=dict(
            title="Year",
            autorange="reversed",
            tickfont=dict(color="#cbd5e1"),
            gridcolor="#334155"
        ),
        template="plotly_dark",
        paper_bgcolor="rgba(15, 23, 42, 0)",
        plot_bgcolor="rgba(15, 23, 42, 0)",
        margin=dict(l=40, r=40, t=50, b=40),
        height=320
    )

    return fig

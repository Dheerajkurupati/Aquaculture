"""
Water Quality Historical Analysis and Trend Visualization Module.

Computes parameter metrics, moving averages, and interactive Plotly time-series charts.
"""

from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from aquaculture.config import WATER_QUALITY_THRESHOLDS

def compute_water_summary_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """Computes basic statistical metrics for available water parameters."""
    params = ["temperature", "ph", "dissolved_oxygen", "ammonia", "turbidity"]
    metrics = {}
    
    for p in params:
        if p in df.columns and df[p].notna().any():
            series = df[p].dropna()
            metrics[p] = {
                "latest": round(series.iloc[-1], 2),
                "mean": round(series.mean(), 2),
                "min": round(series.min(), 2),
                "max": round(series.max(), 2),
                "std": round(series.std(), 2) if len(series) > 1 else 0.0,
                "count": int(len(series)),
                "unit": WATER_QUALITY_THRESHOLDS[p]["unit"]
            }
        else:
            metrics[p] = None

    return metrics

def build_parameter_trend_chart(
    df: pd.DataFrame,
    parameter: str,
    title: Optional[str] = None
) -> go.Figure:
    """
    Builds an interactive, aesthetic Plotly chart with optimal tolerance bands.
    """
    if parameter not in df.columns or df[parameter].isna().all():
        fig = go.Figure()
        fig.add_annotation(
            text=f"No data available for parameter: {parameter}",
            showarrow=False,
            font=dict(size=14, color="#718096")
        )
        return fig

    clean_df = df.dropna(subset=["timestamp", parameter]).sort_values("timestamp")
    thr = WATER_QUALITY_THRESHOLDS.get(parameter, {})
    unit = thr.get("unit", "")
    chart_title = title or f"{thr.get('description', parameter.capitalize())} ({unit}) Trend"

    fig = go.Figure()

    # Optimal safe zone shading if available
    opt_min = thr.get("optimal_min")
    opt_max = thr.get("optimal_max")
    if opt_min is not None and opt_max is not None:
        fig.add_hrect(
            y0=opt_min,
            y1=opt_max,
            fillcolor="rgba(72, 187, 120, 0.15)",
            layer="below",
            line_width=0,
            annotation_text="Optimal Safe Range",
            annotation_position="top left",
            annotation_font=dict(size=10, color="#2F855A")
        )

    # Actual measurements line
    fig.add_trace(go.Scatter(
        x=clean_df["timestamp"],
        y=clean_df[parameter],
        mode="lines+markers",
        name=f"Observed {parameter}",
        line=dict(color="#3182CE", width=2.5),
        marker=dict(size=5, color="#2B6CB0"),
        hovertemplate="<b>Date/Time:</b> %{x}<br><b>Value:</b> %{y:.2f} " + unit + "<extra></extra>"
    ))

    # Rolling 4-period moving average if enough points exist
    if len(clean_df) >= 4:
        clean_df["rolling_avg"] = clean_df[parameter].rolling(window=4, min_periods=1).mean()
        fig.add_trace(go.Scatter(
            x=clean_df["timestamp"],
            y=clean_df["rolling_avg"],
            mode="lines",
            name="Moving Average (Trend)",
            line=dict(color="#E53E3E", width=1.5, dash="dash"),
            hovertemplate="<b>Trend:</b> %{y:.2f} " + unit + "<extra></extra>"
        ))

    fig.update_layout(
        title=dict(text=chart_title, font=dict(size=15, color="#2D3748")),
        xaxis=dict(title="Timestamp", gridcolor="#EDF2F7", showgrid=True),
        yaxis=dict(title=f"{parameter.capitalize()} ({unit})", gridcolor="#EDF2F7", showgrid=True),
        margin=dict(l=40, r=40, t=50, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="white",
        paper_bgcolor="white",
        hovermode="x unified"
    )

    return fig

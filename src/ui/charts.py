"""Plotly chart layer with consistent executive styling.

Every chart in the application is built here. Pages must not call
``st.line_chart`` / ``st.bar_chart`` directly: those render with Streamlit's
default palette, sort categorical axes alphabetically (which scrambles ordinal
bands), and bind the mouse wheel to zoom so scrolling over a chart hijacks the
page scroll.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

CHART_BG = "#0f1b2d"
PAPER_BG = "#0a1628"
GRID_COLOR = "#1e3050"
TEXT_COLOR = "#e2e8f0"
MUTED_TEXT = "#94a3b8"
TEAL = "#0d9488"
TEAL_LIGHT = "#14b8a6"
GREEN = "#10b981"
AMBER = "#f59e0b"
RED = "#ef4444"
DEEP_RED = "#991b1b"
INDIGO = "#6366f1"
VIOLET = "#8b5cf6"

ASSET_COLORS = {
    "Adventure Park": "#6366f1",
    "Aquatic Park": "#ef4444",
    "Sports Arena": "#10b981",
    "Entertainment District": "#f59e0b",
    "Motorsport Venue": "#8b5cf6",
}

SENTIMENT_ORDER = ["positive", "neutral", "negative", "very_negative"]
SENTIMENT_COLORS = {
    "positive": GREEN,
    "neutral": AMBER,
    "negative": RED,
    "very_negative": DEEP_RED,
}

STATUS_COLORS = {
    "AI Suggested": INDIGO,
    "Manager Reviewed": VIOLET,
    "Assigned": AMBER,
    "In Progress": TEAL_LIGHT,
    "Implemented": GREEN,
    "Outcome Verified": TEAL,
    "Overdue": RED,
}

# scrollZoom off so the wheel scrolls the page, not the plot.
PLOTLY_CONFIG = {"scrollZoom": False, "displaylogo": False, "displayModeBar": False}


def humanise(label: str) -> str:
    """Turn a snake_case data label into something an executive can read."""
    return str(label).replace("_", " ").strip().capitalize()


def show(fig: go.Figure) -> None:
    """Render a figure with the shared interaction config."""
    st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG)


def _apply_layout(fig: go.Figure, height: int = 340, showlegend: bool = True) -> go.Figure:
    fig.update_layout(
        paper_bgcolor=PAPER_BG,
        plot_bgcolor=CHART_BG,
        font=dict(color=TEXT_COLOR, size=12),
        margin=dict(l=10, r=16, t=16, b=10),
        height=height,
        showlegend=showlegend,
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color=MUTED_TEXT),
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
        ),
        hoverlabel=dict(bgcolor="#111d35", bordercolor=TEAL, font=dict(color=TEXT_COLOR)),
        dragmode=False,
    )
    fig.update_xaxes(
        gridcolor=GRID_COLOR, zeroline=False, title_font=dict(size=11, color=MUTED_TEXT)
    )
    fig.update_yaxes(
        gridcolor=GRID_COLOR, zeroline=False, title_font=dict(size=11, color=MUTED_TEXT)
    )
    return fig


# ---------------------------------------------------------------------------
# Trend charts
# ---------------------------------------------------------------------------

def chart_multi_series_trend(
    pivot: pd.DataFrame,
    y_title: str = "",
    color_map: dict[str, str] | None = None,
    height: int = 340,
) -> go.Figure:
    """Line chart from a date-indexed pivot with one column per series."""
    fig = go.Figure()
    palette = [TEAL_LIGHT, INDIGO, AMBER, GREEN, VIOLET, RED, "#38bdf8", "#f472b6"]
    for i, col in enumerate(pivot.columns):
        colour = (color_map or {}).get(col, palette[i % len(palette)])
        fig.add_trace(
            go.Scatter(
                x=pivot.index,
                y=pivot[col],
                mode="lines",
                name=humanise(col),
                line=dict(color=colour, width=2),
                hovertemplate="%{x|%d %b %Y}<br>%{y:.1f}<extra>" + humanise(col) + "</extra>",
            )
        )
    fig = _apply_layout(fig, height=height)
    fig.update_yaxes(title_text=y_title)
    return fig


def chart_metric_vs_target(
    df: pd.DataFrame,
    metric: str,
    target: float,
    y_title: str = "",
    higher_is_better: bool = True,
    height: int = 340,
) -> go.Figure:
    """Single-metric trend with the target drawn as a reference line.

    The y-axis is scaled to the data plus the target rather than anchored at
    zero, so day-to-day movement stays visible instead of flattening.
    """
    series = df.sort_values("date")
    values = series[metric].astype(float)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=series["date"],
            y=values,
            mode="lines",
            name=humanise(metric),
            line=dict(color=TEAL_LIGHT, width=2.2),
            fill="tozeroy",
            fillcolor="rgba(20,184,166,0.08)",
            hovertemplate="%{x|%d %b %Y}<br>%{y:.1f}<extra></extra>",
        )
    )
    fig.add_hline(
        y=target,
        line_dash="dash",
        line_color=AMBER,
        line_width=1.5,
        annotation_text=f"Target {target:g}",
        annotation_position="top left",
        annotation_font=dict(size=11, color=AMBER),
    )
    fig = _apply_layout(fig, height=height, showlegend=False)

    low = min(float(values.min()), target)
    high = max(float(values.max()), target)
    pad = max((high - low) * 0.15, 1.0)
    fig.update_yaxes(title_text=y_title or humanise(metric), range=[low - pad, high + pad])
    # Keep the "good" direction obvious in the hover ordering.
    fig.update_layout(hovermode="x unified" if higher_is_better else "x")
    return fig


# ---------------------------------------------------------------------------
# Categorical charts
# ---------------------------------------------------------------------------

def chart_horizontal_bar(
    labels: list[str],
    values: list[float],
    colors: list[str] | str = TEAL,
    value_fmt: str = "{:,.0f}",
    x_title: str = "",
    height: int | None = None,
    humanise_labels: bool = True,
) -> go.Figure:
    """Horizontal bars, sorted ascending so the longest sits on top.

    Horizontal orientation keeps long category names readable instead of
    rotating them 90 degrees and truncating them.
    """
    order = sorted(range(len(values)), key=lambda i: values[i])
    labels = [humanise(labels[i]) if humanise_labels else labels[i] for i in order]
    ordered_values = [values[i] for i in order]
    if isinstance(colors, list):
        colors = [colors[i] for i in order]

    fig = go.Figure(
        go.Bar(
            x=ordered_values,
            y=labels,
            orientation="h",
            marker_color=colors,
            text=[value_fmt.format(v) for v in ordered_values],
            textposition="auto",
            textfont=dict(size=11),
            hovertemplate="%{y}: %{x:,.0f}<extra></extra>",
        )
    )
    fig = _apply_layout(fig, height=height or max(220, 34 * len(labels) + 60), showlegend=False)
    fig.update_xaxes(title_text=x_title)
    fig.update_yaxes(showgrid=False)
    return fig


def chart_ordered_bar(
    labels: list[str],
    values: list[float],
    colors: list[str] | str = TEAL,
    y_title: str = "",
    height: int = 300,
) -> go.Figure:
    """Vertical bars that keep the supplied category order.

    Plotly sorts categorical axes by default; ordinal bands such as ageing
    buckets must preserve the order they were given.
    """
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=colors,
            text=[f"{v:,.0f}" for v in values],
            textposition="outside",
            textfont=dict(size=11),
            hovertemplate="%{x}: %{y:,.0f}<extra></extra>",
        )
    )
    fig = _apply_layout(fig, height=height, showlegend=False)
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=labels)
    # Outside labels on the tallest bar clip against the plot edge without
    # headroom above the maximum value.
    top = max(values) if values else 1
    fig.update_yaxes(title_text=y_title, range=[0, top * 1.18])
    fig.update_layout(margin=dict(l=10, r=16, t=26, b=10))
    return fig


def chart_sentiment_distribution(counts: pd.Series, height: int = 300) -> go.Figure:
    """Sentiment donut in fixed positive-to-negative order with fixed colours."""
    ordered = [s for s in SENTIMENT_ORDER if s in counts.index]
    ordered += [s for s in counts.index if s not in SENTIMENT_ORDER]
    values = [int(counts[s]) for s in ordered]

    fig = go.Figure(
        go.Pie(
            labels=[humanise(s) for s in ordered],
            values=values,
            marker=dict(colors=[SENTIMENT_COLORS.get(s, TEAL) for s in ordered]),
            hole=0.55,
            sort=False,
            direction="clockwise",
            textinfo="percent",
            textfont=dict(size=12),
            hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>",
        )
    )
    fig = _apply_layout(fig, height=height)
    fig.update_layout(
        legend=dict(orientation="v", x=1.0, y=0.5, yanchor="middle", xanchor="left"),
        annotations=[
            dict(
                text=f"<b>{sum(values):,}</b><br><span style='font-size:11px'>records</span>",
                x=0.5,
                y=0.5,
                font=dict(size=16, color=TEXT_COLOR),
                showarrow=False,
            )
        ],
    )
    return fig


def chart_journey_heatmap(pivot: pd.DataFrame, height: int = 420) -> go.Figure:
    """Journey stage by sentiment, as share of each stage's feedback."""
    row_totals = pivot.sum(axis=1).replace(0, pd.NA)
    share = pivot.div(row_totals, axis=0).fillna(0) * 100

    fig = go.Figure(
        go.Heatmap(
            z=share.values,
            x=[humanise(c) for c in share.columns],
            y=list(share.index),
            colorscale=[[0, CHART_BG], [0.5, TEAL], [1, AMBER]],
            hovertemplate="%{y} / %{x}<br>%{z:.0f}% of stage feedback<extra></extra>",
            colorbar=dict(title=dict(text="% of stage", font=dict(size=10)), thickness=12),
            customdata=pivot.values,
        )
    )
    fig = _apply_layout(fig, height=height, showlegend=False)
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=False, autorange="reversed")
    return fig


def chart_scatter_cx_vs_commercial(
    summary: pd.DataFrame,
    csat_target: float,
    revenue_target: float,
    height: int = 360,
) -> go.Figure:
    """CX against commercial outcome, quadranted by the two targets."""
    fig = go.Figure()
    for _, row in summary.iterrows():
        asset = row["asset"]
        fig.add_trace(
            go.Scatter(
                x=[row["csat"]],
                y=[row["revenue_per_guest"]],
                mode="markers+text",
                name=asset,
                text=[asset],
                textposition="top center",
                textfont=dict(size=10, color=MUTED_TEXT),
                marker=dict(
                    size=max(14, min(46, row["guest_volume"] / summary["guest_volume"].max() * 46)),
                    color=ASSET_COLORS.get(asset, TEAL),
                    line=dict(width=1, color="#0a1628"),
                    opacity=0.85,
                ),
                hovertemplate=(
                    f"<b>{asset}</b><br>CSAT %{{x:.1f}}%<br>"
                    "Revenue/guest %{y:.0f}<extra></extra>"
                ),
            )
        )
    fig.add_vline(x=csat_target, line_dash="dot", line_color=MUTED_TEXT, line_width=1)
    fig.add_hline(y=revenue_target, line_dash="dot", line_color=MUTED_TEXT, line_width=1)
    fig = _apply_layout(fig, height=height, showlegend=False)
    fig.update_xaxes(title_text="CSAT (%)")
    fig.update_yaxes(title_text="Revenue per guest")
    return fig


def chart_funnel(stages: list[dict], height: int = 380) -> go.Figure:
    """Guest journey funnel. ``stages`` is a list of {stage, value}."""
    fig = go.Figure(
        go.Funnel(
            y=[s["stage"] for s in stages],
            x=[s["value"] for s in stages],
            marker=dict(
                color=[TEAL_LIGHT, TEAL, GREEN, "#0e7490", INDIGO, VIOLET][: len(stages)]
            ),
            textinfo="value+percent initial",
            textfont=dict(size=11),
            connector=dict(line=dict(color=GRID_COLOR, width=1)),
            hovertemplate="%{y}: %{x:,.0f}<extra></extra>",
        )
    )
    fig = _apply_layout(fig, height=height, showlegend=False)
    return fig


def chart_waterfall(benefits: dict[str, float], currency: str = "SAR", height: int = 380) -> go.Figure:
    """Benefit-by-lever waterfall with a closing total."""
    labels = list(benefits.keys())
    values = list(benefits.values())
    total = sum(values)

    fig = go.Figure(
        go.Waterfall(
            x=labels + ["Total"],
            y=values + [total],
            measure=["relative"] * len(values) + ["total"],
            increasing=dict(marker=dict(color=GREEN)),
            decreasing=dict(marker=dict(color=RED)),
            totals=dict(marker=dict(color=TEAL)),
            connector=dict(line=dict(color=GRID_COLOR, width=1)),
            text=[f"{currency} {v:,.0f}" for v in values] + [f"{currency} {total:,.0f}"],
            textposition="outside",
            textfont=dict(size=11),
            hovertemplate="%{x}: " + currency + " %{y:,.0f}<extra></extra>",
        )
    )
    fig = _apply_layout(fig, height=height, showlegend=False)
    fig.update_yaxes(title_text=f"Monthly benefit ({currency})")
    return fig


def chart_opportunity_ranking(summary: pd.DataFrame, height: int | None = None) -> go.Figure:
    """Opportunity Score ranking, coloured by priority band."""
    band_colors = {"Critical": RED, "High": AMBER, "Medium": TEAL_LIGHT, "Low": GREEN}
    ordered = summary.sort_values("opportunity_score")
    fig = go.Figure(
        go.Bar(
            x=ordered["opportunity_score"],
            y=ordered["asset"],
            orientation="h",
            marker_color=[band_colors.get(b, TEAL) for b in ordered["band"]],
            text=[
                f"{s:.0f}  {b}"
                for s, b in zip(ordered["opportunity_score"], ordered["band"])
            ],
            textposition="auto",
            textfont=dict(size=11),
            hovertemplate="%{y}: %{x:.0f}<extra></extra>",
        )
    )
    fig = _apply_layout(fig, height=height or max(220, 40 * len(ordered) + 60), showlegend=False)
    fig.update_xaxes(range=[0, 100], title_text="Opportunity Score")
    fig.update_yaxes(showgrid=False)
    return fig

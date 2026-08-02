"""Plotly chart functions with consistent executive styling."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

CHART_BG = "#0f1b2d"
PAPER_BG = "#0a1628"
GRID_COLOR = "#1e3050"
TEXT_COLOR = "#e2e8f0"
TEAL = "#0d9488"
TEAL_LIGHT = "#14b8a6"
GREEN = "#10b981"
AMBER = "#f59e0b"
RED = "#ef4444"

ASSET_COLORS = {
    "Adventure Park": "#6366f1",
    "Aquatic Park": "#ef4444",
    "Sports Arena": "#10b981",
    "Entertainment District": "#f59e0b",
    "Motorsport Venue": "#8b5cf6",
}

CHART_LAYOUT = dict(
    paper_bgcolor=PAPER_BG,
    plot_bgcolor=CHART_BG,
    font=dict(color=TEXT_COLOR, size=11),
    margin=dict(l=50, r=30, t=40, b=40),
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
    xaxis=dict(gridcolor=GRID_COLOR, showgrid=True),
    yaxis=dict(gridcolor=GRID_COLOR, showgrid=True),
)


def _apply_layout(fig: go.Figure, title: str = "") -> go.Figure:
    fig.update_layout(**CHART_LAYOUT)
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=13, color=TEXT_COLOR)))
    return fig


def chart_portfolio_trend(df: pd.DataFrame, metric: str = "csat") -> go.Figure:
    daily = df.groupby(["date", "asset"])[metric].mean().reset_index()
    fig = px.line(
        daily, x="date", y=metric, color="asset",
        color_discrete_map=ASSET_COLORS,
    )
    fig = _apply_layout(fig, f"Portfolio Trend: {metric.upper()}")
    fig.update_traces(line=dict(width=2))
    return fig


def chart_asset_comparison(df: pd.DataFrame, metrics: list[str]) -> go.Figure:
    summary = df.groupby("asset")[metrics].mean().reset_index()
    fig = go.Figure()
    colors = [TEAL, TEAL_LIGHT, GREEN, AMBER]
    for i, metric in enumerate(metrics):
        fig.add_trace(go.Bar(
            name=metric.replace("_", " ").title(),
            x=summary["asset"],
            y=summary[metric],
            marker_color=colors[i % len(colors)],
        ))
    fig.update_layout(barmode="group")
    fig = _apply_layout(fig, "Asset Comparison")
    return fig


def chart_kpi_trend(df: pd.DataFrame, asset: str, metric: str, target: float | None = None) -> go.Figure:
    asset_df = df[df["asset"] == asset].sort_values("date")
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=asset_df["date"], y=asset_df[metric],
        mode="lines", name=metric.replace("_", " ").title(),
        line=dict(color=TEAL, width=2),
    ))
    if target is not None:
        fig.add_hline(y=target, line_dash="dash", line_color=AMBER,
                      annotation_text=f"Target: {target}")
    fig = _apply_layout(fig, f"{asset}: {metric.replace('_', ' ').title()}")
    return fig


def chart_cx_vs_commercial(df: pd.DataFrame) -> go.Figure:
    summary = df.groupby("asset").agg(
        csat=("csat", "mean"),
        revenue_per_guest=("revenue_per_guest", "mean"),
        guest_volume=("guest_volume", "sum"),
    ).reset_index()

    fig = px.scatter(
        summary, x="csat", y="revenue_per_guest", size="guest_volume",
        color="asset", color_discrete_map=ASSET_COLORS,
        hover_data=["guest_volume"],
    )
    fig = _apply_layout(fig, "CX vs Commercial Performance")
    fig.update_xaxes(title_text="CSAT")
    fig.update_yaxes(title_text="Revenue per Guest ($)")
    return fig


def chart_theme_distribution(feedback_df: pd.DataFrame) -> go.Figure:
    themes = feedback_df["theme"].value_counts().sort_values(ascending=True)
    fig = go.Figure(go.Bar(
        x=themes.values, y=themes.index,
        orientation="h",
        marker_color=TEAL,
    ))
    fig = _apply_layout(fig, "Feedback Theme Distribution")
    fig.update_layout(height=400)
    return fig


def chart_sentiment_distribution(feedback_df: pd.DataFrame) -> go.Figure:
    sentiments = feedback_df["sentiment"].value_counts()
    colors = {"positive": GREEN, "neutral": AMBER, "negative": RED, "very_negative": "#991b1b"}
    fig = go.Figure(go.Pie(
        labels=sentiments.index,
        values=sentiments.values,
        marker=dict(colors=[colors.get(s, TEAL) for s in sentiments.index]),
        hole=0.4,
    ))
    fig = _apply_layout(fig, "Sentiment Distribution")
    return fig


def chart_journey_heatmap(feedback_df: pd.DataFrame) -> go.Figure:
    pivot = feedback_df.groupby(["journey_stage", "sentiment"]).size().unstack(fill_value=0)
    sentiments_order = ["positive", "neutral", "negative", "very_negative"]
    existing = [s for s in sentiments_order if s in pivot.columns]
    pivot = pivot.reindex(columns=existing, fill_value=0)

    fig = go.Figure(go.Heatmap(
        z=pivot.values,
        x=pivot.columns,
        y=pivot.index,
        colorscale=[[0, "#0f1b2d"], [0.5, TEAL], [1, RED]],
        showscale=True,
    ))
    fig = _apply_layout(fig, "Journey Stage x Sentiment")
    fig.update_layout(height=450)
    return fig


def chart_queue_performance(df: pd.DataFrame, asset: str) -> go.Figure:
    asset_df = df[df["asset"] == asset].sort_values("date")
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=asset_df["date"], y=asset_df["queue_time_minutes"],
        marker_color=[RED if v > 15 else (AMBER if v > 12 else GREEN) for v in asset_df["queue_time_minutes"]],
        name="Queue Time",
    ))
    fig.add_hline(y=12, line_dash="dash", line_color=AMBER, annotation_text="Target: 12 min")
    fig = _apply_layout(fig, f"{asset}: Queue Performance")
    fig.update_yaxes(title_text="Minutes")
    return fig


def chart_complaint_trend(df: pd.DataFrame, asset: str) -> go.Figure:
    asset_df = df[df["asset"] == asset].sort_values("date")
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=asset_df["date"], y=asset_df["complaint_count"],
        mode="lines+markers", name="Complaints",
        line=dict(color=RED, width=2),
    ))
    fig.add_trace(go.Scatter(
        x=asset_df["date"], y=asset_df["complaint_sla_compliance"],
        mode="lines", name="SLA Compliance %",
        line=dict(color=TEAL, width=2),
        yaxis="y2",
    ))
    fig = _apply_layout(fig, f"{asset}: Complaints & SLA")
    fig.update_layout(
        yaxis2=dict(overlaying="y", side="right", gridcolor=GRID_COLOR, showgrid=False),
    )
    return fig


def chart_funnel(stages: list[dict]) -> go.Figure:
    """stages: list of {stage: str, value: int}"""
    fig = go.Figure(go.Funnel(
        y=[s["stage"] for s in stages],
        x=[s["value"] for s in stages],
        marker=dict(color=[TEAL_LIGHT, TEAL, GREEN, AMBER, "#6366f1", "#8b5cf6"]),
        textinfo="value+percent initial",
    ))
    fig = _apply_layout(fig, "Guest Journey Funnel")
    fig.update_layout(height=400)
    return fig


def chart_opportunity_scores(scores: list[dict]) -> go.Figure:
    """scores: list of {asset: str, score: float, band: str}"""
    sorted_scores = sorted(scores, key=lambda x: x["score"], reverse=True)
    colors = []
    for s in sorted_scores:
        band = s["band"].lower()
        colors.append(RED if band == "critical" else (AMBER if band == "high" else (TEAL if band == "medium" else GREEN)))

    fig = go.Figure(go.Bar(
        x=[s["score"] for s in sorted_scores],
        y=[s["asset"] for s in sorted_scores],
        orientation="h",
        marker_color=colors,
        text=[f"{s['score']:.0f} ({s['band']})" for s in sorted_scores],
        textposition="auto",
    ))
    fig = _apply_layout(fig, "Asset Opportunity Score")
    fig.update_xaxes(range=[0, 100])
    fig.update_layout(height=300)
    return fig


def chart_scenario_waterfall(benefits: dict[str, float]) -> go.Figure:
    labels = list(benefits.keys()) + ["Total"]
    values = list(benefits.values())
    total = sum(values)

    fig = go.Figure(go.Waterfall(
        x=labels,
        y=values + [total],
        measure=["relative"] * len(values) + ["total"],
        increasing=dict(marker_color=GREEN),
        decreasing=dict(marker_color=RED),
        totals=dict(marker_color=TEAL),
        textposition="outside",
        text=[f"${v:,.0f}" for v in values] + [f"${total:,.0f}"],
    ))
    fig = _apply_layout(fig, "Scenario: Benefit by Lever")
    fig.update_layout(height=400)
    return fig


def chart_action_status(actions_df: pd.DataFrame) -> go.Figure:
    status_counts = actions_df["status"].value_counts()
    color_map = {
        "Implemented": GREEN, "In Progress": TEAL,
        "Assigned": AMBER, "Overdue": RED,
        "AI Suggested": "#6366f1", "Manager Reviewed": "#8b5cf6",
    }
    fig = go.Figure(go.Bar(
        x=status_counts.index, y=status_counts.values,
        marker_color=[color_map.get(s, TEAL) for s in status_counts.index],
    ))
    fig = _apply_layout(fig, "Action Status Distribution")
    return fig


def chart_owner_workload(actions_df: pd.DataFrame) -> go.Figure:
    owner_counts = actions_df["owner"].value_counts()
    fig = go.Figure(go.Bar(
        x=owner_counts.values, y=owner_counts.index,
        orientation="h",
        marker_color=TEAL,
    ))
    fig = _apply_layout(fig, "Owner Workload")
    return fig

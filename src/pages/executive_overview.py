"""Executive Overview page."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.config import (
    CURRENCY_CODE,
    KPI_TARGETS,
    RAG_THRESHOLDS,
    format_currency,
)
from src.metrics import dataset_reference_date
from src.opportunity_score import score_asset_summary
from src.ui import charts
from src.ui.layout import render_page_header

OPEN_ACTION_STATUSES_EXCLUDED = ["Implemented", "Outcome Verified", "completed", "cancelled"]


def _rag_status(value: float, target: float, higher_is_better: bool = True) -> str:
    if higher_is_better:
        gap = target - value
    else:
        gap = value - target
    if gap <= 0:
        return "green"
    elif gap <= RAG_THRESHOLDS.amber_threshold:
        return "amber"
    else:
        return "red"


def _rag_color(status: str) -> str:
    return {"green": "#10b981", "amber": "#f59e0b", "red": "#ef4444"}.get(status, "#94a3b8")


def _kpi_tile(
    label: str,
    value: float,
    target: float,
    fmt: str = ".1f",
    prefix: str = "",
    suffix: str = "",
    higher_is_better: bool = True,
    period_change: float | None = None,
) -> None:
    """Render one KPI tile.

    Target and variance sit on their own lines so tiles keep a stable height
    regardless of how many digits a value has.
    """
    status = _rag_status(value, target, higher_is_better)
    color = _rag_color(status)
    variance = value - target
    var_sign = "+" if variance >= 0 else ""
    var_good = variance >= 0 if higher_is_better else variance <= 0
    var_color = "#10b981" if var_good else "#ef4444"

    period_html = ""
    if period_change is not None:
        p_sign = "+" if period_change >= 0 else ""
        p_color = "#10b981" if period_change >= 0 else "#ef4444"
        period_html = (
            '<span style="color:#94a3b8;"> · period </span>'
            f'<span style="color:{p_color};">{p_sign}{period_change:{fmt}}</span>'
        )

    # Emitted as one line: a whitespace-only line inside an HTML block ends the
    # block in Streamlit's markdown renderer and leaks the closing tags as text.
    html = (
        f'<div class="kpi-tile" style="border-left: 3px solid {color};">'
        f'<div class="tile-label">{label}</div>'
        f'<div class="tile-value">{prefix}{value:{fmt}}{suffix}</div>'
        f'<div class="tile-target">Target {prefix}{target:{fmt}}{suffix}</div>'
        f'<div class="tile-var">'
        f'<span style="color:{var_color};">{var_sign}{variance:{fmt}}{suffix}</span>'
        f"{period_html}</div></div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def render_executive_overview(
    daily_df: pd.DataFrame,
    feedback_df: pd.DataFrame,
    actions_df: pd.DataFrame,
    insights: dict[str, Any],
    filters: dict[str, Any],
) -> None:
    """Render the Executive Overview page."""

    # Apply filters
    df = daily_df.copy()
    if filters.get("assets"):
        df = df[df["asset"].isin(filters["assets"])]
    if filters.get("date_range"):
        start, end = filters["date_range"]
        df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]

    if df.empty:
        render_page_header(
            "Executive Overview",
            "Portfolio position across guest experience and commercial performance",
        )
        st.warning("No data available for the selected filters.")
        return

    n_days = int(df["date"].nunique())
    n_assets = int(df["asset"].nunique())
    render_page_header(
        "Executive Overview",
        "Portfolio position across guest experience and commercial performance",
        meta=f"{n_assets} assets · {n_days} days · as at "
        f"{dataset_reference_date(df).strftime('%d %b %Y')}",
    )

    # KPI calculations
    total_guests = int(df["guest_volume"].sum())
    avg_csat = df["csat"].mean()
    avg_nps = df["nps"].mean()
    avg_rev = df["revenue_per_guest"].mean()
    avg_conv = df["b2c_conversion"].mean()
    avg_sla = df["complaint_sla_compliance"].mean()

    # Period change (last half vs first half)
    mid_date = df["date"].quantile(0.5)
    recent = df[df["date"] >= mid_date]
    earlier = df[df["date"] < mid_date]
    period_csat = recent["csat"].mean() - earlier["csat"].mean() if len(earlier) > 0 else None
    period_nps = recent["nps"].mean() - earlier["nps"].mean() if len(earlier) > 0 else None

    # The footfall target is a daily portfolio figure, so it has to scale with
    # the number of days actually in view rather than a fixed window.
    guest_target = KPI_TARGETS.footfall_target * n_days

    cols = st.columns(6)
    with cols[0]:
        _kpi_tile("Total Guests", total_guests, guest_target, fmt=",.0f")
    with cols[1]:
        _kpi_tile("CSAT", avg_csat, KPI_TARGETS.csat_target, suffix="%", period_change=period_csat)
    with cols[2]:
        _kpi_tile("NPS", avg_nps, KPI_TARGETS.nps_target, period_change=period_nps)
    with cols[3]:
        _kpi_tile(
            "Revenue / Guest",
            avg_rev,
            KPI_TARGETS.revenue_per_guest_target,
            prefix=f"{CURRENCY_CODE} ",
        )
    with cols[4]:
        _kpi_tile("B2C Conversion", avg_conv, KPI_TARGETS.conversion_rate_target, suffix="%")
    with cols[5]:
        _kpi_tile(
            "Complaint SLA",
            avg_sla,
            KPI_TARGETS.complaint_resolution_in_24h_target,
            suffix="%",
        )

    st.divider()

    # ------------------------------------------------------------------
    # Portfolio Performance Trend
    # ------------------------------------------------------------------
    trend_header, trend_control = st.columns([3, 1])
    with trend_header:
        st.subheader("Portfolio Performance Trend")
    with trend_control:
        metric_options = {
            "CSAT (%)": "csat",
            "NPS": "nps",
            f"Revenue / guest ({CURRENCY_CODE})": "revenue_per_guest",
            "B2C conversion (%)": "b2c_conversion",
            "Queue time (min)": "queue_time_minutes",
        }
        chosen_label = st.selectbox(
            "Metric", list(metric_options), label_visibility="collapsed", key="overview_metric"
        )
    metric = metric_options[chosen_label]

    trend_pivot = (
        df.groupby(["date", "asset"])[metric].mean().reset_index()
        .pivot(index="date", columns="asset", values=metric)
    )
    charts.show(
        charts.chart_multi_series_trend(
            trend_pivot, y_title=chosen_label, color_map=charts.ASSET_COLORS, height=360
        )
    )

    st.divider()

    # ------------------------------------------------------------------
    # Asset Performance Matrix
    # ------------------------------------------------------------------
    st.subheader("Asset Performance Matrix")
    asset_summary = df.groupby("asset").agg(
        guest_volume=("guest_volume", "sum"),
        csat=("csat", "mean"),
        nps=("nps", "mean"),
        b2c_conversion=("b2c_conversion", "mean"),
        revenue_per_guest=("revenue_per_guest", "mean"),
        queue_time_minutes=("queue_time_minutes", "mean"),
        complaint_sla_compliance=("complaint_sla_compliance", "mean"),
        operational_compliance=("operational_compliance", "mean"),
        repeat_complaint_rate=("repeat_complaint_rate", "mean"),
    ).reset_index()

    asset_summary = score_asset_summary(asset_summary)

    display_df = asset_summary[[
        "asset", "guest_volume", "csat", "nps", "b2c_conversion",
        "revenue_per_guest", "queue_time_minutes", "complaint_sla_compliance",
        "opportunity_score", "band",
    ]].copy()
    display_df.columns = [
        "Asset", "Guests", "CSAT", "NPS", "Conversion %",
        f"Rev/Guest ({CURRENCY_CODE})", "Queue (min)", "SLA %", "Opp Score", "Priority",
    ]
    st.dataframe(
        display_df.style.format({
            "Guests": "{:,.0f}",
            "CSAT": "{:.1f}",
            "NPS": "{:.0f}",
            "Conversion %": "{:.1f}",
            f"Rev/Guest ({CURRENCY_CODE})": "{:.0f}",
            "Queue (min)": "{:.1f}",
            "SLA %": "{:.0f}",
            "Opp Score": "{:.0f}",
        }),
        use_container_width=True, hide_index=True,
        column_config={
            "Opp Score": st.column_config.ProgressColumn(
                "Opp Score", min_value=0, max_value=100, format="%.0f"
            ),
        },
    )

    st.divider()

    # ------------------------------------------------------------------
    # Opportunity Scores & CX vs Commercial
    # ------------------------------------------------------------------
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Opportunity Score Ranking")
        charts.show(charts.chart_opportunity_ranking(asset_summary))
        st.caption(
            "Weighted composite of CX gap, revenue gap, complaint recurrence, "
            "compliance gap and guest exposure. Higher means more value at stake."
        )

    with col_right:
        st.subheader("CX vs Commercial")
        charts.show(
            charts.chart_scatter_cx_vs_commercial(
                asset_summary,
                csat_target=KPI_TARGETS.csat_target,
                revenue_target=KPI_TARGETS.revenue_per_guest_target,
            )
        )
        st.caption(
            "Bubble size is guest volume. Dotted lines mark the CSAT and "
            "revenue targets; bottom-left is the priority quadrant."
        )

    st.divider()

    # ------------------------------------------------------------------
    # Component breakdown for the top-priority asset
    # ------------------------------------------------------------------
    top = asset_summary.sort_values("opportunity_score", ascending=False).iloc[0]
    st.subheader(f"Score Breakdown: {top['asset']}")
    breakdown = {
        "CX gap": top["cx_gap_component"],
        "Revenue gap": top["revenue_gap_component"],
        "Complaint recurrence": top["complaint_recurrence_component"],
        "Compliance gap": top["operational_compliance_component"],
        "Guest exposure": top["guest_volume_component"],
    }
    charts.show(
        charts.chart_horizontal_bar(
            list(breakdown),
            [float(v) for v in breakdown.values()],
            colors=charts.TEAL_LIGHT,
            value_fmt="{:.0f}",
            x_title="Component score (0-100)",
            humanise_labels=False,
            height=260,
        )
    )

    st.divider()

    # ------------------------------------------------------------------
    # Priority Issues
    # ------------------------------------------------------------------
    st.subheader("Priority Issues")
    priority_issues = insights.get("priority_issues", [])
    if priority_issues:
        for i, issue in enumerate(priority_issues[:3], 1):
            with st.expander(f"P{i}: {issue.get('title', 'Issue')}", expanded=(i == 1)):
                meta_cols = st.columns(3)
                meta_cols[0].markdown(f"**Asset:** {issue.get('asset', 'N/A')}")
                meta_cols[1].markdown(f"**Theme:** {charts.humanise(issue.get('theme', 'N/A'))}")
                meta_cols[2].markdown(f"**Severity:** {issue.get('severity', 'N/A')}")
                st.markdown(issue.get("description", ""))
                if issue.get("recommended_action"):
                    st.markdown(f"**Recommended:** {issue['recommended_action']}")
    else:
        st.info("No priority issues identified.")

    # ------------------------------------------------------------------
    # AI Executive Insight
    # ------------------------------------------------------------------
    st.divider()
    st.subheader("AI Executive Insight")
    summary = insights.get("executive_summary")
    if summary:
        st.markdown(
            f"""
            <div class="insight-card">
                <div class="insight-title">Precomputed Executive Summary</div>
                <div class="insight-body">{summary}</div>
                <div style="font-size:0.65rem; color:#94a3b8; margin-top:0.75rem;">
                    Generated from synthetic data analysis. Represents a hypothesis, not a conclusion.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.info("No AI executive insight available.")

    # ------------------------------------------------------------------
    # Overdue actions
    # ------------------------------------------------------------------
    st.divider()
    st.subheader("Delivery Risk")
    col1, col2 = st.columns(2)
    overdue_count = 0
    benefit_risk = 0.0

    if not actions_df.empty and "due_date" in actions_df.columns:
        actions_copy = actions_df.copy()
        actions_copy["due_date"] = pd.to_datetime(actions_copy["due_date"], errors="coerce")
        as_at = dataset_reference_date(daily_df)
        overdue = actions_copy[
            (actions_copy["due_date"] < as_at)
            & (~actions_copy["status"].isin(OPEN_ACTION_STATUSES_EXCLUDED))
        ]
        overdue_count = len(overdue)
        if "benefit_value" in overdue.columns:
            benefit_risk = float(overdue["benefit_value"].fillna(0).sum())

    with col1:
        st.metric("Overdue Actions", overdue_count)
    with col2:
        st.metric("Benefit at Risk", format_currency(benefit_risk))
    st.caption(
        "Overdue is measured against the last date covered by the dataset, "
        "not today's date."
    )

"""Executive Overview page."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.config import (
    KPI_TARGETS,
    OPPORTUNITY_SCORE_WEIGHTS,
    RAG_THRESHOLDS,
    opportunity_band_label,
)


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


def _kpi_card(
    label: str, value: float, target: float, fmt: str = ".1f",
    prefix: str = "", suffix: str = "", higher_is_better: bool = True,
    period_change: float | None = None,
) -> None:
    status = _rag_status(value, target, higher_is_better)
    color = _rag_color(status)
    variance = value - target
    var_sign = "+" if variance >= 0 else ""

    period_html = ""
    if period_change is not None:
        p_sign = "+" if period_change >= 0 else ""
        period_html = f" | Period: {p_sign}{period_change:{fmt}}"

    st.markdown(
        f"""
        <div style="border-left: 4px solid {color}; padding: 0.75rem 1rem;
                    background: #111d35; border-radius: 8px; margin-bottom: 0.5rem;">
            <div style="font-size: 0.72rem; color: #94a3b8; text-transform: uppercase;
                        letter-spacing: 0.04em; font-weight: 500;">{label}</div>
            <div style="font-size: 1.6rem; font-weight: 700; color: #f1f5f9;">
                {prefix}{value:{fmt}}{suffix}
            </div>
            <div style="font-size: 0.7rem; color: #94a3b8;">
                Target: {prefix}{target:{fmt}}{suffix} | Var: {var_sign}{variance:{fmt}}{period_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_executive_overview(
    daily_df: pd.DataFrame,
    feedback_df: pd.DataFrame,
    actions_df: pd.DataFrame,
    insights: dict[str, Any],
    filters: dict[str, Any],
) -> None:
    """Render the Executive Overview page."""
    st.markdown('<div class="section-header">Executive Overview</div>', unsafe_allow_html=True)

    # Apply filters
    df = daily_df.copy()
    if filters.get("assets"):
        df = df[df["asset"].isin(filters["assets"])]
    if filters.get("date_range"):
        start, end = filters["date_range"]
        df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]

    if df.empty:
        st.warning("No data available for the selected filters.")
        return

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

    # KPI Row
    cols = st.columns(6)
    with cols[0]:
        _kpi_card("Total Guests", total_guests, KPI_TARGETS.footfall_target * 84,
                  fmt=",.0f", higher_is_better=True)
    with cols[1]:
        _kpi_card("CSAT", avg_csat, KPI_TARGETS.csat_target, suffix="%", period_change=period_csat)
    with cols[2]:
        _kpi_card("NPS", avg_nps, KPI_TARGETS.nps_target, period_change=period_nps)
    with cols[3]:
        _kpi_card("Revenue / Guest", avg_rev, KPI_TARGETS.revenue_per_guest_target, prefix="$")
    with cols[4]:
        _kpi_card("B2C Conversion", avg_conv, KPI_TARGETS.conversion_rate_target, suffix="%")
    with cols[5]:
        _kpi_card("Complaint SLA", avg_sla, KPI_TARGETS.complaint_resolution_in_24h_target, suffix="%")

    st.divider()

    # Portfolio Performance Trend
    st.subheader("Portfolio Performance Trend")
    trend_df = df.groupby(["date", "asset"])["csat"].mean().reset_index()
    trend_pivot = trend_df.pivot(index="date", columns="asset", values="csat")
    st.line_chart(trend_pivot, use_container_width=True)

    st.divider()

    # Asset Performance Matrix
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

    # Compute opportunity scores
    w = OPPORTUNITY_SCORE_WEIGHTS
    targets = KPI_TARGETS
    max_guests = asset_summary["guest_volume"].max()

    asset_summary["opportunity_score"] = (
        w.cx_gap * ((targets.csat_target - asset_summary["csat"]).clip(lower=0) / targets.csat_target * 100)
        + w.revenue_gap * ((targets.revenue_per_guest_target - asset_summary["revenue_per_guest"]).clip(lower=0) / targets.revenue_per_guest_target * 100)
        + w.complaint_recurrence * (asset_summary["repeat_complaint_rate"] / 30 * 100).clip(upper=100)
        + w.operational_compliance_gap * ((targets.operational_readiness_target - asset_summary["operational_compliance"]).clip(lower=0) / targets.operational_readiness_target * 100)
        + w.guest_volume_exposure * (asset_summary["guest_volume"] / max_guests * 100)
    ).clip(0, 100)

    asset_summary["band"] = asset_summary["opportunity_score"].apply(opportunity_band_label)
    asset_summary["rag_status"] = asset_summary.apply(
        lambda r: _rag_status(r["csat"], targets.csat_target), axis=1
    )

    # Display table
    display_df = asset_summary[[
        "asset", "guest_volume", "csat", "nps", "b2c_conversion",
        "revenue_per_guest", "queue_time_minutes", "complaint_sla_compliance",
        "opportunity_score", "band",
    ]].copy()
    display_df.columns = [
        "Asset", "Guests", "CSAT", "NPS", "Conversion %",
        "Rev/Guest", "Queue (min)", "SLA %", "Opp Score", "Priority",
    ]
    st.dataframe(
        display_df.style.format({
            "Guests": "{:,.0f}",
            "CSAT": "{:.1f}",
            "NPS": "{:.0f}",
            "Conversion %": "{:.1f}",
            "Rev/Guest": "${:.0f}",
            "Queue (min)": "{:.0f}",
            "SLA %": "{:.0f}",
            "Opp Score": "{:.0f}",
        }),
        use_container_width=True, hide_index=True,
    )

    # Allow clicking into asset deep dive
    selected = st.selectbox(
        "Select asset for deep dive", options=[""] + asset_summary["asset"].tolist(),
        key="overview_asset_select",
    )
    if selected:
        st.session_state["selected_asset"] = selected

    st.divider()

    # Opportunity Scores & CX vs Commercial
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Opportunity Score Ranking")
        score_df = asset_summary[["asset", "opportunity_score"]].sort_values(
            "opportunity_score", ascending=True
        ).set_index("asset")
        st.bar_chart(score_df, use_container_width=True, horizontal=True)

    with col_right:
        st.subheader("CX vs Commercial")
        scatter_data = asset_summary[["asset", "csat", "revenue_per_guest"]].copy()
        scatter_data = scatter_data.rename(columns={"csat": "CSAT", "revenue_per_guest": "Revenue/Guest"})
        st.scatter_chart(scatter_data, x="CSAT", y="Revenue/Guest", use_container_width=True)

    st.divider()

    # Priority Issues
    st.subheader("Priority Issues")
    priority_issues = insights.get("priority_issues", [])
    if priority_issues:
        for i, issue in enumerate(priority_issues[:3], 1):
            with st.expander(f"P{i}: {issue.get('title', 'Issue')}", expanded=(i == 1)):
                st.markdown(f"**Asset:** {issue.get('asset', 'N/A')}")
                st.markdown(f"**Theme:** {issue.get('theme', 'N/A')}")
                st.markdown(f"**Severity:** {issue.get('severity', 'N/A')}")
                st.markdown(issue.get("description", ""))
                if issue.get("recommended_action"):
                    st.markdown(f"**Recommended:** {issue['recommended_action']}")
    else:
        st.info("No priority issues identified.")

    # AI Executive Insight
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

    # Overdue actions
    st.divider()
    col1, col2 = st.columns(2)
    if not actions_df.empty and "due_date" in actions_df.columns:
        actions_df_copy = actions_df.copy()
        actions_df_copy["due_date"] = pd.to_datetime(actions_df_copy["due_date"], errors="coerce")
        today = pd.Timestamp.now().normalize()
        overdue = actions_df_copy[
            (actions_df_copy["due_date"] < today)
            & (~actions_df_copy["status"].isin(["Implemented", "Outcome Verified"]))
        ]
        with col1:
            st.metric("Overdue Actions", len(overdue))
        with col2:
            benefit_risk = overdue["benefit_value"].sum() if "benefit_value" in overdue.columns else 0
            st.metric("Benefit at Risk", f"${benefit_risk:,.0f}")
    else:
        with col1:
            st.metric("Overdue Actions", 0)
        with col2:
            st.metric("Benefit at Risk", "$0")

"""Asset Deep Dive page."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.config import ASSET_NAMES, KPI_TARGETS, RAG_THRESHOLDS


def _rag_status(value: float, target: float, higher_is_better: bool = True) -> str:
    if higher_is_better:
        gap = target - value
    else:
        gap = value - target
    if gap <= 0:
        return "Green"
    elif gap <= RAG_THRESHOLDS.amber_threshold:
        return "Amber"
    else:
        return "Red"


def render_asset_deep_dive(
    daily_df: pd.DataFrame,
    feedback_df: pd.DataFrame,
    actions_df: pd.DataFrame,
    filters: dict[str, Any],
) -> None:
    """Render the Asset Deep Dive page."""
    st.markdown('<div class="section-header">Asset Deep Dive</div>', unsafe_allow_html=True)

    # Asset selector
    default_asset = st.session_state.get("selected_asset", ASSET_NAMES[0])
    if default_asset not in ASSET_NAMES:
        default_asset = ASSET_NAMES[0]

    selected_asset = st.selectbox(
        "Select Asset", options=ASSET_NAMES,
        index=ASSET_NAMES.index(default_asset),
        key="deep_dive_asset",
    )
    st.session_state["selected_asset"] = selected_asset

    # Filter data
    df = daily_df[daily_df["asset"] == selected_asset].copy()
    if filters.get("date_range"):
        start, end = filters["date_range"]
        df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]

    fb_df = feedback_df[feedback_df["asset"] == selected_asset].copy() if "asset" in feedback_df.columns else pd.DataFrame()
    act_df = actions_df[actions_df["asset"] == selected_asset].copy() if not actions_df.empty and "asset" in actions_df.columns else pd.DataFrame()

    if df.empty:
        st.warning(f"No data available for {selected_asset}.")
        return

    # KPI Summary
    st.subheader(f"KPI Summary: {selected_asset}")
    avg_csat = df["csat"].mean()
    avg_nps = df["nps"].mean()
    avg_rev = df["revenue_per_guest"].mean()
    avg_conv = df["b2c_conversion"].mean()
    avg_queue = df["queue_time_minutes"].mean()
    avg_sla = df["complaint_sla_compliance"].mean()

    cols = st.columns(6)
    with cols[0]:
        delta = avg_csat - KPI_TARGETS.csat_target
        st.metric("CSAT", f"{avg_csat:.1f}%", f"{delta:+.1f} vs target")
    with cols[1]:
        delta = avg_nps - KPI_TARGETS.nps_target
        st.metric("NPS", f"{avg_nps:.0f}", f"{delta:+.0f} vs target")
    with cols[2]:
        delta = avg_rev - KPI_TARGETS.revenue_per_guest_target
        st.metric("Rev/Guest", f"${avg_rev:.0f}", f"${delta:+.0f} vs target")
    with cols[3]:
        delta = avg_conv - KPI_TARGETS.conversion_rate_target
        st.metric("Conversion", f"{avg_conv:.1f}%", f"{delta:+.1f}pp vs target")
    with cols[4]:
        delta = avg_queue - KPI_TARGETS.queue_time_minutes_target
        st.metric("Queue Time", f"{avg_queue:.0f} min", f"{delta:+.0f} min",
                  delta_color="inverse")
    with cols[5]:
        delta = avg_sla - KPI_TARGETS.complaint_resolution_in_24h_target
        st.metric("SLA Compliance", f"{avg_sla:.0f}%", f"{delta:+.0f}pp vs target")

    st.divider()

    # KPI Trends with targets
    st.subheader("KPI Trends")
    trend_tabs = st.tabs(["CSAT", "NPS", "Revenue", "Conversion", "Queue"])

    with trend_tabs[0]:
        chart_df = df[["date", "csat"]].set_index("date").copy()
        chart_df["Target"] = KPI_TARGETS.csat_target
        st.line_chart(chart_df, use_container_width=True)

    with trend_tabs[1]:
        chart_df = df[["date", "nps"]].set_index("date").copy()
        chart_df["Target"] = KPI_TARGETS.nps_target
        st.line_chart(chart_df, use_container_width=True)

    with trend_tabs[2]:
        chart_df = df[["date", "revenue_per_guest"]].set_index("date").copy()
        chart_df["Target"] = KPI_TARGETS.revenue_per_guest_target
        st.line_chart(chart_df, use_container_width=True)

    with trend_tabs[3]:
        chart_df = df[["date", "b2c_conversion"]].set_index("date").copy()
        chart_df["Target"] = KPI_TARGETS.conversion_rate_target
        st.line_chart(chart_df, use_container_width=True)

    with trend_tabs[4]:
        chart_df = df[["date", "queue_time_minutes"]].set_index("date").copy()
        chart_df["Target"] = KPI_TARGETS.queue_time_minutes_target
        st.line_chart(chart_df, use_container_width=True)

    st.divider()

    # Guest Journey Funnel
    st.subheader("Guest Journey Funnel")
    avg_daily_guests = int(df["guest_volume"].mean())
    base = avg_daily_guests * 30
    funnel_stages = [
        {"stage": "Ticket Page Visits", "value": base},
        {"stage": "Checkout Started", "value": int(base * avg_conv / 100 * 1.4)},
        {"stage": "Ticket Purchase", "value": int(base * avg_conv / 100)},
        {"stage": "Arrival", "value": int(base * avg_conv / 100 * 0.95)},
        {"stage": "Add-on Purchase", "value": int(base * avg_conv / 100 * df["upsell_rate"].mean() / 100)},
        {"stage": "Feedback Submitted", "value": len(fb_df)},
    ]
    funnel_df = pd.DataFrame(funnel_stages).set_index("stage")
    st.bar_chart(funnel_df, use_container_width=True)

    st.divider()

    # Queue Performance
    st.subheader("Queue Performance by Day")
    queue_df = df[["date", "queue_time_minutes"]].set_index("date").copy()
    queue_df["Target"] = KPI_TARGETS.queue_time_minutes_target
    st.line_chart(queue_df, use_container_width=True)

    st.divider()

    # Complaint Theme Trend
    st.subheader("Feedback Theme Trend")
    if not fb_df.empty and "theme" in fb_df.columns:
        fb_df["date"] = pd.to_datetime(fb_df["date"])
        theme_trend = fb_df.groupby([pd.Grouper(key="date", freq="W"), "theme"]).size().reset_index(name="count")
        if not theme_trend.empty:
            pivot = theme_trend.pivot(index="date", columns="theme", values="count").fillna(0)
            st.line_chart(pivot, use_container_width=True)
    else:
        st.info("No feedback data available for theme analysis.")

    st.divider()

    # Channel Performance
    st.subheader("Channel Performance")
    if not fb_df.empty and "channel" in fb_df.columns:
        channel_perf = fb_df.groupby("channel").agg(
            avg_rating=("rating", "mean"),
            count=("rating", "count"),
        ).reset_index().sort_values("avg_rating", ascending=False)
        st.dataframe(channel_perf.style.format({"avg_rating": "{:.2f}"}),
                     use_container_width=True, hide_index=True)

    st.divider()

    # Operational & Training Compliance
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Operational Compliance")
        ops_df = df[["date", "operational_compliance"]].set_index("date").copy()
        ops_df["Target"] = KPI_TARGETS.operational_readiness_target
        st.line_chart(ops_df, use_container_width=True)

    with col2:
        st.subheader("Training Compliance")
        train_df = df[["date", "training_compliance"]].set_index("date").copy()
        train_df["Target"] = KPI_TARGETS.training_compliance_target
        st.line_chart(train_df, use_container_width=True)

    st.divider()

    # Open Actions
    st.subheader("Open Actions")
    if not act_df.empty and "status" in act_df.columns:
        open_actions = act_df[~act_df["status"].isin(["Implemented", "Outcome Verified"])]
        if not open_actions.empty:
            display_cols = [c for c in ["action_id", "issue", "owner", "priority", "status", "due_date", "benefit_value"]
                           if c in open_actions.columns]
            st.dataframe(open_actions[display_cols], use_container_width=True, hide_index=True)
        else:
            st.success("All actions for this asset are complete.")
    else:
        st.info("No actions for this asset.")

    # Observations
    st.divider()
    st.subheader("Evidence-Based Observations")
    observations = []
    csat_status = _rag_status(avg_csat, KPI_TARGETS.csat_target)
    observations.append(f"CSAT is **{avg_csat:.1f}%** (target {KPI_TARGETS.csat_target}%) - Status: **{csat_status}**")
    queue_status = _rag_status(avg_queue, KPI_TARGETS.queue_time_minutes_target, higher_is_better=False)
    observations.append(f"Queue time is **{avg_queue:.0f} min** (target {KPI_TARGETS.queue_time_minutes_target} min) - Status: **{queue_status}**")
    conv_status = _rag_status(avg_conv, KPI_TARGETS.conversion_rate_target)
    observations.append(f"Conversion is **{avg_conv:.1f}%** (target {KPI_TARGETS.conversion_rate_target}%) - Status: **{conv_status}**")

    if not fb_df.empty and "theme" in fb_df.columns:
        top_theme = fb_df["theme"].value_counts().index[0]
        observations.append(f"Most common feedback theme: **{top_theme}**")

    for obs in observations:
        st.markdown(f"- {obs}")

    st.caption("Observations are derived from synthetic data metrics. They represent measured performance, not causal conclusions.")

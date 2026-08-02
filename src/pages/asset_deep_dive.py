"""Asset Deep Dive page."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.config import ASSET_NAMES, CURRENCY_CODE, KPI_TARGETS, RAG_THRESHOLDS, format_currency
from src.metrics import dataset_reference_date
from src.ui import charts
from src.ui.layout import render_page_header

CLOSED_STATUSES = ["Implemented", "Outcome Verified", "completed", "cancelled"]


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

    # Offer only assets the sidebar filter has left in scope.
    available = [a for a in ASSET_NAMES if a in (filters.get("assets") or ASSET_NAMES)]
    if not available:
        render_page_header("Asset Deep Dive", "Single-asset performance, drivers and open actions")
        st.warning("No assets selected. Choose at least one asset in the sidebar filter.")
        return

    # Reserved so the page title renders above the selector even though the
    # title depends on what the selector returns.
    header_slot = st.container()

    default_asset = st.session_state.get("selected_asset", available[0])
    if default_asset not in available:
        default_asset = available[0]

    selected_asset = st.selectbox(
        "Select Asset", options=available,
        index=available.index(default_asset),
        key="deep_dive_asset",
    )
    st.session_state["selected_asset"] = selected_asset

    # Filter data
    df = daily_df[daily_df["asset"] == selected_asset].copy()
    if filters.get("date_range"):
        start, end = filters["date_range"]
        df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]

    fb_df = (
        feedback_df[feedback_df["asset"] == selected_asset].copy()
        if "asset" in feedback_df.columns else pd.DataFrame()
    )
    if not fb_df.empty and filters.get("channels") and "channel" in fb_df.columns:
        fb_df = fb_df[fb_df["channel"].isin(filters["channels"])]

    act_df = (
        actions_df[actions_df["asset"] == selected_asset].copy()
        if not actions_df.empty and "asset" in actions_df.columns else pd.DataFrame()
    )

    if df.empty:
        with header_slot:
            render_page_header(
                "Asset Deep Dive", "Single-asset performance, drivers and open actions"
            )
        st.warning(f"No data available for {selected_asset}.")
        return

    with header_slot:
        render_page_header(
            f"Asset Deep Dive: {selected_asset}",
            "Single-asset performance, drivers and open actions",
            meta=f"{df['date'].nunique()} days · {len(fb_df):,} feedback records · as at "
            f"{dataset_reference_date(df).strftime('%d %b %Y')}",
        )

    # ------------------------------------------------------------------
    # KPI Summary
    # ------------------------------------------------------------------
    avg_csat = df["csat"].mean()
    avg_nps = df["nps"].mean()
    avg_rev = df["revenue_per_guest"].mean()
    avg_conv = df["b2c_conversion"].mean()
    avg_queue = df["queue_time_minutes"].mean()
    avg_sla = df["complaint_sla_compliance"].mean()

    cols = st.columns(6)
    with cols[0]:
        st.metric("CSAT", f"{avg_csat:.1f}%", f"{avg_csat - KPI_TARGETS.csat_target:+.1f}pp vs target")
    with cols[1]:
        st.metric("NPS", f"{avg_nps:.0f}", f"{avg_nps - KPI_TARGETS.nps_target:+.0f} vs target")
    with cols[2]:
        st.metric(
            "Rev/Guest",
            format_currency(avg_rev),
            f"{avg_rev - KPI_TARGETS.revenue_per_guest_target:+.0f} vs target",
        )
    with cols[3]:
        st.metric(
            "Conversion",
            f"{avg_conv:.1f}%",
            f"{avg_conv - KPI_TARGETS.conversion_rate_target:+.1f}pp vs target",
        )
    with cols[4]:
        st.metric(
            "Queue Time",
            f"{avg_queue:.1f} min",
            f"{avg_queue - KPI_TARGETS.queue_time_minutes_target:+.1f} min vs target",
            delta_color="inverse",
        )
    with cols[5]:
        st.metric(
            "SLA Compliance",
            f"{avg_sla:.0f}%",
            f"{avg_sla - KPI_TARGETS.complaint_resolution_in_24h_target:+.0f}pp vs target",
        )

    st.divider()

    # ------------------------------------------------------------------
    # KPI Trends with targets
    # ------------------------------------------------------------------
    st.subheader("KPI Trends")
    trend_specs = [
        ("CSAT", "csat", KPI_TARGETS.csat_target, "CSAT (%)", True),
        ("NPS", "nps", KPI_TARGETS.nps_target, "NPS", True),
        ("Revenue", "revenue_per_guest", KPI_TARGETS.revenue_per_guest_target,
         f"Revenue per guest ({CURRENCY_CODE})", True),
        ("Conversion", "b2c_conversion", KPI_TARGETS.conversion_rate_target,
         "B2C conversion (%)", True),
        ("Queue", "queue_time_minutes", KPI_TARGETS.queue_time_minutes_target,
         "Queue time (min)", False),
    ]
    for tab, (label, metric, target, y_title, higher_better) in zip(
        st.tabs([s[0] for s in trend_specs]), trend_specs
    ):
        with tab:
            charts.show(
                charts.chart_metric_vs_target(
                    df, metric, target, y_title=y_title, higher_is_better=higher_better
                )
            )

    st.divider()

    # ------------------------------------------------------------------
    # Guest Journey Funnel
    # ------------------------------------------------------------------
    st.subheader("Guest Journey Funnel")
    total_guests = int(df["guest_volume"].sum())
    upsell_rate = float(df["upsell_rate"].mean())
    digital_share = (
        float(df["digital_sales_share"].mean()) if "digital_sales_share" in df.columns else 100.0
    )

    # Each stage is a strict subset of the one above it, so the funnel is
    # monotonically decreasing rather than widening part way down.
    ticket_page_visits = int(total_guests / max(avg_conv / 100, 0.01))
    funnel_stages = [
        {"stage": "Ticket page visits", "value": ticket_page_visits},
        {"stage": "Checkout started", "value": int(ticket_page_visits * min(avg_conv / 100 * 1.25, 1.0))},
        {"stage": "Ticket purchased", "value": total_guests},
        {"stage": "Digital channel", "value": int(total_guests * digital_share / 100)},
        {"stage": "Add-on purchased", "value": int(total_guests * upsell_rate / 100)},
    ]
    charts.show(charts.chart_funnel(funnel_stages))
    st.caption(
        "Ticket page visits are inferred from purchased tickets and the observed "
        "conversion rate. Stages are derived, not separately measured."
    )

    st.divider()

    # ------------------------------------------------------------------
    # Feedback Theme Trend
    # ------------------------------------------------------------------
    st.subheader("Feedback Theme Trend")
    if not fb_df.empty and "theme" in fb_df.columns:
        fb_df["date"] = pd.to_datetime(fb_df["date"])
        top_themes = fb_df["theme"].value_counts().head(6).index.tolist()
        theme_trend = (
            fb_df[fb_df["theme"].isin(top_themes)]
            .groupby([pd.Grouper(key="date", freq="W"), "theme"]).size()
            .reset_index(name="count")
        )
        if not theme_trend.empty:
            pivot = theme_trend.pivot(index="date", columns="theme", values="count").fillna(0)
            charts.show(charts.chart_multi_series_trend(pivot, y_title="Feedback items per week"))
            st.caption("Top 6 themes by volume.")
        else:
            st.info("Not enough feedback in range to plot a theme trend.")
    else:
        st.info("No feedback data available for theme analysis.")

    st.divider()

    # ------------------------------------------------------------------
    # Channel Performance
    # ------------------------------------------------------------------
    st.subheader("Channel Performance")
    if not fb_df.empty and "channel" in fb_df.columns:
        channel_perf = fb_df.groupby("channel").agg(
            avg_rating=("rating", "mean"),
            count=("rating", "count"),
        ).reset_index().sort_values("avg_rating", ascending=False)
        charts.show(
            charts.chart_horizontal_bar(
                channel_perf["channel"].tolist(),
                channel_perf["avg_rating"].tolist(),
                colors=[
                    charts.GREEN if v >= 3.5 else (charts.AMBER if v >= 2.8 else charts.RED)
                    for v in channel_perf["avg_rating"]
                ],
                value_fmt="{:.2f}",
                x_title="Average rating (1-5)",
                humanise_labels=False,
            )
        )
    else:
        st.info("No feedback data available for channel analysis.")

    st.divider()

    # ------------------------------------------------------------------
    # Operational & Training Compliance
    # ------------------------------------------------------------------
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Operational Compliance")
        charts.show(
            charts.chart_metric_vs_target(
                df, "operational_compliance", KPI_TARGETS.operational_readiness_target,
                y_title="Compliance (%)", height=300,
            )
        )
    with col2:
        st.subheader("Training Compliance")
        charts.show(
            charts.chart_metric_vs_target(
                df, "training_compliance", KPI_TARGETS.training_compliance_target,
                y_title="Compliance (%)", height=300,
            )
        )

    st.divider()

    # ------------------------------------------------------------------
    # Open Actions
    # ------------------------------------------------------------------
    st.subheader("Open Actions")
    if not act_df.empty and "status" in act_df.columns:
        open_actions = act_df[~act_df["status"].isin(CLOSED_STATUSES)]
        if not open_actions.empty:
            display_cols = [
                c for c in ["action_id", "issue", "owner", "priority", "status",
                            "due_date", "benefit_value"]
                if c in open_actions.columns
            ]
            shown = open_actions[display_cols].rename(
                columns={"benefit_value": f"benefit_value ({CURRENCY_CODE})"}
            )
            st.dataframe(shown, use_container_width=True, hide_index=True)
        else:
            st.success("All actions for this asset are complete.")
    else:
        st.info("No actions for this asset.")

    # ------------------------------------------------------------------
    # Observations
    # ------------------------------------------------------------------
    st.divider()
    st.subheader("Evidence-Based Observations")
    observations = [
        f"CSAT is **{avg_csat:.1f}%** (target {KPI_TARGETS.csat_target}%) - Status: "
        f"**{_rag_status(avg_csat, KPI_TARGETS.csat_target)}**",
        f"Queue time is **{avg_queue:.1f} min** (target {KPI_TARGETS.queue_time_minutes_target} min) "
        f"- Status: **{_rag_status(avg_queue, KPI_TARGETS.queue_time_minutes_target, False)}**",
        f"Conversion is **{avg_conv:.1f}%** (target {KPI_TARGETS.conversion_rate_target}%) - Status: "
        f"**{_rag_status(avg_conv, KPI_TARGETS.conversion_rate_target)}**",
    ]

    if not fb_df.empty and "theme" in fb_df.columns:
        top_theme = fb_df["theme"].value_counts().index[0]
        observations.append(f"Most common feedback theme: **{charts.humanise(top_theme)}**")

    for obs in observations:
        st.markdown(f"- {obs}")

    st.caption(
        "Observations are derived from synthetic data metrics. They represent "
        "measured performance, not causal conclusions."
    )

"""Layout helpers for consistent page structure."""

import pandas as pd
import streamlit as st

from src.ui.styles import (
    AMBER,
    GRAY_400,
    GREEN,
    RED,
)


def render_header() -> None:
    st.markdown(
        """
        <div class="app-header">
            <h1>CX & Commercial Performance Operating System</h1>
            <p class="subtitle">
                From guest feedback to accountable operational action
                and measurable commercial performance
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_synthetic_badge()


def render_synthetic_badge() -> None:
    st.markdown(
        '<span class="badge-synthetic">Synthetic operational data</span>',
        unsafe_allow_html=True,
    )


def render_data_freshness(df: pd.DataFrame) -> None:
    if "date" in df.columns and not df.empty:
        last_date = pd.to_datetime(df["date"]).max().strftime("%d %b %Y")
        st.markdown(
            f'<p class="data-freshness">Data through: {last_date}</p>',
            unsafe_allow_html=True,
        )


def render_sidebar_filters(df: pd.DataFrame) -> dict:
    """Render sidebar filters and return selections."""
    with st.sidebar:
        st.markdown("### Filters")

        dates = pd.to_datetime(df["date"])
        min_date = dates.min().date()
        max_date = dates.max().date()

        date_range = st.date_input(
            "Date range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )

        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_date, end_date = date_range
        else:
            start_date, end_date = min_date, max_date

        assets = sorted(df["asset"].unique().tolist())
        selected_assets = st.multiselect("Assets", assets, default=assets)

        channels = []
        if "channel" in df.columns:
            channels = sorted(df["channel"].unique().tolist())
        selected_channels = st.multiselect("Channels", channels, default=channels) if channels else []

    return {
        "start_date": start_date,
        "end_date": end_date,
        "assets": selected_assets,
        "channels": selected_channels,
    }


def render_kpi_card(
    title: str,
    value: str,
    target: str | None = None,
    delta: str | None = None,
    delta_direction: str = "neutral",
    status: str = "neutral",
) -> str:
    """Return HTML for a KPI card."""
    status_color = {
        "green": GREEN,
        "amber": AMBER,
        "red": RED,
    }.get(status, GRAY_400)

    delta_class = {
        "positive": "positive",
        "negative": "negative",
    }.get(delta_direction, "neutral")

    target_html = f'<div class="kpi-target">Target: {target}</div>' if target else ""
    delta_html = f'<div class="kpi-delta {delta_class}">{delta}</div>' if delta else ""

    return f"""
    <div class="kpi-card" style="border-left: 3px solid {status_color};">
        <div class="kpi-title">{title}</div>
        <div class="kpi-value">{value}</div>
        {target_html}
        {delta_html}
    </div>
    """


def render_kpi_row(kpis: list[dict]) -> None:
    """Render a row of KPI cards."""
    cols = st.columns(len(kpis))
    for col, kpi in zip(cols, kpis):
        with col:
            st.markdown(
                render_kpi_card(
                    title=kpi["title"],
                    value=kpi["value"],
                    target=kpi.get("target"),
                    delta=kpi.get("delta"),
                    delta_direction=kpi.get("delta_direction", "neutral"),
                    status=kpi.get("status", "neutral"),
                ),
                unsafe_allow_html=True,
            )


def render_section_header(title: str, subtitle: str | None = None) -> None:
    st.markdown(f'<div class="section-header">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.caption(subtitle)

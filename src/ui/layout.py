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

    # Kept on one line so empty optional sections cannot introduce a blank line
    # that terminates the HTML block early.
    return (
        f'<div class="kpi-card" style="border-left: 3px solid {status_color};">'
        f'<div class="kpi-title">{title}</div>'
        f'<div class="kpi-value">{value}</div>'
        f"{target_html}{delta_html}</div>"
    )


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


def render_page_header(title: str, subtitle: str, meta: str | None = None) -> None:
    """Page title block used by every page.

    Pages previously mixed ``st.header`` with a small custom ``section-header``
    div, so the heading size changed as you moved through the navigation.
    """
    meta_html = f'<div class="page-meta">{meta}</div>' if meta else ""
    # Single line on purpose: a whitespace-only line inside an HTML block ends
    # the block in Streamlit's markdown renderer and leaks closing tags as text.
    st.markdown(
        f'<div class="page-header"><h1 class="page-title">{title}</h1>'
        f'<p class="page-subtitle">{subtitle}</p>{meta_html}</div>',
        unsafe_allow_html=True,
    )

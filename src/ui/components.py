"""Reusable UI components for the CX Operating System."""

import pandas as pd
import streamlit as st

from src.ui.styles import AMBER, GRAY_400, GREEN, RED, TEAL_LIGHT


def render_priority_badge(priority: str) -> str:
    css_class = f"priority-{priority.lower()}"
    return f'<span class="priority-badge {css_class}">{priority}</span>'


def render_status_indicator(status: str) -> str:
    color_map = {
        "green": GREEN,
        "amber": AMBER,
        "red": RED,
    }
    color = color_map.get(status.lower(), GRAY_400)
    return f'<span style="color:{color}; font-weight:600;">●</span>'


def render_opportunity_score_card(asset: str, score: float, band: str) -> None:
    band_lower = band.lower()
    color = {"critical": RED, "high": AMBER, "medium": TEAL_LIGHT, "low": GREEN}.get(
        band_lower, GRAY_400
    )
    st.markdown(
        f"""
        <div style="background:#111d35; border:1px solid {color}44; border-left:3px solid {color};
                    border-radius:8px; padding:0.8rem 1rem; margin-bottom:0.5rem;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="color:#f1f5f9; font-weight:600;">{asset}</span>
                <span style="color:{color}; font-weight:700; font-size:1.2rem;">{score:.0f}</span>
            </div>
            <div style="color:{color}; font-size:0.72rem; font-weight:500; text-transform:uppercase;">
                {band}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_ai_insight_card(title: str, body: str, is_live: bool = False) -> None:
    source_label = "Live AI Analysis" if is_live else "Precomputed Insight"
    st.markdown(
        f"""
        <div class="insight-card">
            <div class="insight-title">{source_label}: {title}</div>
            <div class="insight-body">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_asset_performance_table(summary_df: pd.DataFrame) -> None:
    """Render the asset performance matrix with conditional formatting."""

    def color_value(val, target, higher_better=True):
        if pd.isna(val):
            return GRAY_400
        if higher_better:
            return GREEN if val >= target else (AMBER if val >= target * 0.9 else RED)
        else:
            return GREEN if val <= target else (AMBER if val <= target * 1.2 else RED)

    header = """<table class="metric-table"><thead><tr>
        <th>Asset</th><th>Guests</th><th>CSAT</th><th>NPS</th>
        <th>Conversion</th><th>Rev/Guest</th><th>Queue</th>
        <th>SLA</th><th>Score</th><th>Status</th>
    </tr></thead><tbody>"""

    rows = ""
    for _, row in summary_df.iterrows():
        csat_c = color_value(row.get("csat", 0), 80)
        nps_c = color_value(row.get("nps", 0), 40)
        conv_c = color_value(row.get("b2c_conversion", 0), 70)
        rev_c = color_value(row.get("revenue_per_guest", 0), 75)
        queue_c = color_value(row.get("queue_time_minutes", 0), 12, higher_better=False)
        sla_c = color_value(row.get("complaint_sla_compliance", 0), 90)

        score = row.get("opportunity_score", 0)
        score_c = RED if score >= 75 else (AMBER if score >= 55 else (TEAL_LIGHT if score >= 35 else GREEN))

        rows += f"""<tr>
            <td style="font-weight:600;">{row['asset']}</td>
            <td>{row.get('guest_volume', 0):,.0f}</td>
            <td style="color:{csat_c};">{row.get('csat', 0):.1f}</td>
            <td style="color:{nps_c};">{row.get('nps', 0):.0f}</td>
            <td style="color:{conv_c};">{row.get('b2c_conversion', 0):.1f}%</td>
            <td style="color:{rev_c};">${row.get('revenue_per_guest', 0):.0f}</td>
            <td style="color:{queue_c};">{row.get('queue_time_minutes', 0):.0f}m</td>
            <td style="color:{sla_c};">{row.get('complaint_sla_compliance', 0):.0f}%</td>
            <td style="color:{score_c}; font-weight:700;">{score:.0f}</td>
            <td>{render_status_indicator(row.get('rag_status', 'amber'))}</td>
        </tr>"""

    st.markdown(header + rows + "</tbody></table>", unsafe_allow_html=True)


def render_action_table(actions_df: pd.DataFrame) -> None:
    """Render action center table."""
    if actions_df.empty:
        st.info("No actions to display.")
        return

    for _, row in actions_df.iterrows():
        priority_badge = render_priority_badge(str(row.get("priority", "Medium")))
        status = row.get("status", "Unknown")
        overdue = "overdue" if status == "Overdue" else ""
        status_color = RED if overdue else (GREEN if status == "Implemented" else GRAY_400)

        with st.expander(
            f"{row.get('action_id', '')} | {row.get('issue', '')[:60]} | {row.get('asset', '')}"
        ):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown(f"**Owner:** {row.get('owner', 'Unassigned')}")
                st.markdown(f"**Priority:** {priority_badge}", unsafe_allow_html=True)
            with col2:
                st.markdown(f"**Status:** <span style='color:{status_color}'>{status}</span>", unsafe_allow_html=True)
                st.markdown(f"**Due:** {row.get('due_date', 'N/A')}")
            with col3:
                st.markdown(f"**KPI:** {row.get('kpi_affected', 'N/A')}")
                st.markdown(f"**Benefit:** ${row.get('benefit_value', 0):,.0f}")


def render_evidence_table(feedback_df: pd.DataFrame, max_rows: int = 20) -> None:
    """Render feedback evidence with expandable text."""
    display_df = feedback_df.head(max_rows)
    for _, row in display_df.iterrows():
        sentiment = row.get("sentiment", "neutral")
        s_color = GREEN if sentiment == "positive" else (RED if "negative" in str(sentiment) else GRAY_400)
        with st.expander(
            f"{row.get('feedback_id', '')} | {row.get('asset', '')} | "
            f"{row.get('journey_stage', '')} | Rating: {row.get('rating', 'N/A')}"
        ):
            st.markdown(f"<span style='color:{s_color};'>● {sentiment}</span>", unsafe_allow_html=True)
            st.markdown(f"**Channel:** {row.get('channel', '')} | **Date:** {row.get('date', '')}")
            st.markdown(f"> {row.get('text', 'No feedback text')}")

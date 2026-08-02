"""Action Center page for CX & Commercial Performance Operating System.

Provides action tracking, status management, workload visibility,
and benefits-at-risk monitoring with full lifecycle workflow.
"""

from __future__ import annotations

import io
from typing import Any

import pandas as pd
import streamlit as st

from src.config import CURRENCY_CODE, format_currency
from src.metrics import dataset_reference_date
from src.ui import charts
from src.ui.layout import render_page_header

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ACTION_STATUS_WORKFLOW = [
    "AI Suggested",
    "Manager Reviewed",
    "Assigned",
    "In Progress",
    "Implemented",
    "Outcome Verified",
]

# "Overdue" is a delivery state the data carries, not a workflow stage. It has
# to be selectable, otherwise every overdue action silently resets to the first
# workflow stage in the status editor.
SELECTABLE_STATUSES = [*ACTION_STATUS_WORKFLOW, "Overdue"]

CLOSED_STATUSES = ["completed", "cancelled", "Implemented", "Outcome Verified"]

AGE_BANDS = ["0-7d", "8-14d", "15-30d", "31-60d", "60d+"]
AGE_BIN_EDGES = [0, 7, 14, 30, 60, float("inf")]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_overdue_actions(
    actions_df: pd.DataFrame,
    as_at: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Return actions past due at ``as_at`` and not closed.

    ``as_at`` defaults to today, but callers should pass the dataset reference
    date: a fixed dataset compared against the wall clock reports nearly every
    action as overdue once the calendar moves past the end of the data.
    """
    if actions_df is None or len(actions_df) == 0:
        return pd.DataFrame()

    if "due_date" not in actions_df.columns or "status" not in actions_df.columns:
        return pd.DataFrame()

    if as_at is None:
        as_at = pd.Timestamp.now().normalize()

    overdue = actions_df[
        (pd.to_datetime(actions_df["due_date"], errors="coerce") < as_at)
        & (~actions_df["status"].isin(CLOSED_STATUSES))
    ]
    return overdue


def _calculate_benefits_at_risk(overdue_df: pd.DataFrame) -> float:
    """Sum benefit_value for overdue actions."""
    if "benefit_value" in overdue_df.columns:
        return overdue_df["benefit_value"].fillna(0).sum()
    return 0.0


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_action_center(
    actions_df: pd.DataFrame,
    daily_df: pd.DataFrame | None = None,
    filters: dict[str, Any] | None = None,
) -> None:
    """Render the Action Center page."""

    filters = filters or {}

    if actions_df is None or len(actions_df) == 0:
        render_page_header(
            "Actions & Accountability",
            "Track, manage and verify actions arising from findings and operational insight",
        )
        st.info(
            "No actions available. Actions are created from AI findings in the "
            "Guest Voice page."
        )
        return

    actions_df = actions_df.copy()
    if "due_date" in actions_df.columns:
        actions_df["due_date"] = pd.to_datetime(actions_df["due_date"], errors="coerce")

    # Respect the global asset filter so this page moves with the rest of the app.
    if filters.get("assets") and "asset" in actions_df.columns:
        actions_df = actions_df[actions_df["asset"].isin(filters["assets"])]

    as_at = dataset_reference_date(daily_df if daily_df is not None else pd.DataFrame())

    render_page_header(
        "Actions & Accountability",
        "Track, manage and verify actions arising from findings and operational insight",
        meta=f"{len(actions_df)} actions in scope · overdue measured as at "
        f"{as_at.strftime('%d %b %Y')}",
    )

    if actions_df.empty:
        st.warning("No actions match the current asset filter.")
        return

    # ------------------------------------------------------------------
    # Summary Cards
    # ------------------------------------------------------------------
    overdue_df = _get_overdue_actions(actions_df, as_at=as_at)
    overdue_count = len(overdue_df)
    benefits_at_risk = _calculate_benefits_at_risk(overdue_df)
    total_actions = len(actions_df)
    completed = (
        len(actions_df[actions_df["status"].isin(CLOSED_STATUSES)])
        if "status" in actions_df.columns else 0
    )

    summary_cols = st.columns(4)
    with summary_cols[0]:
        st.metric("Total Actions", total_actions)
    with summary_cols[1]:
        # delta_color="inverse" on a negative-signed string rendered green,
        # which read as "good" for a rising overdue count.
        st.metric(
            "Overdue Actions",
            overdue_count,
            delta=f"{overdue_count} past due" if overdue_count else "none past due",
            delta_color="inverse" if overdue_count else "off",
        )
    with summary_cols[2]:
        st.metric("Completed", completed)
    with summary_cols[3]:
        st.metric("Benefits at Risk", format_currency(benefits_at_risk))

    st.divider()

    # ------------------------------------------------------------------
    # Charts Row
    # ------------------------------------------------------------------
    active = (
        actions_df[~actions_df["status"].isin(CLOSED_STATUSES)]
        if "status" in actions_df.columns else actions_df
    )

    chart_cols = st.columns(3)

    # Action Aging Chart
    with chart_cols[0]:
        st.subheader("Action Ageing")
        if "days_open" in actions_df.columns and len(active) > 0:
            banded = active.copy()
            banded["age_band"] = pd.cut(
                banded["days_open"], bins=AGE_BIN_EDGES, labels=AGE_BANDS, right=True
            )
            counts = banded["age_band"].value_counts().reindex(AGE_BANDS).fillna(0)
            # AGE_BANDS order is preserved explicitly; an alphabetical axis
            # would place "8-14d" after "60d+".
            charts.show(
                charts.chart_ordered_bar(
                    AGE_BANDS,
                    [float(v) for v in counts.tolist()],
                    colors=[
                        charts.GREEN, charts.TEAL_LIGHT, charts.AMBER,
                        charts.RED, charts.DEEP_RED,
                    ],
                    y_title="Open actions",
                )
            )
        elif "days_open" not in actions_df.columns:
            st.info("Ageing data not available.")
        else:
            st.info("No active actions.")

    # Status Distribution
    with chart_cols[1]:
        st.subheader("Status Distribution")
        if "status" in actions_df.columns:
            counts = actions_df["status"].value_counts()
            ordered = [s for s in SELECTABLE_STATUSES if s in counts.index]
            ordered += [s for s in counts.index if s not in SELECTABLE_STATUSES]
            # Horizontal: six status names do not fit a third-width column
            # without rotating to the point of illegibility.
            charts.show(
                charts.chart_horizontal_bar(
                    ordered,
                    [float(counts[s]) for s in ordered],
                    colors=[charts.STATUS_COLORS.get(s, charts.TEAL) for s in ordered],
                    x_title="Actions",
                    humanise_labels=False,
                    height=300,
                )
            )
        else:
            st.info("Status data not available.")

    # Owner Workload
    with chart_cols[2]:
        st.subheader("Owner Workload")
        if "owner" in actions_df.columns and len(active) > 0:
            owner_counts = active["owner"].value_counts().head(10)
            charts.show(
                charts.chart_horizontal_bar(
                    owner_counts.index.tolist(),
                    [float(v) for v in owner_counts.tolist()],
                    colors=charts.TEAL,
                    x_title="Open actions",
                    humanise_labels=False,
                    height=300,
                )
            )
        elif "owner" not in actions_df.columns:
            st.info("Owner data not available.")
        else:
            st.info("No active actions to show workload.")

    st.divider()

    # ------------------------------------------------------------------
    # Status Workflow Reference
    # ------------------------------------------------------------------
    with st.expander("Action Status Workflow"):
        st.markdown("Actions progress through the following stages:")
        workflow_text = " -> ".join(ACTION_STATUS_WORKFLOW)
        st.markdown(f"**{workflow_text}**")
        st.markdown("""
        - **AI Suggested**: Generated by AI analysis, pending human review
        - **Manager Reviewed**: A manager has assessed the recommendation
        - **Assigned**: Action has been assigned to an owner
        - **In Progress**: Work is underway
        - **Implemented**: Change has been made
        - **Outcome Verified**: Impact has been measured and confirmed
        """)

    st.divider()

    # ------------------------------------------------------------------
    # Full Action Table with Status Editing
    # ------------------------------------------------------------------
    st.subheader("All Actions")

    # Initialize editable status in session state
    if "action_statuses" not in st.session_state:
        st.session_state["action_statuses"] = {}

    display_df = actions_df.copy()

    # Apply any session state status overrides
    for idx, row in display_df.iterrows():
        action_id = row.get("action_id", str(idx))
        if action_id in st.session_state["action_statuses"]:
            display_df.at[idx, "status"] = st.session_state["action_statuses"][action_id]

    # Show the table
    display_cols = [c for c in [
        "action_id", "issue", "asset", "owner", "priority",
        "status", "due_date", "days_open", "benefit_value", "kpi_affected",
    ] if c in display_df.columns]

    st.dataframe(
        display_df[display_cols],
        use_container_width=True,
        hide_index=True,
        column_config={
            "due_date": st.column_config.DateColumn("Due date", format="DD MMM YYYY"),
            "benefit_value": st.column_config.NumberColumn(
                f"Benefit ({CURRENCY_CODE})", format="%,.0f"
            ),
            "days_open": st.column_config.NumberColumn("Days open", format="%d"),
        },
    )

    # ------------------------------------------------------------------
    # Action Detail Expansion with Status Editing
    # ------------------------------------------------------------------
    st.subheader("Action Details")

    for idx, row in display_df.iterrows():
        action_id = row.get("action_id", f"action_{idx}")
        issue = row.get("issue", "Unnamed action")

        status = str(row.get("status", ""))
        is_overdue = action_id in set(overdue_df.get("action_id", []))
        marker = " · OVERDUE" if is_overdue else ""

        with st.expander(f"[{action_id}] {issue}{marker}"):
            detail_cols = st.columns(2)

            due = row.get("due_date")
            due_text = due.strftime("%d %b %Y") if isinstance(due, pd.Timestamp) else "N/A"

            with detail_cols[0]:
                st.markdown(f"**Asset:** {row.get('asset', 'N/A')}")
                st.markdown(f"**Owner:** {row.get('owner', 'N/A')}")
                st.markdown(f"**Priority:** {row.get('priority', 'N/A')}")
                # The dataset column is `source`, not `source_finding`; the old
                # lookup always fell through to "N/A".
                st.markdown(f"**Source:** {row.get('source', 'N/A')}")
                st.markdown(f"**Days Open:** {row.get('days_open', 'N/A')}")

            with detail_cols[1]:
                st.markdown(f"**Due Date:** {due_text}")
                st.markdown(
                    f"**Benefit Value:** {format_currency(row.get('benefit_value', 0) or 0)}"
                )
                st.markdown(f"**KPI Affected:** {row.get('kpi_affected', 'N/A')}")
                st.markdown(f"**Expected Impact:** {row.get('expected_impact', 'N/A')}")
                st.markdown(f"**Review Status:** {row.get('review_status', 'N/A')}")

            # Status editor
            current_status = status or SELECTABLE_STATUSES[0]
            options = list(SELECTABLE_STATUSES)
            if current_status not in options:
                options.append(current_status)

            new_status = st.selectbox(
                "Update Status",
                options=options,
                index=options.index(current_status),
                key=f"status_select_{action_id}",
            )
            if new_status != current_status:
                if st.button("Save Status", key=f"save_status_{action_id}"):
                    st.session_state["action_statuses"][action_id] = new_status
                    st.success(f"Status updated to: {new_status}")
                    st.rerun()

    st.divider()

    # ------------------------------------------------------------------
    # Download Actions as CSV
    # ------------------------------------------------------------------
    st.subheader("Export")

    csv_buffer = io.StringIO()
    display_df.to_csv(csv_buffer, index=False)
    csv_data = csv_buffer.getvalue()

    st.download_button(
        label="Download Actions as CSV",
        data=csv_data,
        file_name="actions_export.csv",
        mime="text/csv",
        key="download_actions_csv",
    )

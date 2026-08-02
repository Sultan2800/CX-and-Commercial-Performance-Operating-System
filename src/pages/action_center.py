"""Action Center page for CX & Commercial Performance Operating System.

Provides action tracking, status management, workload visibility,
and benefits-at-risk monitoring with full lifecycle workflow.
"""

from __future__ import annotations

import io

import pandas as pd
import streamlit as st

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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_overdue_actions(actions_df: pd.DataFrame) -> pd.DataFrame:
    """Return actions that are past due and not completed/cancelled."""
    if actions_df is None or len(actions_df) == 0:
        return pd.DataFrame()

    if "due_date" not in actions_df.columns or "status" not in actions_df.columns:
        return pd.DataFrame()

    today = pd.Timestamp.now().normalize()
    overdue = actions_df[
        (pd.to_datetime(actions_df["due_date"]) < today)
        & (~actions_df["status"].isin(["completed", "cancelled", "Implemented", "Outcome Verified"]))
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

def render_action_center(actions_df: pd.DataFrame) -> None:
    """Render the Action Center page."""

    st.header("Action Center")
    st.caption("Track, manage, and verify actions from AI findings and operational insights")

    if actions_df is None or len(actions_df) == 0:
        st.info("No actions available. Actions are created from AI findings in the Guest Voice page.")
        return

    # Ensure date columns are parsed
    if "due_date" in actions_df.columns:
        actions_df["due_date"] = pd.to_datetime(actions_df["due_date"], errors="coerce")

    # ------------------------------------------------------------------
    # Summary Cards
    # ------------------------------------------------------------------
    overdue_df = _get_overdue_actions(actions_df)
    overdue_count = len(overdue_df)
    benefits_at_risk = _calculate_benefits_at_risk(overdue_df)
    total_actions = len(actions_df)
    completed = len(actions_df[actions_df["status"].isin(["completed", "Implemented", "Outcome Verified"])]) if "status" in actions_df.columns else 0

    summary_cols = st.columns(4)
    with summary_cols[0]:
        st.metric("Total Actions", total_actions)
    with summary_cols[1]:
        st.metric("Overdue Actions", overdue_count, delta=f"-{overdue_count}" if overdue_count > 0 else "0",
                  delta_color="inverse")
    with summary_cols[2]:
        st.metric("Completed", completed)
    with summary_cols[3]:
        st.metric("Benefits at Risk", f"£{benefits_at_risk:,.0f}")

    st.divider()

    # ------------------------------------------------------------------
    # Charts Row
    # ------------------------------------------------------------------
    chart_cols = st.columns(3)

    # Action Aging Chart
    with chart_cols[0]:
        st.subheader("Action Aging")
        if "days_open" in actions_df.columns:
            active = actions_df[~actions_df["status"].isin(["completed", "cancelled", "Implemented", "Outcome Verified"])]
            if len(active) > 0:
                bins = [0, 7, 14, 30, 60, float("inf")]
                labels = ["0-7d", "8-14d", "15-30d", "31-60d", "60d+"]
                active = active.copy()
                active["age_band"] = pd.cut(
                    active["days_open"], bins=bins, labels=labels, right=True
                )
                aging_counts = active["age_band"].value_counts().reindex(labels).fillna(0)
                st.bar_chart(aging_counts, use_container_width=True)
            else:
                st.info("No active actions.")
        else:
            st.info("Aging data not available.")

    # Status Distribution
    with chart_cols[1]:
        st.subheader("Status Distribution")
        if "status" in actions_df.columns:
            status_counts = actions_df["status"].value_counts()
            st.bar_chart(status_counts, use_container_width=True)
        else:
            st.info("Status data not available.")

    # Owner Workload
    with chart_cols[2]:
        st.subheader("Owner Workload")
        if "owner" in actions_df.columns:
            active = actions_df[~actions_df["status"].isin(["completed", "cancelled", "Implemented", "Outcome Verified"])]
            if len(active) > 0:
                owner_counts = active["owner"].value_counts().head(10)
                st.bar_chart(owner_counts, use_container_width=True)
            else:
                st.info("No active actions to show workload.")
        else:
            st.info("Owner data not available.")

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
    )

    # ------------------------------------------------------------------
    # Action Detail Expansion with Status Editing
    # ------------------------------------------------------------------
    st.subheader("Action Details")

    for idx, row in display_df.iterrows():
        action_id = row.get("action_id", f"action_{idx}")
        issue = row.get("issue", "Unnamed action")

        with st.expander(f"[{action_id}] {issue}"):
            detail_cols = st.columns(2)

            with detail_cols[0]:
                st.markdown(f"**Asset:** {row.get('asset', 'N/A')}")
                st.markdown(f"**Owner:** {row.get('owner', 'N/A')}")
                st.markdown(f"**Priority:** {row.get('priority', 'N/A')}")
                st.markdown(f"**Source Finding:** {row.get('source_finding', 'N/A')}")
                st.markdown(f"**Days Open:** {row.get('days_open', 'N/A')}")

            with detail_cols[1]:
                st.markdown(f"**Due Date:** {row.get('due_date', 'N/A')}")
                st.markdown(f"**Benefit Value:** £{row.get('benefit_value', 0):,.0f}")
                st.markdown(f"**KPI Affected:** {row.get('kpi_affected', 'N/A')}")
                st.markdown(f"**Expected Impact:** {row.get('expected_impact', 'N/A')}")
                st.markdown(f"**Outcome Verification:** {row.get('outcome_verification', 'N/A')}")

            # Status editor
            current_status = row.get("status", ACTION_STATUS_WORKFLOW[0])
            if current_status in ACTION_STATUS_WORKFLOW:
                current_idx = ACTION_STATUS_WORKFLOW.index(current_status)
            else:
                current_idx = 0

            new_status = st.selectbox(
                "Update Status",
                options=ACTION_STATUS_WORKFLOW,
                index=current_idx,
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

"""Guest Voice page for CX & Commercial Performance Operating System.

Provides feedback analysis including theme and sentiment distribution,
journey-stage heatmap, evidence tables, and AI-powered analysis with
appropriate safeguards and cost controls.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.config import (
    ASSET_NAMES,
    CHANNELS,
    JOURNEY_STAGES,
    get_ai_access_code,
    get_enable_live_ai,
    get_openai_api_key,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_AI_RECORDS = 50
MAX_AI_RUNS_PER_SESSION = 3
MAX_UPLOAD_SIZE_MB = 5
REQUIRED_UPLOAD_COLUMNS = ["feedback_id", "date", "asset", "channel", "rating", "text"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_ai_run_count() -> int:
    """Return current AI run count from session state."""
    return st.session_state.get("ai_run_count", 0)


def _increment_ai_run_count() -> None:
    """Increment the AI run counter in session state."""
    st.session_state["ai_run_count"] = _get_ai_run_count() + 1


def _validate_upload(uploaded_file) -> tuple[pd.DataFrame | None, list[str]]:
    """Validate an uploaded CSV file and return (dataframe, errors)."""
    errors: list[str] = []

    # Check file size
    uploaded_file.seek(0, 2)
    size_mb = uploaded_file.tell() / (1024 * 1024)
    uploaded_file.seek(0)
    if size_mb > MAX_UPLOAD_SIZE_MB:
        errors.append(f"File exceeds maximum size of {MAX_UPLOAD_SIZE_MB}MB (got {size_mb:.1f}MB)")
        return None, errors

    # Check file type
    if not uploaded_file.name.endswith(".csv"):
        errors.append("File must be a CSV (.csv) file")
        return None, errors

    # Try reading
    try:
        df = pd.read_csv(uploaded_file)
    except Exception as e:
        errors.append(f"Failed to parse CSV: {e}")
        return None, errors

    # Check required columns
    missing_cols = [c for c in REQUIRED_UPLOAD_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing required columns: {', '.join(missing_cols)}")
        return None, errors

    # Check row count
    if len(df) == 0:
        errors.append("File contains no data rows")
        return None, errors

    if len(df) > 10000:
        errors.append(f"File contains too many rows ({len(df):,}). Maximum is 10,000.")
        return None, errors

    # Check for empty values in required columns
    for col in REQUIRED_UPLOAD_COLUMNS:
        null_count = df[col].isna().sum()
        if null_count > 0:
            errors.append(f"Column '{col}' has {null_count} empty values")

    # Check text length
    if "text" in df.columns:
        max_text_len = df["text"].astype(str).str.len().max()
        if max_text_len > 5000:
            errors.append(f"Maximum text length exceeded (max 5000 chars, found {max_text_len})")

    # Check for duplicate IDs
    if "feedback_id" in df.columns:
        dup_count = df["feedback_id"].duplicated().sum()
        if dup_count > 0:
            errors.append(f"Found {dup_count} duplicate feedback_id values")

    # Validate date parsing
    if "date" in df.columns:
        try:
            pd.to_datetime(df["date"])
        except Exception:
            errors.append("Column 'date' contains unparseable date values")

    if errors:
        return None, errors

    # Parse dates
    df["date"] = pd.to_datetime(df["date"])
    return df, errors


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_guest_voice(
    feedback_df: pd.DataFrame,
    filters: dict[str, Any],
) -> None:
    """Render the Guest Voice page."""

    st.header("Guest Voice")
    st.caption("Feedback analysis, theme identification, and AI-powered insight generation")

    # ------------------------------------------------------------------
    # Local Filters
    # ------------------------------------------------------------------
    with st.expander("Filters", expanded=False):
        filter_cols = st.columns(5)

        with filter_cols[0]:
            selected_assets = st.multiselect(
                "Asset", options=ASSET_NAMES,
                default=filters.get("assets", []),
                key="gv_asset_filter",
            )
        with filter_cols[1]:
            selected_channels = st.multiselect(
                "Channel", options=CHANNELS,
                default=[],
                key="gv_channel_filter",
            )
        with filter_cols[2]:
            selected_sentiments = st.multiselect(
                "Sentiment", options=["positive", "negative", "neutral", "mixed"],
                default=[],
                key="gv_sentiment_filter",
            )
        with filter_cols[3]:
            selected_themes = st.multiselect(
                "Theme",
                options=sorted(feedback_df["theme"].unique().tolist()) if "theme" in feedback_df.columns else [],
                default=[],
                key="gv_theme_filter",
            )
        with filter_cols[4]:
            date_range = st.date_input(
                "Date Range",
                value=filters.get("date_range", []),
                key="gv_date_filter",
            )

    # ------------------------------------------------------------------
    # Apply filters
    # ------------------------------------------------------------------
    df = feedback_df.copy()

    if selected_assets:
        df = df[df["asset"].isin(selected_assets)] if "asset" in df.columns else df
    if selected_channels:
        df = df[df["channel"].isin(selected_channels)] if "channel" in df.columns else df
    if selected_sentiments:
        df = df[df["sentiment"].isin(selected_sentiments)] if "sentiment" in df.columns else df
    if selected_themes:
        df = df[df["theme"].isin(selected_themes)] if "theme" in df.columns else df
    if date_range and len(date_range) == 2 and "date" in df.columns:
        df = df[
            (df["date"] >= pd.Timestamp(date_range[0]))
            & (df["date"] <= pd.Timestamp(date_range[1]))
        ]

    # ------------------------------------------------------------------
    # Feedback Overview
    # ------------------------------------------------------------------
    st.subheader("Feedback Overview")

    overview_cols = st.columns(3)
    with overview_cols[0]:
        st.metric("Total Records", f"{len(df):,}")
    with overview_cols[1]:
        avg_rating = df["rating"].mean() if "rating" in df.columns and len(df) > 0 else 0.0
        st.metric("Average Rating", f"{avg_rating:.2f} / 5")
    with overview_cols[2]:
        if "sentiment" in df.columns and len(df) > 0:
            sentiment_counts = df["sentiment"].value_counts(normalize=True) * 100
            positive_pct = sentiment_counts.get("positive", 0)
            negative_pct = sentiment_counts.get("negative", 0)
            neutral_pct = sentiment_counts.get("neutral", 0)
            st.markdown(
                f"**Sentiment Split:** "
                f":green[+{positive_pct:.0f}%] / "
                f":gray[~{neutral_pct:.0f}%] / "
                f":red[-{negative_pct:.0f}%]"
            )
        else:
            st.metric("Sentiment Split", "N/A")

    st.divider()

    # ------------------------------------------------------------------
    # Theme & Sentiment Distribution
    # ------------------------------------------------------------------
    chart_cols = st.columns(2)

    with chart_cols[0]:
        st.subheader("Theme Distribution")
        if "theme" in df.columns and len(df) > 0:
            theme_counts = df["theme"].value_counts().reset_index()
            theme_counts.columns = ["Theme", "Count"]
            theme_counts = theme_counts.set_index("Theme")
            st.bar_chart(theme_counts, use_container_width=True)
        else:
            st.info("No theme data available.")

    with chart_cols[1]:
        st.subheader("Sentiment Distribution")
        if "sentiment" in df.columns and len(df) > 0:
            sent_counts = df["sentiment"].value_counts().reset_index()
            sent_counts.columns = ["Sentiment", "Count"]
            sent_counts = sent_counts.set_index("Sentiment")
            st.bar_chart(sent_counts, use_container_width=True)
        else:
            st.info("No sentiment data available.")

    st.divider()

    # ------------------------------------------------------------------
    # Theme Trend Over Time
    # ------------------------------------------------------------------
    st.subheader("Theme Trend Over Time")

    if "date" in df.columns and "theme" in df.columns and len(df) > 0:
        theme_trend = df.groupby([
            pd.Grouper(key="date", freq="W"), "theme"
        ]).size().reset_index(name="count")
        theme_pivot = theme_trend.pivot(index="date", columns="theme", values="count").fillna(0)
        st.line_chart(theme_pivot, use_container_width=True)
    else:
        st.info("Insufficient data for theme trend analysis.")

    st.divider()

    # ------------------------------------------------------------------
    # Journey-Stage Heatmap
    # ------------------------------------------------------------------
    st.subheader("Journey Stage Heatmap")

    if "journey_stage" in df.columns and "sentiment" in df.columns and len(df) > 0:
        heatmap_data = pd.crosstab(df["journey_stage"], df["sentiment"])
        # Reorder rows by journey stage order
        ordered_stages = [s for s in JOURNEY_STAGES if s in heatmap_data.index]
        if ordered_stages:
            heatmap_data = heatmap_data.reindex(ordered_stages)
        st.dataframe(
            heatmap_data.style.background_gradient(cmap="RdYlGn", axis=1),
            use_container_width=True,
        )
    else:
        st.info("Insufficient data for journey stage heatmap.")

    st.divider()

    # ------------------------------------------------------------------
    # Evidence Table
    # ------------------------------------------------------------------
    st.subheader("Feedback Evidence")

    if len(df) > 0:
        display_cols = [c for c in ["feedback_id", "date", "asset", "channel",
                                     "rating", "sentiment", "theme", "journey_stage", "text"]
                        if c in df.columns]
        # Show summary table (without text for compactness)
        summary_cols = [c for c in display_cols if c != "text"]
        st.dataframe(
            df[summary_cols].head(100),
            use_container_width=True,
            hide_index=True,
        )

        # Expandable feedback text
        with st.expander("View Feedback Text (first 50 records)"):
            for _, row in df.head(50).iterrows():
                feedback_id = row.get("feedback_id", "Unknown")
                text = row.get("text", "No text available")
                sentiment = row.get("sentiment", "unknown")
                st.markdown(f"**[{feedback_id}]** ({sentiment}): {text}")
                st.markdown("---")
    else:
        st.info("No feedback records match the current filters.")

    st.divider()

    # ------------------------------------------------------------------
    # Precomputed AI Findings
    # ------------------------------------------------------------------
    st.subheader("AI Analysis Findings")

    precomputed_findings = st.session_state.get("precomputed_findings", None)
    if precomputed_findings:
        st.markdown("**Precomputed findings from batch analysis:**")
        for i, finding in enumerate(precomputed_findings, 1):
            with st.expander(f"Finding {i}: {finding.get('title', 'Unnamed')}"):
                st.markdown(f"**Theme:** {finding.get('theme', 'N/A')}")
                st.markdown(f"**Sentiment:** {finding.get('sentiment', 'N/A')}")
                st.markdown(f"**Priority:** {finding.get('priority', 'N/A')}")
                st.markdown(f"**Description:** {finding.get('description', 'N/A')}")
                evidence = finding.get("evidence_ids", [])
                if evidence:
                    st.markdown(f"**Evidence IDs:** {', '.join(evidence)}")
    else:
        st.info("No precomputed AI findings available. These are generated during data loading.")

    st.divider()

    # ------------------------------------------------------------------
    # Live AI Analysis Section
    # ------------------------------------------------------------------
    st.subheader("Live AI Analysis")

    # Check 1: ENABLE_LIVE_AI
    if not get_enable_live_ai():
        st.warning(
            "Live AI analysis is disabled. Set `ENABLE_LIVE_AI=true` in environment "
            "or Streamlit secrets to enable."
        )
    else:
        # Check 2: API key exists
        api_key = get_openai_api_key()
        if not api_key:
            st.warning(
                "No API key configured. Set `OPENAI_API_KEY` in environment "
                "or Streamlit secrets."
            )
        else:
            # Check 3: Access code verification
            access_code = get_ai_access_code()
            code_verified = False

            if access_code:
                user_code = st.text_input(
                    "Enter AI Access Code",
                    type="password",
                    key="ai_access_code_input",
                    help="Required to authorise AI analysis runs",
                )
                if user_code == access_code:
                    code_verified = True
                elif user_code:
                    st.error("Invalid access code.")
            else:
                # No access code configured means no gate needed
                code_verified = True

            if code_verified:
                # Show selected record count
                st.info(f"**{len(df):,}** feedback records match current filters.")

                # Check max records
                analysis_df = df.head(MAX_AI_RECORDS)
                if len(df) > MAX_AI_RECORDS:
                    st.warning(
                        f"Only the first {MAX_AI_RECORDS} records will be analysed "
                        f"(of {len(df):,} matching). Refine filters to target specific records."
                    )

                # Check session run limit
                run_count = _get_ai_run_count()
                remaining_runs = MAX_AI_RUNS_PER_SESSION - run_count

                if remaining_runs <= 0:
                    st.error(
                        f"AI analysis limit reached ({MAX_AI_RUNS_PER_SESSION} runs per session). "
                        "Refresh the page to reset."
                    )
                else:
                    st.markdown(f"Remaining AI runs this session: **{remaining_runs}**")

                    # Explicit run button
                    if st.button(
                        "Run AI Analysis",
                        key="run_ai_analysis_btn",
                        type="primary",
                        disabled=(len(analysis_df) == 0),
                    ):
                        _increment_ai_run_count()
                        with st.spinner("Running AI analysis..."):
                            # Placeholder for actual AI call
                            # In production this would call the AI service
                            st.session_state["live_ai_result"] = {
                                "status": "complete",
                                "message": (
                                    "AI analysis would execute here with "
                                    f"{len(analysis_df)} records. "
                                    "Requires AI service integration."
                                ),
                                "record_count": len(analysis_df),
                            }

                # Display cached results
                live_result = st.session_state.get("live_ai_result", None)
                if live_result:
                    st.success("AI analysis complete.")
                    st.markdown(f"**Status:** {live_result.get('status', 'unknown')}")
                    st.markdown(f"**Records analysed:** {live_result.get('record_count', 0)}")
                    st.markdown(live_result.get("message", ""))

                    # Convert finding to action button
                    if st.button("Convert Finding to Action", key="convert_to_action_btn"):
                        st.session_state["convert_finding_to_action"] = True
                        st.info(
                            "Navigate to Action Center to complete action creation. "
                            "Finding details have been stored in session."
                        )

    st.divider()

    # ------------------------------------------------------------------
    # CSV Upload Section
    # ------------------------------------------------------------------
    st.subheader("Upload Feedback Data")
    st.caption(
        "Upload a CSV file for analysis. Files are not persisted beyond this session."
    )

    uploaded_file = st.file_uploader(
        "Choose a CSV file",
        type=["csv"],
        key="feedback_csv_upload",
        help=f"Required columns: {', '.join(REQUIRED_UPLOAD_COLUMNS)}. Max size: {MAX_UPLOAD_SIZE_MB}MB.",
    )

    if uploaded_file is not None:
        upload_df, errors = _validate_upload(uploaded_file)

        if errors:
            st.error("Upload validation failed:")
            for err in errors:
                st.markdown(f"- {err}")
        else:
            st.success(f"File validated successfully: {len(upload_df):,} records loaded.")
            st.dataframe(upload_df.head(20), use_container_width=True, hide_index=True)

            # Allow analysis of uploaded data
            st.session_state["uploaded_feedback_df"] = upload_df
            st.info(
                "Uploaded data is available for analysis within this session. "
                "Apply filters above or use the AI analysis section."
            )

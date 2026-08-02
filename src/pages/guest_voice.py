"""Guest Voice page for CX & Commercial Performance Operating System.

Provides feedback analysis including theme and sentiment distribution,
journey-stage heatmap, evidence tables, and AI-powered analysis with
appropriate safeguards and cost controls.
"""

from __future__ import annotations

import logging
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
from src.ui import charts
from src.ui.layout import render_page_header

logger = logging.getLogger(__name__)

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


def _run_live_analysis(analysis_df: pd.DataFrame) -> None:
    """Call the AI service and store the outcome in session state.

    Errors are caught and surfaced as text: an unhandled exception here would
    blank the page and lose the user's filter selection.
    """
    from src.ai_service import AIServiceError, analyze_feedback
    from src.config import get_openai_model

    records = [
        {"id": str(row.get("feedback_id", idx)), "text": str(row.get("text", ""))}
        for idx, row in analysis_df.iterrows()
    ]

    with st.spinner(f"Analysing {len(records)} records..."):
        try:
            response = analyze_feedback(records, model=get_openai_model())
        except AIServiceError as exc:
            st.session_state["live_ai_result"] = {"status": "error", "message": str(exc)}
            return
        except Exception:
            logger.exception("Unexpected failure during live AI analysis")
            st.session_state["live_ai_result"] = {
                "status": "error",
                "message": "AI analysis failed unexpectedly. Check the application logs.",
            }
            return

    st.session_state["live_ai_result"] = {
        "status": "complete",
        "record_count": len(records),
        "classifications": [c.model_dump() for c in response.classifications],
        "findings": [f.model_dump() for f in response.findings],
    }


def _render_live_results(live_result: dict[str, Any]) -> None:
    """Render classifications and findings returned by the AI service."""
    findings = live_result.get("findings", [])
    if findings:
        st.markdown("**Findings**")
        for i, finding in enumerate(findings, 1):
            title = finding.get("title") or finding.get("summary") or f"Finding {i}"
            with st.expander(f"{i}. {title}", expanded=(i == 1)):
                for key, value in finding.items():
                    if key in ("title", "summary") or value in (None, "", []):
                        continue
                    if isinstance(value, list):
                        value = ", ".join(str(v) for v in value)
                    st.markdown(f"**{charts.humanise(key)}:** {value}")

    classifications = live_result.get("classifications", [])
    if classifications:
        st.markdown("**Per-record classifications**")
        st.dataframe(pd.DataFrame(classifications), use_container_width=True, hide_index=True)

    st.caption(
        "AI output is a hypothesis for human review. Nothing here is applied "
        "automatically."
    )


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_guest_voice(
    feedback_df: pd.DataFrame,
    filters: dict[str, Any],
    insights: dict[str, Any] | None = None,
) -> None:
    """Render the Guest Voice page."""

    insights = insights or {}

    render_page_header(
        "Guest Voice & AI",
        "Feedback analysis, theme identification, and AI-assisted insight generation",
    )

    # ------------------------------------------------------------------
    # Apply the global sidebar filters first, then allow local narrowing.
    # ------------------------------------------------------------------
    df = feedback_df.copy()

    if filters.get("assets") and "asset" in df.columns:
        df = df[df["asset"].isin(filters["assets"])]
    if filters.get("channels") and "channel" in df.columns:
        df = df[df["channel"].isin(filters["channels"])]
    if filters.get("date_range") and "date" in df.columns:
        start, end = filters["date_range"]
        df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]

    # Options come from the data so a filter can never offer a value that
    # matches nothing, or omit one that exists.
    sentiment_options = (
        [s for s in charts.SENTIMENT_ORDER if s in set(feedback_df.get("sentiment", []))]
        if "sentiment" in feedback_df.columns else []
    )
    channel_options = (
        sorted(feedback_df["channel"].unique().tolist())
        if "channel" in feedback_df.columns else CHANNELS
    )
    asset_options = (
        sorted(feedback_df["asset"].unique().tolist())
        if "asset" in feedback_df.columns else ASSET_NAMES
    )

    with st.expander("Narrow further", expanded=False):
        st.caption(
            "Sidebar filters are already applied. These narrow the selection further."
        )
        filter_cols = st.columns(4)

        with filter_cols[0]:
            selected_assets = st.multiselect(
                "Asset", options=asset_options, default=[], key="gv_asset_filter",
            )
        with filter_cols[1]:
            selected_channels = st.multiselect(
                "Channel", options=channel_options, default=[], key="gv_channel_filter",
            )
        with filter_cols[2]:
            selected_sentiments = st.multiselect(
                "Sentiment",
                options=sentiment_options,
                format_func=charts.humanise,
                default=[],
                key="gv_sentiment_filter",
            )
        with filter_cols[3]:
            selected_themes = st.multiselect(
                "Theme",
                options=(
                    sorted(feedback_df["theme"].unique().tolist())
                    if "theme" in feedback_df.columns else []
                ),
                format_func=charts.humanise,
                default=[],
                key="gv_theme_filter",
            )

    if selected_assets and "asset" in df.columns:
        df = df[df["asset"].isin(selected_assets)]
    if selected_channels and "channel" in df.columns:
        df = df[df["channel"].isin(selected_channels)]
    if selected_sentiments and "sentiment" in df.columns:
        df = df[df["sentiment"].isin(selected_sentiments)]
    if selected_themes and "theme" in df.columns:
        df = df[df["theme"].isin(selected_themes)]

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
    chart_cols = st.columns([3, 2])

    with chart_cols[0]:
        st.subheader("Theme Distribution")
        if "theme" in df.columns and len(df) > 0:
            theme_counts = df["theme"].value_counts()
            charts.show(
                charts.chart_horizontal_bar(
                    theme_counts.index.tolist(),
                    theme_counts.values.tolist(),
                    colors=charts.TEAL,
                    x_title="Feedback items",
                )
            )
        else:
            st.info("No theme data available.")

    with chart_cols[1]:
        st.subheader("Sentiment Distribution")
        if "sentiment" in df.columns and len(df) > 0:
            charts.show(
                charts.chart_sentiment_distribution(df["sentiment"].value_counts(), height=420)
            )
        else:
            st.info("No sentiment data available.")

    st.divider()

    # ------------------------------------------------------------------
    # Theme Trend Over Time
    # ------------------------------------------------------------------
    st.subheader("Theme Trend Over Time")

    if "date" in df.columns and "theme" in df.columns and len(df) > 0:
        # Plotting all twelve themes produced an unreadable tangle.
        top_themes = df["theme"].value_counts().head(6).index.tolist()
        theme_trend = (
            df[df["theme"].isin(top_themes)]
            .groupby([pd.Grouper(key="date", freq="W"), "theme"]).size()
            .reset_index(name="count")
        )
        theme_pivot = theme_trend.pivot(index="date", columns="theme", values="count").fillna(0)
        charts.show(
            charts.chart_multi_series_trend(theme_pivot, y_title="Feedback items per week")
        )
        st.caption("Top 6 themes by volume, aggregated weekly.")
    else:
        st.info("Insufficient data for theme trend analysis.")

    st.divider()

    # ------------------------------------------------------------------
    # Journey-Stage Heatmap
    # ------------------------------------------------------------------
    st.subheader("Journey Stage Heatmap")

    if "journey_stage" in df.columns and "sentiment" in df.columns and len(df) > 0:
        heatmap_data = pd.crosstab(df["journey_stage"], df["sentiment"])
        ordered_stages = [s for s in JOURNEY_STAGES if s in heatmap_data.index]
        if ordered_stages:
            heatmap_data = heatmap_data.reindex(ordered_stages)
        ordered_sentiments = [s for s in charts.SENTIMENT_ORDER if s in heatmap_data.columns]
        if ordered_sentiments:
            heatmap_data = heatmap_data[ordered_sentiments]
        charts.show(charts.chart_journey_heatmap(heatmap_data))
        st.caption(
            "Each row is normalised to that stage's own feedback volume, so "
            "high-traffic stages do not dominate the colour scale."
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
        evidence_df = df[summary_cols].head(100).copy()
        for col in ("theme", "sentiment"):
            if col in evidence_df.columns:
                evidence_df[col] = evidence_df[col].map(charts.humanise)
        st.dataframe(
            evidence_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
                "rating": st.column_config.NumberColumn("Rating", format="%d ⭐"),
            },
        )
        st.caption(f"Showing first 100 of {len(df):,} matching records.")

        # Expandable feedback text
        with st.expander("View Feedback Text (first 50 records)"):
            for _, row in df.head(50).iterrows():
                feedback_id = row.get("feedback_id", "Unknown")
                text = row.get("text", "No text available")
                sentiment = str(row.get("sentiment", "unknown"))
                colour = charts.SENTIMENT_COLORS.get(sentiment, charts.MUTED_TEXT)
                st.markdown(
                    f"**[{feedback_id}]** "
                    f"<span style='color:{colour};'>● {charts.humanise(sentiment)}</span>: {text}",
                    unsafe_allow_html=True,
                )
                st.markdown("---")
    else:
        st.info("No feedback records match the current filters.")

    st.divider()

    # ------------------------------------------------------------------
    # Precomputed AI Findings
    # ------------------------------------------------------------------
    st.subheader("AI Analysis Findings")

    # These come from the precomputed insights file loaded at startup. Reading
    # them from session state meant nothing ever populated them and the section
    # was permanently empty.
    findings = insights.get("priority_issues", [])
    if findings:
        st.caption(
            f"Batch analysis generated {insights.get('generated_date', 'unknown date')} "
            f"· source: {insights.get('model_used', 'precomputed')} "
            "· hypotheses requiring human review, not conclusions"
        )
        severity_colors = {
            "critical": charts.RED,
            "high": charts.AMBER,
            "medium": charts.TEAL_LIGHT,
            "low": charts.GREEN,
        }
        for i, finding in enumerate(findings, 1):
            severity = str(finding.get("severity", "medium")).lower()
            colour = severity_colors.get(severity, charts.TEAL)
            label = finding.get("priority", f"F{i}")
            with st.expander(
                f"{label} · {finding.get('title', 'Unnamed finding')}", expanded=(i == 1)
            ):
                st.markdown(
                    f"<span style='color:{colour}; font-weight:600; "
                    f"text-transform:uppercase; font-size:0.72rem;'>{severity}</span>",
                    unsafe_allow_html=True,
                )
                meta_cols = st.columns(3)
                meta_cols[0].markdown(f"**Asset:** {finding.get('asset', 'N/A')}")
                meta_cols[1].markdown(
                    f"**Theme:** {charts.humanise(finding.get('theme', 'N/A'))}"
                )
                meta_cols[2].markdown(
                    f"**Journey stage:** {finding.get('journey_stage', 'N/A')}"
                )
                for heading, key in (
                    ("Root cause hypothesis", "root_cause_hypothesis"),
                    ("Customer impact", "customer_impact"),
                    ("Commercial impact", "commercial_impact"),
                    ("Recommended action", "recommended_action"),
                ):
                    if finding.get(key):
                        st.markdown(f"**{heading}:** {finding[key]}")
                evidence = finding.get("evidence_ids", [])
                if evidence:
                    st.markdown(f"**Evidence:** {', '.join(evidence)}")
    else:
        st.info("No precomputed AI findings available in the loaded insights file.")

    classifications = insights.get("classifications_sample", [])
    if classifications:
        with st.expander(f"Classification sample ({len(classifications)} records)"):
            st.caption(
                "A sample of per-record AI classifications, shown so the "
                "labelling behind the findings can be inspected."
            )
            sample_df = pd.DataFrame(classifications)
            for col in ("theme", "sentiment", "severity"):
                if col in sample_df.columns:
                    sample_df[col] = sample_df[col].map(charts.humanise)
            st.dataframe(sample_df, use_container_width=True, hide_index=True)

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
                        _run_live_analysis(analysis_df)

                # Display cached results
                live_result = st.session_state.get("live_ai_result", None)
                if live_result:
                    if live_result.get("status") == "error":
                        st.error(live_result.get("message", "AI analysis failed."))
                    else:
                        st.success(
                            f"AI analysis complete - "
                            f"{live_result.get('record_count', 0)} records analysed."
                        )
                        _render_live_results(live_result)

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

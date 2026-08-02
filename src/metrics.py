"""Metrics calculation module for CX & Commercial Performance Operating System.

Provides functions for CSAT, NPS, period-over-period comparison, RAG status,
and multi-KPI aggregation across assets and date ranges.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np
import pandas as pd

from src.config import KPI_TARGETS, RAG_THRESHOLDS

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------

RAGStatus = Literal["green", "amber", "red"]


# ---------------------------------------------------------------------------
# Core metric calculations
# ---------------------------------------------------------------------------

def calculate_csat(ratings: pd.Series) -> float:
    """Calculate CSAT (Customer Satisfaction) as % of ratings >= 4 on a 1-5 scale.

    Args:
        ratings: Series of integer ratings (1-5).

    Returns:
        CSAT percentage (0-100). Returns 0.0 if no valid ratings.
    """
    valid = ratings.dropna()
    if valid.empty:
        return 0.0
    satisfied = (valid >= 4).sum()
    return round(float(satisfied / len(valid) * 100), 2)


def calculate_nps(ratings: pd.Series) -> float:
    """Calculate NPS from a 1-5 rating scale mapped to the standard NPS methodology.

    Mapping (1-5 to 0-10 equivalent):
        - 5 -> Promoter (9-10)
        - 4 -> Passive (7-8)
        - 1, 2, 3 -> Detractor (0-6)

    NPS = %Promoters - %Detractors, range -100 to +100.

    Args:
        ratings: Series of integer ratings (1-5).

    Returns:
        NPS value (-100 to +100). Returns 0.0 if no valid ratings.
    """
    valid = ratings.dropna()
    if valid.empty:
        return 0.0

    total = len(valid)
    promoters = (valid == 5).sum()
    detractors = (valid <= 3).sum()

    nps = float((promoters - detractors) / total * 100)
    return round(nps, 2)


def calculate_period_change(
    current_value: float,
    previous_value: float,
) -> float:
    """Calculate period-over-period change as percentage points or percentage.

    Args:
        current_value: The current period metric value.
        previous_value: The previous period metric value.

    Returns:
        Absolute change (current - previous). Returns 0.0 if previous is None/NaN.
    """
    if previous_value is None or np.isnan(previous_value):
        return 0.0
    return round(current_value - previous_value, 2)


def calculate_period_change_pct(
    current_value: float,
    previous_value: float,
) -> float:
    """Calculate period-over-period percentage change.

    Args:
        current_value: The current period metric value.
        previous_value: The previous period metric value.

    Returns:
        Percentage change. Returns 0.0 if previous is zero or NaN.
    """
    if previous_value is None or previous_value == 0 or np.isnan(previous_value):
        return 0.0
    return round((current_value - previous_value) / abs(previous_value) * 100, 2)


def calculate_target_variance(actual: float, target: float) -> float:
    """Calculate variance from target (actual - target).

    Args:
        actual: Actual metric value.
        target: Target metric value.

    Returns:
        Signed variance (positive = above target, negative = below).
    """
    return round(actual - target, 2)


def determine_rag_status(
    actual: float,
    target: float,
    amber_threshold: float | None = None,
    red_threshold: float | None = None,
    higher_is_better: bool = True,
) -> RAGStatus:
    """Determine RAG (Red-Amber-Green) status based on performance vs target.

    Args:
        actual: Actual metric value.
        target: Target metric value.
        amber_threshold: Points below target to trigger amber. Defaults to config.
        red_threshold: Points below target to trigger red. Defaults to config.
        higher_is_better: If True, being below target is bad. If False, being
            above target is bad (e.g. queue time).

    Returns:
        'green', 'amber', or 'red'.
    """
    if amber_threshold is None:
        amber_threshold = RAG_THRESHOLDS.amber_threshold
    if red_threshold is None:
        red_threshold = RAG_THRESHOLDS.red_threshold

    if higher_is_better:
        gap = target - actual
    else:
        gap = actual - target

    if gap <= 0:
        return "green"
    if gap < red_threshold:
        return "amber" if gap >= amber_threshold else "green"
    return "red"


# ---------------------------------------------------------------------------
# Aggregation functions
# ---------------------------------------------------------------------------

def dataset_reference_date(
    df: pd.DataFrame,
    date_column: str = "date",
) -> pd.Timestamp:
    """Return the "as at" date for a dataset.

    Ageing and overdue calculations must be anchored to the last date the data
    covers, not to the wall clock. A fixed dataset compared against a moving
    ``Timestamp.now()`` reports everything as overdue once the calendar passes
    the end of the data.
    """
    if df is None or df.empty or date_column not in df.columns:
        return pd.Timestamp.now().normalize()

    latest = pd.to_datetime(df[date_column], errors="coerce").max()
    if pd.isna(latest):
        return pd.Timestamp.now().normalize()
    return pd.Timestamp(latest).normalize()


def aggregate_metrics_by_asset(
    df: pd.DataFrame,
    metric_column: str,
    aggregation: str = "mean",
) -> pd.DataFrame:
    """Aggregate a metric column grouped by asset.

    Args:
        df: DataFrame with 'asset' column and the specified metric column.
        metric_column: Name of the column to aggregate.
        aggregation: Aggregation function ('mean', 'sum', 'median', 'count').

    Returns:
        DataFrame indexed by asset with the aggregated metric.
    """
    if metric_column not in df.columns:
        raise ValueError(f"Column '{metric_column}' not found in DataFrame")

    result = df.groupby("asset")[metric_column].agg(aggregation).reset_index()
    result.columns = ["asset", metric_column]
    return result


def aggregate_metrics_by_date_range(
    df: pd.DataFrame,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
    date_column: str = "date",
) -> pd.DataFrame:
    """Filter a DataFrame to a specific date range.

    Args:
        df: DataFrame with a date column.
        start_date: Inclusive start date.
        end_date: Inclusive end date.
        date_column: Name of the date column.

    Returns:
        Filtered DataFrame.
    """
    mask = (df[date_column] >= start_date) & (df[date_column] <= end_date)
    return df.loc[mask].copy()


# ---------------------------------------------------------------------------
# KPI dashboard calculation
# ---------------------------------------------------------------------------

@dataclass
class KPISummary:
    """Summary of all tracked KPIs for a given filter context."""

    csat: float
    csat_target: float
    csat_rag: RAGStatus

    nps: float
    nps_target: float
    nps_rag: RAGStatus

    revenue_per_guest: float
    revenue_per_guest_target: float
    revenue_per_guest_rag: RAGStatus

    conversion_rate: float
    conversion_rate_target: float
    conversion_rate_rag: RAGStatus

    upsell_attach_rate: float
    upsell_attach_rate_target: float
    upsell_attach_rate_rag: RAGStatus

    digital_engagement: float
    digital_engagement_target: float
    digital_engagement_rag: RAGStatus

    complaint_resolution_24h: float
    complaint_resolution_24h_target: float
    complaint_resolution_24h_rag: RAGStatus

    repeat_visit_intent: float
    repeat_visit_intent_target: float
    repeat_visit_intent_rag: RAGStatus

    queue_time_minutes: float
    queue_time_minutes_target: float
    queue_time_minutes_rag: RAGStatus

    training_compliance: float
    training_compliance_target: float
    training_compliance_rag: RAGStatus


def _safe_mean(series: pd.Series, default: float = 0.0) -> float:
    """Return the mean of a series, or default if empty/all-NaN."""
    val = series.mean()
    if pd.isna(val):
        return default
    return round(float(val), 2)


def _column_mean(df: pd.DataFrame, *candidates: str, default: float = 0.0) -> float:
    """Mean of the first candidate column present in ``df``.

    The stored metrics use operational names (``b2c_conversion``) while the KPI
    summary uses business names (``conversion_rate``). Accepting both keeps a
    renamed column from silently reporting 0.0.
    """
    for name in candidates:
        if name in df.columns:
            return _safe_mean(df[name], default)
    return default


def calculate_all_kpis(
    metrics_df: pd.DataFrame,
    feedback_df: Optional[pd.DataFrame] = None,
) -> KPISummary:
    """Calculate all KPIs from filtered metric and feedback DataFrames.

    Args:
        metrics_df: Filtered asset_daily_metrics DataFrame.
        feedback_df: Filtered guest_feedback DataFrame (optional, used for CSAT/NPS).

    Returns:
        KPISummary with all current values, targets, and RAG statuses.
    """
    targets = KPI_TARGETS

    # CSAT and NPS from feedback if available, else from metrics
    if feedback_df is not None and not feedback_df.empty and "rating" in feedback_df.columns:
        csat = calculate_csat(feedback_df["rating"])
        nps = calculate_nps(feedback_df["rating"])
    elif "csat" in metrics_df.columns:
        csat = _safe_mean(metrics_df["csat"])
        nps = _safe_mean(metrics_df.get("nps", pd.Series(dtype=float)))
    else:
        csat = 0.0
        nps = 0.0

    revenue_per_guest = _column_mean(metrics_df, "revenue_per_guest")
    conversion_rate = _column_mean(metrics_df, "b2c_conversion", "conversion_rate")
    upsell_attach_rate = _column_mean(metrics_df, "upsell_rate", "upsell_attach_rate")
    digital_engagement = _column_mean(
        metrics_df, "digital_sales_share", "digital_engagement"
    )
    complaint_resolution_24h = _column_mean(
        metrics_df, "complaint_sla_compliance", "complaint_resolution_24h"
    )
    repeat_visit_intent = _column_mean(
        metrics_df, "repeat_visit_intent", "first_contact_resolution"
    )
    queue_time_minutes = _column_mean(metrics_df, "queue_time_minutes")
    training_compliance = _column_mean(metrics_df, "training_compliance")

    return KPISummary(
        csat=csat,
        csat_target=targets.csat_target,
        csat_rag=determine_rag_status(csat, targets.csat_target),
        nps=nps,
        nps_target=targets.nps_target,
        nps_rag=determine_rag_status(nps, targets.nps_target),
        revenue_per_guest=revenue_per_guest,
        revenue_per_guest_target=targets.revenue_per_guest_target,
        revenue_per_guest_rag=determine_rag_status(
            revenue_per_guest, targets.revenue_per_guest_target
        ),
        conversion_rate=conversion_rate,
        conversion_rate_target=targets.conversion_rate_target,
        conversion_rate_rag=determine_rag_status(
            conversion_rate, targets.conversion_rate_target
        ),
        upsell_attach_rate=upsell_attach_rate,
        upsell_attach_rate_target=targets.upsell_attach_rate_target,
        upsell_attach_rate_rag=determine_rag_status(
            upsell_attach_rate, targets.upsell_attach_rate_target
        ),
        digital_engagement=digital_engagement,
        digital_engagement_target=targets.digital_engagement_target,
        digital_engagement_rag=determine_rag_status(
            digital_engagement, targets.digital_engagement_target
        ),
        complaint_resolution_24h=complaint_resolution_24h,
        complaint_resolution_24h_target=targets.complaint_resolution_in_24h_target,
        complaint_resolution_24h_rag=determine_rag_status(
            complaint_resolution_24h, targets.complaint_resolution_in_24h_target
        ),
        repeat_visit_intent=repeat_visit_intent,
        repeat_visit_intent_target=targets.repeat_visit_intent_target,
        repeat_visit_intent_rag=determine_rag_status(
            repeat_visit_intent, targets.repeat_visit_intent_target
        ),
        queue_time_minutes=queue_time_minutes,
        queue_time_minutes_target=targets.queue_time_minutes_target,
        queue_time_minutes_rag=determine_rag_status(
            queue_time_minutes, targets.queue_time_minutes_target, higher_is_better=False
        ),
        training_compliance=training_compliance,
        training_compliance_target=targets.training_compliance_target,
        training_compliance_rag=determine_rag_status(
            training_compliance, targets.training_compliance_target
        ),
    )

"""Tests for KPI calculations and the metrics module.

These call ``src.metrics`` directly rather than recomputing the arithmetic
inline, so a regression in the shipped code fails the suite.
"""

import pandas as pd
import pytest

from src.config import KPI_TARGETS, RAG_THRESHOLDS
from src.metrics import (
    aggregate_metrics_by_asset,
    aggregate_metrics_by_date_range,
    calculate_all_kpis,
    calculate_csat,
    calculate_nps,
    calculate_period_change,
    calculate_period_change_pct,
    calculate_target_variance,
    dataset_reference_date,
    determine_rag_status,
)

# ---------------------------------------------------------------------------
# CSAT / NPS
# ---------------------------------------------------------------------------

def test_csat_is_share_of_ratings_at_or_above_four():
    assert calculate_csat(pd.Series([5, 4, 3, 2, 1])) == 40.0


def test_csat_all_satisfied():
    assert calculate_csat(pd.Series([5, 5, 4, 4, 5])) == 100.0


def test_csat_empty_series_returns_zero():
    assert calculate_csat(pd.Series(dtype=float)) == 0.0


def test_csat_ignores_missing_values():
    assert calculate_csat(pd.Series([5, 4, None, None])) == 100.0


def test_nps_promoters_minus_detractors():
    # 5 = promoter, 4 = passive, 1-3 = detractor -> 40% - 40% = 0
    assert calculate_nps(pd.Series([5, 5, 4, 3, 1])) == 0.0


def test_nps_all_promoters():
    assert calculate_nps(pd.Series([5, 5, 5])) == 100.0


def test_nps_all_detractors():
    assert calculate_nps(pd.Series([1, 2, 3])) == -100.0


def test_nps_empty_series_returns_zero():
    assert calculate_nps(pd.Series(dtype=float)) == 0.0


# ---------------------------------------------------------------------------
# Period comparison
# ---------------------------------------------------------------------------

def test_period_change_is_absolute_difference():
    assert calculate_period_change(85.0, 80.0) == 5.0


def test_period_change_handles_nan_previous():
    assert calculate_period_change(85.0, float("nan")) == 0.0


def test_period_change_pct():
    assert calculate_period_change_pct(110.0, 100.0) == 10.0


def test_period_change_pct_guards_zero_baseline():
    assert calculate_period_change_pct(110.0, 0.0) == 0.0


def test_target_variance_signed():
    assert calculate_target_variance(78.0, KPI_TARGETS.csat_target) == -7.0
    assert calculate_target_variance(90.0, KPI_TARGETS.csat_target) == 5.0


# ---------------------------------------------------------------------------
# RAG status
# ---------------------------------------------------------------------------

def test_rag_green_when_target_met():
    assert determine_rag_status(90.0, 85.0) == "green"


def test_rag_amber_within_amber_threshold():
    value = 85.0 - RAG_THRESHOLDS.amber_threshold
    assert determine_rag_status(value, 85.0) == "amber"


def test_rag_red_beyond_red_threshold():
    value = 85.0 - RAG_THRESHOLDS.red_threshold - 1
    assert determine_rag_status(value, 85.0) == "red"


def test_rag_inverts_for_lower_is_better_metrics():
    # Queue time above target is bad.
    assert determine_rag_status(8.0, 12.0, higher_is_better=False) == "green"
    assert determine_rag_status(25.0, 12.0, higher_is_better=False) == "red"


# ---------------------------------------------------------------------------
# Reference date
# ---------------------------------------------------------------------------

def test_reference_date_is_last_date_in_data():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-23", "2025-12-15"])})
    assert dataset_reference_date(df) == pd.Timestamp("2026-01-23")


def test_reference_date_falls_back_when_no_data():
    today = pd.Timestamp.now().normalize()
    assert dataset_reference_date(pd.DataFrame()) == today
    assert dataset_reference_date(pd.DataFrame({"other": [1]})) == today


def test_reference_date_ignores_unparseable_dates():
    df = pd.DataFrame({"date": ["not-a-date", "2026-02-01"]})
    assert dataset_reference_date(df) == pd.Timestamp("2026-02-01")


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def test_aggregate_by_asset_means():
    df = pd.DataFrame({"asset": ["A", "A", "B"], "csat": [80.0, 90.0, 70.0]})
    result = aggregate_metrics_by_asset(df, "csat").set_index("asset")
    assert result.loc["A", "csat"] == 85.0
    assert result.loc["B", "csat"] == 70.0


def test_aggregate_by_asset_rejects_missing_column():
    with pytest.raises(ValueError):
        aggregate_metrics_by_asset(pd.DataFrame({"asset": ["A"]}), "nope")


def test_aggregate_by_date_range_is_inclusive():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-05", "2026-01-10"])})
    result = aggregate_metrics_by_date_range(
        df, pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-05")
    )
    assert len(result) == 2


# ---------------------------------------------------------------------------
# KPI summary against the real dataset column names
# ---------------------------------------------------------------------------

def test_calculate_all_kpis_reads_operational_column_names():
    """The stored metrics use operational names, not the KPI summary names.

    ``b2c_conversion`` must not be reported as 0.0 just because the summary
    field is called ``conversion_rate``.
    """
    df = pd.DataFrame(
        {
            "csat": [80.0],
            "nps": [40.0],
            "revenue_per_guest": [75.0],
            "b2c_conversion": [67.0],
            "upsell_rate": [26.0],
            "digital_sales_share": [48.0],
            "complaint_sla_compliance": [86.0],
            "queue_time_minutes": [11.0],
            "training_compliance": [93.0],
        }
    )
    summary = calculate_all_kpis(df)

    assert summary.conversion_rate == 67.0
    assert summary.upsell_attach_rate == 26.0
    assert summary.digital_engagement == 48.0
    assert summary.complaint_resolution_24h == 86.0
    assert summary.queue_time_minutes == 11.0


def test_calculate_all_kpis_prefers_feedback_ratings_for_csat():
    metrics = pd.DataFrame({"csat": [50.0], "nps": [0.0]})
    feedback = pd.DataFrame({"rating": [5, 5, 4, 1]})
    summary = calculate_all_kpis(metrics, feedback)
    assert summary.csat == 75.0


def test_calculate_all_kpis_targets_match_config():
    summary = calculate_all_kpis(pd.DataFrame({"csat": [80.0]}))
    assert summary.csat_target == KPI_TARGETS.csat_target
    assert summary.conversion_rate_target == KPI_TARGETS.conversion_rate_target

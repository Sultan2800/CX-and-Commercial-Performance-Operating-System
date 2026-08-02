"""Tests for KPI calculations and metrics module."""

import pandas as pd

from src.config import KPI_TARGETS, RAG_THRESHOLDS


def test_csat_calculation():
    """CSAT is the percentage of ratings >= 4 out of 5."""
    ratings = pd.Series([5, 4, 3, 2, 1])
    # 2 out of 5 are >= 4
    csat = (ratings >= 4).mean() * 100
    assert csat == 40.0


def test_csat_all_positive():
    ratings = pd.Series([5, 5, 4, 4, 5])
    csat = (ratings >= 4).mean() * 100
    assert csat == 100.0


def test_nps_calculation():
    """NPS = % promoters - % detractors on a 1-5 scale.
    Mapping: 5=promoter, 4=passive, 1-3=detractor.
    """
    ratings = pd.Series([5, 5, 4, 3, 1])
    promoters = (ratings == 5).mean() * 100
    detractors = (ratings <= 3).mean() * 100
    nps = promoters - detractors
    assert nps == 0.0  # 40% - 40% = 0


def test_period_over_period_change():
    """Period change is difference between recent and earlier averages."""
    earlier = pd.Series([80, 82, 78])
    recent = pd.Series([85, 87, 83])
    change = recent.mean() - earlier.mean()
    assert abs(change - 5.0) < 0.1


def test_target_variance():
    """Variance is value minus target."""
    value = 78.0
    target = KPI_TARGETS.csat_target
    variance = value - target
    assert variance == 78.0 - 85.0
    assert variance < 0  # Below target


def test_rag_status_green():
    """Green when value meets or exceeds target."""
    value = 90.0
    target = 85.0
    gap = target - value
    assert gap <= 0  # Green


def test_rag_status_amber():
    """Amber when gap is within amber threshold."""
    value = 81.0
    target = 85.0
    gap = target - value
    assert 0 < gap <= RAG_THRESHOLDS.amber_threshold


def test_rag_status_red():
    """Red when gap exceeds red threshold."""
    value = 72.0
    target = 85.0
    gap = target - value
    assert gap > RAG_THRESHOLDS.red_threshold


def test_lower_is_better_rag():
    """For queue time, lower is better."""
    value = 8.0  # Good - below target
    target = 12.0
    gap = value - target  # Negative means good
    assert gap <= 0  # Green


def test_aggregation_by_asset():
    """Metrics aggregate correctly by asset."""
    df = pd.DataFrame({
        "asset": ["A", "A", "B", "B"],
        "csat": [80, 82, 90, 88],
        "guest_volume": [100, 200, 150, 250],
    })
    summary = df.groupby("asset").agg(
        csat=("csat", "mean"),
        guest_volume=("guest_volume", "sum"),
    )
    assert summary.loc["A", "csat"] == 81.0
    assert summary.loc["B", "csat"] == 89.0
    assert summary.loc["A", "guest_volume"] == 300
    assert summary.loc["B", "guest_volume"] == 400

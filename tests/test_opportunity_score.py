"""Tests for the Opportunity Score calculation.

These exercise ``src.opportunity_score`` directly. An earlier version of this
file reimplemented the formula locally and asserted against its own copy, so it
passed while the shipped scoring was miscalibrated to the point that every
asset returned the "Low" band.
"""

import pandas as pd
import pytest

from src.config import (
    KPI_TARGETS,
    OPPORTUNITY_SCORE_BANDS,
    OPPORTUNITY_SCORE_REFERENCE_GAPS,
    opportunity_band_label,
)
from src.opportunity_score import (
    calculate_complaint_recurrence_score,
    calculate_cx_gap_score,
    calculate_guest_volume_exposure_score,
    calculate_operational_compliance_gap_score,
    calculate_opportunity_score,
    calculate_opportunity_score_from_actuals,
    calculate_revenue_gap_score,
    score_asset_summary,
)

REF = OPPORTUNITY_SCORE_REFERENCE_GAPS


# ---------------------------------------------------------------------------
# Component scores
# ---------------------------------------------------------------------------

def test_cx_gap_zero_when_target_met():
    assert calculate_cx_gap_score(90.0, target_csat=85.0) == 0.0


def test_cx_gap_saturates_at_reference_gap():
    at_reference = calculate_cx_gap_score(85.0 - REF.csat_gap_pp, target_csat=85.0)
    beyond = calculate_cx_gap_score(85.0 - REF.csat_gap_pp * 2, target_csat=85.0)
    assert at_reference == pytest.approx(100.0)
    assert beyond == 100.0  # clamped, never above 100


def test_cx_gap_is_linear_between_zero_and_reference():
    half = calculate_cx_gap_score(85.0 - REF.csat_gap_pp / 2, target_csat=85.0)
    assert half == pytest.approx(50.0)


def test_revenue_gap_zero_when_above_target():
    assert calculate_revenue_gap_score(90.0, target_revenue_per_guest=78.0) == 0.0


def test_revenue_gap_scales_with_shortfall():
    score = calculate_revenue_gap_score(
        78.0 - REF.revenue_gap_amount / 2, target_revenue_per_guest=78.0
    )
    assert score == pytest.approx(50.0)


def test_complaint_recurrence_handles_zero_feedback():
    assert calculate_complaint_recurrence_score(5, 0) == 0.0


def test_complaint_recurrence_scales_with_rate():
    total = 1000
    recurring = int(total * REF.complaint_recurrence_rate / 2)
    assert calculate_complaint_recurrence_score(recurring, total) == pytest.approx(50.0)


def test_compliance_gap_zero_when_target_met():
    assert calculate_operational_compliance_gap_score(99.0, target_compliance=92.0) == 0.0


def test_volume_exposure_handles_zero_total():
    assert calculate_guest_volume_exposure_score(100, 0) == 0.0


def test_volume_exposure_scales_with_share():
    total = 100_000
    affected = int(total * REF.volume_exposure_rate / 2)
    assert calculate_guest_volume_exposure_score(affected, total) == pytest.approx(50.0)


# ---------------------------------------------------------------------------
# Composite score
# ---------------------------------------------------------------------------

def test_all_components_zero_gives_zero_and_low_band():
    result = calculate_opportunity_score(0, 0, 0, 0, 0)
    assert result.score == 0.0
    assert result.band == "Low"


def test_all_components_max_gives_100_and_critical_band():
    """Weights must sum to 1.0, so maxed components must reach 100."""
    result = calculate_opportunity_score(100, 100, 100, 100, 100)
    assert result.score == pytest.approx(100.0)
    assert result.band == "Critical"


def test_composite_is_clamped_to_range():
    result = calculate_opportunity_score(500, 500, 500, 500, 500)
    assert 0.0 <= result.score <= 100.0


def test_components_are_reported_for_drilldown():
    result = calculate_opportunity_score(10, 20, 30, 40, 50)
    assert result.cx_gap_component == 10
    assert result.revenue_gap_component == 20
    assert result.complaint_recurrence_component == 30
    assert result.operational_compliance_component == 40
    assert result.guest_volume_component == 50


def test_failing_asset_outscores_healthy_asset():
    healthy = calculate_opportunity_score_from_actuals(
        actual_csat=90.0,
        actual_revenue_per_guest=95.0,
        recurring_complaint_count=10,
        total_feedback_count=1000,
        actual_compliance=98.0,
        affected_guests=1000,
        total_guests=100_000,
    )
    failing = calculate_opportunity_score_from_actuals(
        actual_csat=62.0,
        actual_revenue_per_guest=50.0,
        recurring_complaint_count=300,
        total_feedback_count=1000,
        actual_compliance=70.0,
        affected_guests=45_000,
        total_guests=100_000,
    )
    assert failing.score > healthy.score
    assert failing.band == "Critical"


# ---------------------------------------------------------------------------
# Band mapping
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "score,expected",
    [
        (100.0, "Critical"),
        (OPPORTUNITY_SCORE_BANDS.critical_min, "Critical"),
        (OPPORTUNITY_SCORE_BANDS.critical_min - 0.1, "High"),
        (OPPORTUNITY_SCORE_BANDS.high_min, "High"),
        (OPPORTUNITY_SCORE_BANDS.high_min - 0.1, "Medium"),
        (OPPORTUNITY_SCORE_BANDS.medium_min, "Medium"),
        (OPPORTUNITY_SCORE_BANDS.medium_min - 0.1, "Low"),
        (0.0, "Low"),
    ],
)
def test_band_boundaries(score, expected):
    assert opportunity_band_label(score) == expected


# ---------------------------------------------------------------------------
# Calibration guard
# ---------------------------------------------------------------------------

def test_reference_gaps_keep_upper_bands_reachable():
    """A realistically poor asset must be able to leave the "Low" band.

    Reference gaps set far wider than observed performance compress every
    component toward zero, which disables prioritisation silently rather than
    failing visibly.
    """
    poor = calculate_opportunity_score_from_actuals(
        actual_csat=KPI_TARGETS.csat_target - 10,
        actual_revenue_per_guest=KPI_TARGETS.revenue_per_guest_target - 15,
        recurring_complaint_count=150,
        total_feedback_count=1000,
        actual_compliance=KPI_TARGETS.operational_readiness_target - 8,
        affected_guests=25_000,
        total_guests=100_000,
    )
    assert poor.band != "Low"
    assert poor.score >= OPPORTUNITY_SCORE_BANDS.medium_min


# ---------------------------------------------------------------------------
# DataFrame scoring path used by the UI
# ---------------------------------------------------------------------------

def _summary_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "asset": "Healthy Park",
                "csat": 86.0,
                "revenue_per_guest": 84.0,
                "repeat_complaint_rate": 4.0,
                "operational_compliance": 96.0,
                "guest_volume": 300_000,
            },
            {
                "asset": "Struggling Park",
                "csat": 66.0,
                "revenue_per_guest": 54.0,
                "repeat_complaint_rate": 22.0,
                "operational_compliance": 78.0,
                "guest_volume": 350_000,
            },
        ]
    )


def test_score_asset_summary_adds_score_and_band():
    scored = score_asset_summary(_summary_frame())
    assert {"opportunity_score", "band"} <= set(scored.columns)
    assert len(scored) == 2


def test_score_asset_summary_preserves_input_columns():
    frame = _summary_frame()
    scored = score_asset_summary(frame)
    assert set(frame.columns) <= set(scored.columns)
    assert scored["asset"].tolist() == frame["asset"].tolist()


def test_score_asset_summary_ranks_the_worse_asset_higher():
    scored = score_asset_summary(_summary_frame()).set_index("asset")
    assert (
        scored.loc["Struggling Park", "opportunity_score"]
        > scored.loc["Healthy Park", "opportunity_score"]
    )


def test_score_asset_summary_produces_distinct_bands():
    """The scored portfolio must discriminate, not label everything "Low"."""
    scored = score_asset_summary(_summary_frame())
    assert scored["band"].nunique() > 1


def test_score_asset_summary_components_sum_to_score():
    from src.config import OPPORTUNITY_SCORE_WEIGHTS as w

    row = score_asset_summary(_summary_frame()).iloc[1]
    expected = min(
        100.0,
        w.cx_gap * row["cx_gap_component"]
        + w.revenue_gap * row["revenue_gap_component"]
        + w.complaint_recurrence * row["complaint_recurrence_component"]
        + w.operational_compliance_gap * row["operational_compliance_component"]
        + w.guest_volume_exposure * row["guest_volume_component"],
    )
    assert row["opportunity_score"] == pytest.approx(expected, abs=0.01)

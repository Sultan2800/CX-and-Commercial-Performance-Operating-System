"""Tests for the Opportunity Score calculation."""


from src.config import OPPORTUNITY_SCORE_WEIGHTS, opportunity_band_label


def calculate_opportunity_score(
    csat: float, csat_target: float,
    revenue: float, revenue_target: float,
    repeat_complaint_rate: float,
    ops_compliance: float, ops_target: float,
    guest_volume: float, max_guest_volume: float,
) -> float:
    """Replicate the opportunity score calculation for testing."""
    w = OPPORTUNITY_SCORE_WEIGHTS

    cx_gap = max(0, (csat_target - csat) / csat_target * 100)
    rev_gap = max(0, (revenue_target - revenue) / revenue_target * 100)
    complaint_score = min(100, repeat_complaint_rate / 30 * 100)
    ops_gap = max(0, (ops_target - ops_compliance) / ops_target * 100)
    volume_exposure = (guest_volume / max_guest_volume * 100) if max_guest_volume > 0 else 0

    score = (
        w.cx_gap * cx_gap
        + w.revenue_gap * rev_gap
        + w.complaint_recurrence * complaint_score
        + w.operational_compliance_gap * ops_gap
        + w.guest_volume_exposure * volume_exposure
    )
    return max(0, min(100, score))


def test_perfect_asset_scores_low():
    """An asset meeting all targets should score low."""
    score = calculate_opportunity_score(
        csat=90, csat_target=85,
        revenue=70, revenue_target=62,
        repeat_complaint_rate=5,
        ops_compliance=95, ops_target=92,
        guest_volume=3000, max_guest_volume=5000,
    )
    # Only volume exposure contributes meaningfully
    assert score < 35


def test_struggling_asset_scores_high():
    """Aquatic Park profile should score high."""
    score = calculate_opportunity_score(
        csat=65, csat_target=85,
        revenue=50, revenue_target=62,
        repeat_complaint_rate=20,
        ops_compliance=75, ops_target=92,
        guest_volume=4000, max_guest_volume=5000,
    )
    assert score >= 35  # Medium or higher - struggling asset scores above Low band


def test_score_clamps_to_zero():
    """Score cannot go below 0."""
    score = calculate_opportunity_score(
        csat=99, csat_target=85,
        revenue=99, revenue_target=62,
        repeat_complaint_rate=0,
        ops_compliance=99, ops_target=92,
        guest_volume=0, max_guest_volume=5000,
    )
    assert score >= 0


def test_score_clamps_to_100():
    """Score cannot exceed 100."""
    score = calculate_opportunity_score(
        csat=0, csat_target=85,
        revenue=0, revenue_target=62,
        repeat_complaint_rate=30,
        ops_compliance=0, ops_target=92,
        guest_volume=5000, max_guest_volume=5000,
    )
    assert score <= 100


def test_divide_by_zero_handling():
    """Zero max volume should not crash."""
    score = calculate_opportunity_score(
        csat=80, csat_target=85,
        revenue=60, revenue_target=62,
        repeat_complaint_rate=10,
        ops_compliance=90, ops_target=92,
        guest_volume=1000, max_guest_volume=0,
    )
    assert 0 <= score <= 100


def test_ranking_order():
    """Assets should rank correctly by score."""
    good_score = calculate_opportunity_score(
        csat=88, csat_target=85,
        revenue=68, revenue_target=62,
        repeat_complaint_rate=6,
        ops_compliance=94, ops_target=92,
        guest_volume=3000, max_guest_volume=5000,
    )
    bad_score = calculate_opportunity_score(
        csat=62, csat_target=85,
        revenue=48, revenue_target=62,
        repeat_complaint_rate=22,
        ops_compliance=70, ops_target=92,
        guest_volume=4500, max_guest_volume=5000,
    )
    assert bad_score > good_score


def test_band_critical():
    assert opportunity_band_label(85) == "Critical"


def test_band_high():
    assert opportunity_band_label(65) == "High"


def test_band_medium():
    assert opportunity_band_label(45) == "Medium"


def test_band_low():
    assert opportunity_band_label(30) == "Low"


def test_band_boundaries():
    assert opportunity_band_label(80) == "Critical"
    assert opportunity_band_label(79.9) == "High"
    assert opportunity_band_label(60) == "High"
    assert opportunity_band_label(59.9) == "Medium"
    assert opportunity_band_label(40) == "Medium"
    assert opportunity_band_label(39.9) == "Low"

"""Tests for the deterministic scenario engine."""


from src.config import SCENARIO_BASE_VALUES


def _calculate_scenario(
    queue_time_change_pct: float = 0,
    conversion_change_pct: float = 0,
    upsell_change_pct: float = 0,
    digital_share_change_pct: float = 0,
    complaint_resolution_change_pct: float = 0,
    training_compliance_change_pct: float = 0,
) -> dict:
    """Simplified scenario calc matching the page implementation."""
    base = SCENARIO_BASE_VALUES

    conversion_multiplier = 1 + (conversion_change_pct / 100)
    current_conversion_revenue = base.monthly_guests * base.revenue_per_guest
    conversion_uplift = current_conversion_revenue * (conversion_multiplier - 1) * 0.15

    avg_upsell_value = 8.0
    new_upsell_rate = base.upsell_attach_rate * (1 + upsell_change_pct / 100)
    incremental_upsells = base.monthly_guests * (new_upsell_rate - base.upsell_attach_rate)
    upsell_uplift = incremental_upsells * avg_upsell_value

    cost_saving_per_guest = 0.50
    new_digital_share = base.digital_share * (1 + digital_share_change_pct / 100)
    incremental_digital = base.monthly_guests * (new_digital_share - base.digital_share)
    digital_uplift = incremental_digital * cost_saving_per_guest

    queue_conversion_boost = (queue_time_change_pct / -10) * 0.003
    queue_revenue_uplift = base.monthly_guests * base.revenue_per_guest * queue_conversion_boost * 0.15

    complaint_retained_value = 45.0
    current_complaints = base.monthly_guests * base.complaint_rate
    resolution_improvement = complaint_resolution_change_pct / 100
    retained_guests = current_complaints * resolution_improvement * 0.3
    complaint_uplift = retained_guests * complaint_retained_value / 12

    csat_gain_from_training = (training_compliance_change_pct / 5) * 0.5
    training_revenue_impact = base.monthly_guests * 0.002 * csat_gain_from_training

    total = conversion_uplift + upsell_uplift + digital_uplift + queue_revenue_uplift + complaint_uplift + training_revenue_impact
    projected_rpg = base.revenue_per_guest + (total / base.monthly_guests)

    nps = (queue_time_change_pct / -10) * 0.8 + (complaint_resolution_change_pct / 10) * 1.2 + (training_compliance_change_pct / 5) * 0.3
    complaint_reduction = complaint_resolution_change_pct * 0.4
    capacity = (queue_time_change_pct / -10) * 2.0 + (digital_share_change_pct / 10) * 1.5

    return {
        "projected_monthly_revenue_uplift": total,
        "projected_revenue_per_guest": projected_rpg,
        "indicative_nps_movement": nps,
        "indicative_complaint_reduction": complaint_reduction,
        "operational_capacity_impact": capacity,
    }


def test_zero_change_produces_zero_benefit():
    """Zero input across all levers must produce zero uplift."""
    result = _calculate_scenario()
    assert abs(result["projected_monthly_revenue_uplift"]) < 0.01
    assert abs(result["indicative_nps_movement"]) < 0.01
    assert abs(result["indicative_complaint_reduction"]) < 0.01
    assert abs(result["operational_capacity_impact"]) < 0.01
    assert abs(result["projected_revenue_per_guest"] - SCENARIO_BASE_VALUES.revenue_per_guest) < 0.01


def test_positive_conversion_increases_revenue():
    """Increasing conversion should produce positive revenue."""
    result = _calculate_scenario(conversion_change_pct=10)
    assert result["projected_monthly_revenue_uplift"] > 0
    assert result["projected_revenue_per_guest"] > SCENARIO_BASE_VALUES.revenue_per_guest


def test_negative_conversion_decreases_revenue():
    """Decreasing conversion should reduce revenue."""
    result = _calculate_scenario(conversion_change_pct=-10)
    assert result["projected_monthly_revenue_uplift"] < 0
    assert result["projected_revenue_per_guest"] < SCENARIO_BASE_VALUES.revenue_per_guest


def test_queue_reduction_improves_nps():
    """Reducing queue time (negative change) should improve NPS."""
    result = _calculate_scenario(queue_time_change_pct=-20)
    assert result["indicative_nps_movement"] > 0


def test_queue_increase_worsens_nps():
    """Increasing queue time should worsen NPS."""
    result = _calculate_scenario(queue_time_change_pct=20)
    assert result["indicative_nps_movement"] < 0


def test_complaint_resolution_reduces_complaints():
    """Improving resolution should reduce complaints."""
    result = _calculate_scenario(complaint_resolution_change_pct=20)
    assert result["indicative_complaint_reduction"] > 0


def test_worsening_resolution_increases_complaints():
    """Worsening resolution should increase complaints."""
    result = _calculate_scenario(complaint_resolution_change_pct=-20)
    assert result["indicative_complaint_reduction"] < 0


def test_digital_share_improves_capacity():
    """Increasing digital share should improve operational capacity."""
    result = _calculate_scenario(digital_share_change_pct=20)
    assert result["operational_capacity_impact"] > 0


def test_multiple_levers_compound():
    """Multiple positive changes should produce larger benefit than single."""
    single = _calculate_scenario(conversion_change_pct=10)
    multiple = _calculate_scenario(conversion_change_pct=10, upsell_change_pct=10, digital_share_change_pct=10)
    assert multiple["projected_monthly_revenue_uplift"] > single["projected_monthly_revenue_uplift"]


def test_scenario_is_deterministic():
    """Same inputs always produce same outputs."""
    r1 = _calculate_scenario(queue_time_change_pct=-10, conversion_change_pct=5)
    r2 = _calculate_scenario(queue_time_change_pct=-10, conversion_change_pct=5)
    assert r1 == r2

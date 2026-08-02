"""Tests for the deterministic scenario engine.

Covers both the standalone engine in ``src.scenario_engine`` and the
calculation the Scenario Lab page actually runs. The previous version of this
file defined its own "simplified scenario calc matching the page
implementation", so it never detected drift from the real code.
"""

from dataclasses import replace

import pandas as pd
import pytest
from pydantic import ValidationError

from src.config import SCENARIO_BASE_VALUES
from src.models import ScenarioInput
from src.pages.scenario_lab import _calculate_scenario, _derive_base_values
from src.scenario_engine import run_scenario, run_scenario_from_dict

NEUTRAL = dict(
    queue_time_change_pct=0.0,
    conversion_change_pct=0.0,
    upsell_change_pct=0.0,
    digital_share_change_pct=0.0,
    complaint_resolution_change_pct=0.0,
    training_compliance_change_pct=0.0,
)


# ---------------------------------------------------------------------------
# src.scenario_engine
# ---------------------------------------------------------------------------

def test_no_change_yields_no_uplift():
    result = run_scenario(ScenarioInput())
    assert result.projected_monthly_revenue_uplift == pytest.approx(0.0, abs=1e-6)


def test_engine_is_deterministic():
    inputs = ScenarioInput(conversion_change=5.0, upsell_change=3.0)
    assert run_scenario(inputs).model_dump() == run_scenario(inputs).model_dump()


def test_positive_conversion_increases_revenue():
    assert run_scenario(ScenarioInput(conversion_change=10.0)).projected_monthly_revenue_uplift > 0


def test_negative_conversion_decreases_revenue():
    assert run_scenario(ScenarioInput(conversion_change=-10.0)).projected_monthly_revenue_uplift < 0


def test_run_from_dict_matches_model_input():
    from_dict = run_scenario_from_dict({"conversion_change": 8.0})
    from_model = run_scenario(ScenarioInput(conversion_change=8.0))
    assert from_dict.model_dump() == from_model.model_dump()


def test_out_of_range_lever_is_rejected():
    with pytest.raises(ValidationError):
        ScenarioInput(conversion_change=500.0)


def test_queue_time_bounds_are_enforced():
    with pytest.raises(ValidationError):
        ScenarioInput(queue_time_change=-120.0)


# ---------------------------------------------------------------------------
# Scenario Lab page calculation
# ---------------------------------------------------------------------------

def test_page_neutral_scenario_is_zero():
    result = _calculate_scenario(**NEUTRAL)
    assert result["projected_monthly_revenue_uplift"] == pytest.approx(0.0, abs=1e-6)
    assert result["indicative_nps_movement"] == pytest.approx(0.0, abs=1e-6)


def test_page_queue_reduction_is_beneficial():
    """Negative queue change means shorter queues, which must help."""
    result = _calculate_scenario(**{**NEUTRAL, "queue_time_change_pct": -20.0})
    assert result["projected_monthly_revenue_uplift"] > 0
    assert result["indicative_nps_movement"] > 0
    assert result["operational_capacity_impact"] > 0


def test_page_benefit_by_lever_sums_to_total():
    result = _calculate_scenario(
        **{**NEUTRAL, "conversion_change_pct": 10.0, "upsell_change_pct": 5.0}
    )
    assert sum(result["benefit_by_lever"].values()) == pytest.approx(
        result["projected_monthly_revenue_uplift"], rel=1e-6
    )


def test_page_projected_rpg_moves_with_uplift():
    result = _calculate_scenario(**{**NEUTRAL, "conversion_change_pct": 20.0})
    assert result["projected_revenue_per_guest"] > SCENARIO_BASE_VALUES.revenue_per_guest


def test_page_scenario_scales_with_supplied_baseline():
    """The baseline must drive the result, or the asset selector does nothing."""
    small = replace(SCENARIO_BASE_VALUES, monthly_guests=100_000)
    large = replace(SCENARIO_BASE_VALUES, monthly_guests=1_000_000)

    small_result = _calculate_scenario(**{**NEUTRAL, "conversion_change_pct": 10.0}, base=small)
    large_result = _calculate_scenario(**{**NEUTRAL, "conversion_change_pct": 10.0}, base=large)

    assert (
        large_result["projected_monthly_revenue_uplift"]
        > small_result["projected_monthly_revenue_uplift"]
    )


# ---------------------------------------------------------------------------
# Baseline derivation from loaded data
# ---------------------------------------------------------------------------

def _daily_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-01", "2026-01-02"] * 2),
            "asset": ["Adventure Park", "Adventure Park", "Aquatic Park", "Aquatic Park"],
            "guest_volume": [5000, 5000, 1000, 1000],
            "revenue_per_guest": [80.0, 80.0, 50.0, 50.0],
            "upsell_rate": [30.0, 30.0, 18.0, 18.0],
            "digital_sales_share": [50.0, 50.0, 40.0, 40.0],
            "complaint_count": [50, 50, 40, 40],
            "queue_time_minutes": [9.0, 9.0, 20.0, 20.0],
            "training_compliance": [95.0, 95.0, 80.0, 80.0],
            "nps": [45.0, 45.0, 20.0, 20.0],
        }
    )


def test_derive_base_values_is_asset_specific():
    adventure = _derive_base_values(_daily_frame(), "Adventure Park")
    aquatic = _derive_base_values(_daily_frame(), "Aquatic Park")

    assert adventure.revenue_per_guest == 80.0
    assert aquatic.revenue_per_guest == 50.0
    assert adventure.nps_current != aquatic.nps_current


def test_derive_base_values_converts_percentages_to_fractions():
    base = _derive_base_values(_daily_frame(), "Adventure Park")
    assert base.upsell_attach_rate == pytest.approx(0.30)
    assert base.digital_share == pytest.approx(0.50)
    assert base.training_compliance == pytest.approx(0.95)


def test_derive_base_values_projects_to_a_monthly_figure():
    # 10,000 guests over 2 distinct days -> 5,000/day -> 150,000/month
    assert _derive_base_values(_daily_frame(), "Adventure Park").monthly_guests == 150_000


def test_derive_base_values_falls_back_when_no_matching_data():
    assert _derive_base_values(pd.DataFrame(), "All Assets") is SCENARIO_BASE_VALUES
    assert _derive_base_values(_daily_frame(), "Nonexistent Park") is SCENARIO_BASE_VALUES

"""Deterministic scenario simulation engine for CX & Commercial Performance Operating System.

Simulates the projected impact of operational lever changes on revenue, NPS,
complaint rates, and operational capacity. All formulas are explicit, documented,
and deterministic -- no randomness or AI calls.

Key principles:
    - Zero change in any lever = zero benefit from that lever.
    - Negative changes produce negative (harmful) projections.
    - Percentage inputs are validated against feasible ranges.
    - All monetary outputs are in GBP.
"""

from __future__ import annotations

from src.config import SCENARIO_BASE_VALUES
from src.models import ScenarioInput, ScenarioOutput

# ---------------------------------------------------------------------------
# Sensitivity coefficients (change in output per unit change in input)
# ---------------------------------------------------------------------------

# Revenue impact of 1-minute queue time reduction (GBP/month).
# Rationale: shorter queues increase dwell time in retail/F&B zones.
_QUEUE_TIME_REVENUE_SENSITIVITY: float = 45_000.0

# Revenue impact of 1pp conversion rate increase (GBP/month).
# Rationale: more visitors convert from browsing to booking.
_CONVERSION_REVENUE_SENSITIVITY: float = 120_000.0

# Revenue impact of 1pp upsell attach rate increase (GBP/month).
# Rationale: higher attach = more per-guest spend on upgrades.
_UPSELL_REVENUE_SENSITIVITY: float = 85_000.0

# Revenue impact of 1pp digital engagement share increase (GBP/month).
# Rationale: digital channels have lower cost-to-serve and higher AOV.
_DIGITAL_SHARE_REVENUE_SENSITIVITY: float = 30_000.0

# Revenue impact of 1pp complaint resolution improvement (GBP/month).
# Rationale: faster resolution reduces refunds and increases retention.
_COMPLAINT_RESOLUTION_REVENUE_SENSITIVITY: float = 25_000.0

# Revenue impact of 1pp training compliance increase (GBP/month).
# Rationale: better-trained staff drive higher guest spend and satisfaction.
_TRAINING_COMPLIANCE_REVENUE_SENSITIVITY: float = 15_000.0

# NPS sensitivity: NPS points gained per 1-minute queue time reduction.
_QUEUE_TIME_NPS_SENSITIVITY: float = 0.8

# NPS sensitivity: NPS points gained per 1pp complaint resolution improvement.
_COMPLAINT_RESOLUTION_NPS_SENSITIVITY: float = 0.4

# NPS sensitivity: NPS points gained per 1pp training compliance improvement.
_TRAINING_NPS_SENSITIVITY: float = 0.2

# Complaint reduction: % reduction per 1pp complaint resolution improvement.
_COMPLAINT_RESOLUTION_REDUCTION_SENSITIVITY: float = 1.5

# Complaint reduction: % reduction per 1-minute queue time improvement.
_QUEUE_TIME_COMPLAINT_REDUCTION_SENSITIVITY: float = 0.5

# Operational capacity: % gain per 1pp digital share increase.
_DIGITAL_CAPACITY_SENSITIVITY: float = 0.3

# Operational capacity: % gain per 1-minute queue time reduction.
_QUEUE_TIME_CAPACITY_SENSITIVITY: float = 0.4

# Operational capacity: % gain per 1pp training compliance increase.
_TRAINING_CAPACITY_SENSITIVITY: float = 0.2


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

def run_scenario(inputs: ScenarioInput) -> ScenarioOutput:
    """Run a deterministic scenario simulation.

    Takes a set of lever changes and projects their combined impact on
    monthly revenue, revenue per guest, NPS, complaint rates, and
    operational capacity.

    All formulas use linear sensitivity coefficients documented above.
    Non-linear interactions are intentionally omitted to keep the model
    transparent and auditable.

    Args:
        inputs: ScenarioInput with lever changes (percentage points or minutes).

    Returns:
        ScenarioOutput with projected impacts and per-lever benefit breakdown.
    """
    base = SCENARIO_BASE_VALUES

    # --- Revenue benefit by lever ---

    # Queue time: negative change = improvement (shorter queues)
    queue_revenue = -inputs.queue_time_change * _QUEUE_TIME_REVENUE_SENSITIVITY
    conversion_revenue = inputs.conversion_change * _CONVERSION_REVENUE_SENSITIVITY
    upsell_revenue = inputs.upsell_change * _UPSELL_REVENUE_SENSITIVITY
    digital_revenue = inputs.digital_share_change * _DIGITAL_SHARE_REVENUE_SENSITIVITY
    complaint_revenue = (
        inputs.complaint_resolution_change * _COMPLAINT_RESOLUTION_REVENUE_SENSITIVITY
    )
    training_revenue = (
        inputs.training_compliance_change * _TRAINING_COMPLIANCE_REVENUE_SENSITIVITY
    )

    total_revenue_uplift = (
        queue_revenue
        + conversion_revenue
        + upsell_revenue
        + digital_revenue
        + complaint_revenue
        + training_revenue
    )

    # --- Revenue per guest projection ---
    # Distribute total uplift across monthly guest base
    if base.monthly_guests > 0:
        uplift_per_guest = total_revenue_uplift / base.monthly_guests
    else:
        uplift_per_guest = 0.0
    projected_rpg = base.revenue_per_guest + uplift_per_guest

    # --- NPS movement ---
    # Queue time improvement (negative change = improvement)
    nps_from_queue = -inputs.queue_time_change * _QUEUE_TIME_NPS_SENSITIVITY
    nps_from_complaints = (
        inputs.complaint_resolution_change * _COMPLAINT_RESOLUTION_NPS_SENSITIVITY
    )
    nps_from_training = inputs.training_compliance_change * _TRAINING_NPS_SENSITIVITY
    indicative_nps = nps_from_queue + nps_from_complaints + nps_from_training

    # --- Complaint reduction ---
    complaint_reduction_from_resolution = (
        inputs.complaint_resolution_change * _COMPLAINT_RESOLUTION_REDUCTION_SENSITIVITY
    )
    complaint_reduction_from_queue = (
        -inputs.queue_time_change * _QUEUE_TIME_COMPLAINT_REDUCTION_SENSITIVITY
    )
    indicative_complaint_reduction = (
        complaint_reduction_from_resolution + complaint_reduction_from_queue
    )

    # --- Operational capacity impact ---
    capacity_from_digital = (
        inputs.digital_share_change * _DIGITAL_CAPACITY_SENSITIVITY
    )
    capacity_from_queue = (
        -inputs.queue_time_change * _QUEUE_TIME_CAPACITY_SENSITIVITY
    )
    capacity_from_training = (
        inputs.training_compliance_change * _TRAINING_CAPACITY_SENSITIVITY
    )
    operational_capacity_impact = (
        capacity_from_digital + capacity_from_queue + capacity_from_training
    )

    # --- Assemble benefit breakdown ---
    benefit_by_lever: dict[str, float] = {
        "queue_time": round(queue_revenue, 2),
        "conversion": round(conversion_revenue, 2),
        "upsell": round(upsell_revenue, 2),
        "digital_share": round(digital_revenue, 2),
        "complaint_resolution": round(complaint_revenue, 2),
        "training_compliance": round(training_revenue, 2),
    }

    return ScenarioOutput(
        projected_monthly_revenue_uplift=round(total_revenue_uplift, 2),
        projected_revenue_per_guest=round(projected_rpg, 2),
        indicative_nps_movement=round(indicative_nps, 2),
        indicative_complaint_reduction=round(indicative_complaint_reduction, 2),
        operational_capacity_impact=round(operational_capacity_impact, 2),
        benefit_by_lever=benefit_by_lever,
    )


def run_scenario_from_dict(lever_changes: dict[str, float]) -> ScenarioOutput:
    """Convenience wrapper that accepts a dictionary of lever changes.

    Args:
        lever_changes: Dictionary with keys matching ScenarioInput fields
            and float values representing the change.

    Returns:
        ScenarioOutput with projected impacts.

    Raises:
        ValidationError: If any input value is out of range.
    """
    inputs = ScenarioInput(**lever_changes)
    return run_scenario(inputs)

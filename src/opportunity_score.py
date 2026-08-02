"""Opportunity Score calculation for CX & Commercial Performance Operating System.

The Opportunity Score is a composite metric (0-100) that ranks issues by their
potential business impact. It combines five normalised component scores using
configurable weights.

Formula
-------
    OpportunityScore = clamp(0, 100,
        w_cx * cx_gap_score
      + w_rev * revenue_gap_score
      + w_complaint * complaint_recurrence_score
      + w_ops * operational_compliance_gap_score
      + w_volume * guest_volume_exposure_score
    )

Each component is normalised to 0-100 before weighting. The final weighted sum
is clamped to [0, 100] and mapped to a priority band (Critical / High / Medium / Low).

Component definitions:
    cx_gap_score: How far CX metrics fall below target (larger gap = higher score).
    revenue_gap_score: Revenue shortfall relative to target.
    complaint_recurrence_score: Frequency of repeated complaint themes.
    operational_compliance_gap_score: Gap in operational readiness/training.
    guest_volume_exposure_score: How many guests are exposed to the issue.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.config import (
    KPI_TARGETS,
    OPPORTUNITY_SCORE_REFERENCE_GAPS,
    OPPORTUNITY_SCORE_WEIGHTS,
    SCENARIO_BASE_VALUES,
    opportunity_band_label,
)

_REF = OPPORTUNITY_SCORE_REFERENCE_GAPS

# ---------------------------------------------------------------------------
# Component score calculators
# ---------------------------------------------------------------------------

def _normalise(value: float, min_val: float, max_val: float) -> float:
    """Normalise a value to 0-100 given expected min and max.

    Handles divide-by-zero by returning 0.0 when min == max.
    Clamps output to [0, 100].
    """
    if max_val == min_val:
        return 0.0
    normalised = (value - min_val) / (max_val - min_val) * 100.0
    return max(0.0, min(100.0, normalised))


def calculate_cx_gap_score(
    actual_csat: float,
    target_csat: float | None = None,
) -> float:
    """Calculate the CX gap component score.

    Measures how far below target CSAT the actual value sits.
    A larger gap yields a higher score (more opportunity).

    Args:
        actual_csat: Current CSAT percentage (0-100).
        target_csat: Target CSAT percentage. Defaults to config value.

    Returns:
        Normalised score 0-100.
    """
    if target_csat is None:
        target_csat = KPI_TARGETS.csat_target

    gap = max(0.0, target_csat - actual_csat)
    return _normalise(gap, 0.0, _REF.csat_gap_pp)


def calculate_revenue_gap_score(
    actual_revenue_per_guest: float,
    target_revenue_per_guest: float | None = None,
) -> float:
    """Calculate the revenue gap component score.

    Measures shortfall in revenue per guest relative to target.

    Args:
        actual_revenue_per_guest: Current revenue per guest (SAR).
        target_revenue_per_guest: Target revenue per guest. Defaults to config.

    Returns:
        Normalised score 0-100.
    """
    if target_revenue_per_guest is None:
        target_revenue_per_guest = KPI_TARGETS.revenue_per_guest_target

    gap = max(0.0, target_revenue_per_guest - actual_revenue_per_guest)
    return _normalise(gap, 0.0, _REF.revenue_gap_amount)


def calculate_complaint_recurrence_score(
    recurring_complaint_count: int,
    total_feedback_count: int,
) -> float:
    """Calculate the complaint recurrence component score.

    Measures the proportion of feedback that represents recurring complaints.

    Args:
        recurring_complaint_count: Number of complaints on recurring themes.
        total_feedback_count: Total feedback items in the period.

    Returns:
        Normalised score 0-100.
    """
    if total_feedback_count <= 0:
        return 0.0

    recurrence_rate = recurring_complaint_count / total_feedback_count
    return _normalise(recurrence_rate, 0.0, _REF.complaint_recurrence_rate)


def calculate_operational_compliance_gap_score(
    actual_compliance: float,
    target_compliance: float | None = None,
) -> float:
    """Calculate the operational compliance gap component score.

    Measures shortfall in training/operational compliance percentage.

    Args:
        actual_compliance: Current compliance percentage (0-100).
        target_compliance: Target compliance percentage. Defaults to config.

    Returns:
        Normalised score 0-100.
    """
    if target_compliance is None:
        target_compliance = KPI_TARGETS.training_compliance_target

    gap = max(0.0, target_compliance - actual_compliance)
    return _normalise(gap, 0.0, _REF.compliance_gap_pp)


def calculate_guest_volume_exposure_score(
    affected_guests: int,
    total_guests: int | None = None,
) -> float:
    """Calculate the guest volume exposure component score.

    Measures what proportion of total guest volume is exposed to the issue.

    Args:
        affected_guests: Number of guests impacted.
        total_guests: Total guests in the period. Defaults to config monthly value.

    Returns:
        Normalised score 0-100.
    """
    if total_guests is None:
        total_guests = SCENARIO_BASE_VALUES.monthly_guests

    if total_guests <= 0:
        return 0.0

    exposure_rate = affected_guests / total_guests
    return _normalise(exposure_rate, 0.0, _REF.volume_exposure_rate)


# ---------------------------------------------------------------------------
# Composite score
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class OpportunityScoreResult:
    """Result of an Opportunity Score calculation."""

    score: float
    band: str
    cx_gap_component: float
    revenue_gap_component: float
    complaint_recurrence_component: float
    operational_compliance_component: float
    guest_volume_component: float


def calculate_opportunity_score(
    cx_gap_score: float,
    revenue_gap_score: float,
    complaint_recurrence_score: float,
    operational_compliance_gap_score: float,
    guest_volume_exposure_score: float,
) -> OpportunityScoreResult:
    """Calculate the composite Opportunity Score from pre-computed component scores.

    Applies configured weights, sums, and clamps to [0, 100].

    Args:
        cx_gap_score: Normalised CX gap score (0-100).
        revenue_gap_score: Normalised revenue gap score (0-100).
        complaint_recurrence_score: Normalised complaint recurrence score (0-100).
        operational_compliance_gap_score: Normalised ops compliance gap score (0-100).
        guest_volume_exposure_score: Normalised guest volume exposure score (0-100).

    Returns:
        OpportunityScoreResult with final score, band label, and component breakdown.
    """
    weights = OPPORTUNITY_SCORE_WEIGHTS

    raw_score = (
        weights.cx_gap * cx_gap_score
        + weights.revenue_gap * revenue_gap_score
        + weights.complaint_recurrence * complaint_recurrence_score
        + weights.operational_compliance_gap * operational_compliance_gap_score
        + weights.guest_volume_exposure * guest_volume_exposure_score
    )

    clamped = max(0.0, min(100.0, raw_score))
    band = opportunity_band_label(clamped)

    return OpportunityScoreResult(
        score=round(clamped, 2),
        band=band,
        cx_gap_component=round(cx_gap_score, 2),
        revenue_gap_component=round(revenue_gap_score, 2),
        complaint_recurrence_component=round(complaint_recurrence_score, 2),
        operational_compliance_component=round(operational_compliance_gap_score, 2),
        guest_volume_component=round(guest_volume_exposure_score, 2),
    )


def calculate_opportunity_score_from_actuals(
    actual_csat: float,
    actual_revenue_per_guest: float,
    recurring_complaint_count: int,
    total_feedback_count: int,
    actual_compliance: float,
    affected_guests: int,
    total_guests: int | None = None,
) -> OpportunityScoreResult:
    """Calculate Opportunity Score directly from raw actual values.

    Convenience function that computes all component scores internally.

    Args:
        actual_csat: Current CSAT percentage.
        actual_revenue_per_guest: Current revenue per guest (SAR).
        recurring_complaint_count: Count of recurring complaint themes.
        total_feedback_count: Total feedback items in period.
        actual_compliance: Current compliance percentage.
        affected_guests: Number of guests exposed to the issue.
        total_guests: Total guest count (defaults to config).

    Returns:
        OpportunityScoreResult with score, band, and component breakdown.
    """
    cx = calculate_cx_gap_score(actual_csat)
    rev = calculate_revenue_gap_score(actual_revenue_per_guest)
    complaint = calculate_complaint_recurrence_score(
        recurring_complaint_count, total_feedback_count
    )
    ops = calculate_operational_compliance_gap_score(actual_compliance)
    volume = calculate_guest_volume_exposure_score(affected_guests, total_guests)

    return calculate_opportunity_score(cx, rev, complaint, ops, volume)


def score_asset_summary(asset_summary: pd.DataFrame) -> pd.DataFrame:
    """Attach Opportunity Score and band to a per-asset summary frame.

    This is the single scoring path used by the UI. Pages must not reimplement
    the formula inline, or the score shown to an executive stops matching the
    score the methodology page documents.

    Args:
        asset_summary: One row per asset with columns ``asset``, ``csat``,
            ``revenue_per_guest``, ``repeat_complaint_rate`` (percent),
            ``operational_compliance`` and ``guest_volume``.

    Returns:
        A copy with ``opportunity_score`` and ``band`` columns added, plus the
        five component columns for drill-down.
    """
    out = asset_summary.copy()
    total_guests = float(out["guest_volume"].sum())

    rows = []
    for _, row in out.iterrows():
        cx = calculate_cx_gap_score(float(row["csat"]))
        rev = calculate_revenue_gap_score(float(row["revenue_per_guest"]))
        # repeat_complaint_rate is already a recurrence percentage of complaints.
        complaint = _normalise(
            float(row["repeat_complaint_rate"]) / 100.0,
            0.0,
            _REF.complaint_recurrence_rate,
        )
        ops = calculate_operational_compliance_gap_score(
            float(row["operational_compliance"]),
            KPI_TARGETS.operational_readiness_target,
        )
        volume = calculate_guest_volume_exposure_score(
            int(row["guest_volume"]), int(total_guests) if total_guests > 0 else None
        )
        result = calculate_opportunity_score(cx, rev, complaint, ops, volume)
        rows.append(
            {
                "opportunity_score": result.score,
                "band": result.band,
                "cx_gap_component": result.cx_gap_component,
                "revenue_gap_component": result.revenue_gap_component,
                "complaint_recurrence_component": result.complaint_recurrence_component,
                "operational_compliance_component": result.operational_compliance_component,
                "guest_volume_component": result.guest_volume_component,
            }
        )

    return pd.concat([out.reset_index(drop=True), pd.DataFrame(rows)], axis=1)

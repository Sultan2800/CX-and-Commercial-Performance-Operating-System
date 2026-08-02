"""Configuration module for CX & Commercial Performance Operating System.

Reads secrets and environment variables, defines KPI targets, asset names,
channels, journey stages, and Opportunity Score parameters.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Final

import streamlit as st

# ---------------------------------------------------------------------------
# Secrets / environment helpers
# ---------------------------------------------------------------------------

def _read_secret(key: str, default: str | None = None) -> str | None:
    """Read a value from Streamlit secrets first, then os.environ."""
    try:
        return st.secrets[key]
    except (KeyError, FileNotFoundError, AttributeError):
        return os.environ.get(key, default)


def get_openai_api_key() -> str | None:
    """Return the OpenAI API key or None if not configured."""
    return _read_secret("OPENAI_API_KEY")


DEFAULT_OPENAI_MODEL: Final[str] = "gpt-4o-mini"


def get_openai_model() -> str:
    """Return the configured OpenAI model identifier."""
    return _read_secret("OPENAI_MODEL", DEFAULT_OPENAI_MODEL) or DEFAULT_OPENAI_MODEL


def get_enable_live_ai() -> bool:
    """Return whether live AI calls are enabled."""
    raw = _read_secret("ENABLE_LIVE_AI", "false")
    return str(raw).lower() in ("true", "1", "yes")


def get_ai_access_code() -> str | None:
    """Return the AI access code used to gate expensive operations."""
    return _read_secret("AI_ACCESS_CODE")


# ---------------------------------------------------------------------------
# KPI targets
# ---------------------------------------------------------------------------

# Every monetary figure in this system is SAR. Use these helpers everywhere so
# pages cannot drift apart on currency.
CURRENCY_CODE: Final[str] = "SAR"


def format_currency(value: float, decimals: int = 0) -> str:
    """Format a monetary amount with the system currency.

    A three-letter code needs a separating space, unlike a glyph such as £,
    so amounts must go through here rather than being prefixed inline.
    """
    return f"{CURRENCY_CODE} {value:,.{decimals}f}"


@dataclass(frozen=True, slots=True)
class KPITargets:
    """Target values for all tracked KPIs."""

    csat_target: float = 85.0  # percent
    nps_target: float = 45.0
    revenue_per_guest_target: float = 78.0  # SAR
    # B2C conversion in asset_daily_metrics is a checkout-completion rate on a
    # 51-79 scale, not a visit-to-sale rate. The target must sit on that scale.
    conversion_rate_target: float = 70.0  # percent
    upsell_attach_rate_target: float = 28.0  # percent
    digital_engagement_target: float = 55.0  # percent
    complaint_resolution_in_24h_target: float = 90.0  # percent
    repeat_visit_intent_target: float = 70.0  # percent
    queue_time_minutes_target: float = 12.0
    training_compliance_target: float = 95.0  # percent
    operational_readiness_target: float = 92.0  # percent
    footfall_target: int = 18_000  # daily guests


KPI_TARGETS: Final[KPITargets] = KPITargets()


# ---------------------------------------------------------------------------
# Asset names
# ---------------------------------------------------------------------------

ASSET_NAMES: Final[list[str]] = [
    "Adventure Park",
    "Aquatic Park",
    "Sports Arena",
    "Entertainment District",
    "Motorsport Venue",
]


# ---------------------------------------------------------------------------
# Feedback channels
# ---------------------------------------------------------------------------

CHANNELS: Final[list[str]] = [
    "Post-visit survey",
    "Mobile application",
    "Website",
    "Frontline report",
    "Contact center",
    "Social feedback",
]


# ---------------------------------------------------------------------------
# Journey stages
# ---------------------------------------------------------------------------

JOURNEY_STAGES: Final[list[str]] = [
    "Discovery",
    "Ticket search",
    "Checkout",
    "Arrival",
    "Entry",
    "In-asset experience",
    "Food and retail",
    "Upgrade and upsell",
    "Exit",
    "Post-visit support",
]


# ---------------------------------------------------------------------------
# Opportunity Score configuration
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class OpportunityScoreWeights:
    """Weights applied to each component of the Opportunity Score (sum = 1.0)."""

    cx_gap: float = 0.25
    revenue_gap: float = 0.25
    complaint_recurrence: float = 0.20
    operational_compliance_gap: float = 0.15
    guest_volume_exposure: float = 0.15


OPPORTUNITY_SCORE_WEIGHTS: Final[OpportunityScoreWeights] = OpportunityScoreWeights()


@dataclass(frozen=True, slots=True)
class OpportunityScoreReferenceGaps:
    """Gap size that maps a component to a score of 100.

    These denominators must reflect gaps that actually occur in operation.
    Reference gaps that are too wide compress every component toward zero and
    make the Critical/High/Medium bands unreachable, which silently disables
    the whole prioritisation feature.
    """

    csat_gap_pp: float = 15.0  # 15pp below CSAT target is a severe CX failure
    revenue_gap_amount: float = 20.0  # 20/guest below target is a severe shortfall
    complaint_recurrence_rate: float = 0.25  # 25% of feedback recurring
    compliance_gap_pp: float = 15.0  # 15pp below compliance target
    volume_exposure_rate: float = 0.40  # 40% of portfolio guests exposed


OPPORTUNITY_SCORE_REFERENCE_GAPS: Final[OpportunityScoreReferenceGaps] = (
    OpportunityScoreReferenceGaps()
)


@dataclass(frozen=True, slots=True)
class OpportunityScoreBands:
    """Score thresholds that map a numeric score to a priority band label."""

    critical_min: float = 80.0
    high_min: float = 60.0
    medium_min: float = 40.0
    # Below medium_min is considered "Low"


OPPORTUNITY_SCORE_BANDS: Final[OpportunityScoreBands] = OpportunityScoreBands()


def opportunity_band_label(score: float) -> str:
    """Return the priority band label for a given Opportunity Score."""
    if score >= OPPORTUNITY_SCORE_BANDS.critical_min:
        return "Critical"
    if score >= OPPORTUNITY_SCORE_BANDS.high_min:
        return "High"
    if score >= OPPORTUNITY_SCORE_BANDS.medium_min:
        return "Medium"
    return "Low"


# ---------------------------------------------------------------------------
# RAG status thresholds (used by metrics module)
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class RAGThresholds:
    """Thresholds for Red-Amber-Green status relative to target.

    Values expressed as percentage points below target.
    E.g. amber_threshold=5 means 5pp below target triggers amber.
    """

    amber_threshold: float = 5.0
    red_threshold: float = 10.0


RAG_THRESHOLDS: Final[RAGThresholds] = RAGThresholds()


# ---------------------------------------------------------------------------
# Scenario engine base values
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class ScenarioBaseValues:
    """Baseline values used by the deterministic scenario engine."""

    monthly_guests: int = 450_000
    revenue_per_guest: float = 58.0  # SAR current baseline
    upsell_attach_rate: float = 0.22  # 22%
    digital_share: float = 0.48  # 48%
    complaint_rate: float = 0.035  # 3.5% of guests
    avg_queue_minutes: float = 18.0
    training_compliance: float = 0.88  # 88%
    nps_current: float = 38.0


SCENARIO_BASE_VALUES: Final[ScenarioBaseValues] = ScenarioBaseValues()

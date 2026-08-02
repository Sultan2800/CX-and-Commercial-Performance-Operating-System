"""Pydantic models for CX & Commercial Performance Operating System.

Defines data contracts for feedback records, AI classification outputs,
AI findings, action tracking, and scenario simulation.
"""

from __future__ import annotations

import datetime
import enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class Sentiment(str, enum.Enum):
    """Sentiment classification."""

    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    MIXED = "mixed"


class Severity(str, enum.Enum):
    """Issue severity level."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Priority(str, enum.Enum):
    """Action priority level."""

    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class ActionStatus(str, enum.Enum):
    """Lifecycle status of an action."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReviewStatus(str, enum.Enum):
    """Review/approval status of an action."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEFERRED = "deferred"


class CommercialRelevance(str, enum.Enum):
    """How commercially relevant an issue is."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class OperationalRelevance(str, enum.Enum):
    """How operationally relevant an issue is."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


# ---------------------------------------------------------------------------
# Feedback record
# ---------------------------------------------------------------------------

class FeedbackRecord(BaseModel):
    """A single piece of guest feedback."""

    feedback_id: str = Field(..., description="Unique identifier for the feedback item")
    # Qualified as datetime.date: a bare `date` annotation is shadowed by this
    # field's own name once Pydantic resolves the deferred annotation, which
    # made the whole module fail to import.
    date: datetime.date = Field(..., description="Date the feedback was received")
    asset: str = Field(..., description="Asset where the experience occurred")
    channel: str = Field(..., description="Channel through which feedback was submitted")
    rating: int = Field(..., ge=1, le=5, description="Guest rating on a 1-5 scale")
    text: str = Field(..., description="Free-text feedback content")
    journey_stage: str = Field(..., description="Stage of the guest journey")
    sentiment: Sentiment = Field(..., description="Overall sentiment of the feedback")
    theme: str = Field(..., description="Primary theme or topic")


# ---------------------------------------------------------------------------
# AI classification output
# ---------------------------------------------------------------------------

class AIClassification(BaseModel):
    """AI-produced classification of a single feedback item."""

    feedback_id: str = Field(..., description="ID of the classified feedback item")
    theme: str = Field(..., description="Identified theme")
    journey_stage: str = Field(..., description="Identified journey stage")
    sentiment: Sentiment = Field(..., description="Detected sentiment")
    severity: Severity = Field(..., description="Assessed severity")
    commercial_relevance: CommercialRelevance = Field(
        ..., description="Commercial relevance of the issue"
    )
    operational_relevance: OperationalRelevance = Field(
        ..., description="Operational relevance of the issue"
    )
    short_rationale: str = Field(
        ..., max_length=500, description="Brief rationale for the classification"
    )


# ---------------------------------------------------------------------------
# AI finding (aggregated insight)
# ---------------------------------------------------------------------------

class AIFinding(BaseModel):
    """An aggregated finding surfaced by AI analysis across multiple feedback items."""

    title: str = Field(..., description="Concise title of the finding")
    affected_asset: str = Field(..., description="Primary asset affected")
    theme: str = Field(..., description="Theme this finding relates to")
    journey_stage: str = Field(..., description="Journey stage where the issue manifests")
    severity: Severity = Field(..., description="Overall severity")
    priority: Priority = Field(..., description="Recommended priority")
    root_cause_hypothesis: str = Field(
        ..., description="Hypothesised root cause"
    )
    customer_impact: str = Field(
        ..., description="Description of impact on guests"
    )
    commercial_impact: str = Field(
        ..., description="Description of commercial/revenue impact"
    )
    recommended_action: str = Field(
        ..., description="Suggested remediation action"
    )
    suggested_owner: str = Field(
        ..., description="Suggested team or role to own the action"
    )
    evidence_ids: list[str] = Field(
        default_factory=list, description="Feedback IDs supporting this finding"
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="AI confidence score (0-1)"
    )
    limitations: str = Field(
        default="", description="Known limitations or caveats of this finding"
    )


# ---------------------------------------------------------------------------
# AI analysis response (wraps classifications + findings)
# ---------------------------------------------------------------------------

class AIAnalysisResponse(BaseModel):
    """Complete AI analysis output combining classifications and findings."""

    classifications: list[AIClassification] = Field(
        default_factory=list, description="Per-feedback classifications"
    )
    findings: list[AIFinding] = Field(
        default_factory=list, description="Aggregated findings"
    )


# ---------------------------------------------------------------------------
# Action model (action tracking)
# ---------------------------------------------------------------------------

class Action(BaseModel):
    """An action item created in response to a finding or insight."""

    action_id: str = Field(..., description="Unique action identifier")
    issue: str = Field(..., description="Description of the issue being addressed")
    asset: str = Field(..., description="Asset this action relates to")
    source_finding: str = Field(
        ..., description="Title or ID of the finding that triggered this action"
    )
    owner: str = Field(..., description="Person or team responsible")
    priority: Priority = Field(..., description="Action priority")
    status: ActionStatus = Field(
        default=ActionStatus.OPEN, description="Current status"
    )
    due_date: Optional[datetime.date] = Field(
        default=None, description="Target completion date"
    )
    days_open: int = Field(default=0, ge=0, description="Number of days the action has been open")
    expected_impact: str = Field(
        default="", description="Expected business impact if completed"
    )
    benefit_value: Optional[float] = Field(
        default=None, ge=0, description="Estimated financial benefit in SAR"
    )
    kpi_affected: str = Field(
        default="", description="Primary KPI this action targets"
    )
    review_status: ReviewStatus = Field(
        default=ReviewStatus.PENDING, description="Approval status"
    )
    outcome_verification: str = Field(
        default="", description="How success will be measured post-completion"
    )


# ---------------------------------------------------------------------------
# Scenario models
# ---------------------------------------------------------------------------

class ScenarioInput(BaseModel):
    """Input levers for the deterministic scenario simulator.

    All values are percentage-point changes (e.g. +5 means increase by 5pp).
    """

    queue_time_change: float = Field(
        default=0.0,
        description="Change in average queue time (minutes, negative = improvement)"
    )
    conversion_change: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Change in conversion rate (percentage points)"
    )
    upsell_change: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Change in upsell attach rate (percentage points)"
    )
    digital_share_change: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Change in digital engagement share (percentage points)"
    )
    complaint_resolution_change: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Change in complaint resolution within 24h (percentage points)"
    )
    training_compliance_change: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Change in training compliance (percentage points)"
    )

    @field_validator("queue_time_change")
    @classmethod
    def validate_queue_time(cls, v: float) -> float:
        """Queue time change is in minutes; cap at reasonable bounds."""
        if v < -60.0 or v > 60.0:
            raise ValueError("Queue time change must be between -60 and +60 minutes")
        return v


class ScenarioOutput(BaseModel):
    """Output of the deterministic scenario simulation."""

    projected_monthly_revenue_uplift: float = Field(
        ..., description="Projected monthly revenue change in SAR"
    )
    projected_revenue_per_guest: float = Field(
        ..., description="Projected revenue per guest after changes"
    )
    indicative_nps_movement: float = Field(
        ..., description="Indicative NPS point change"
    )
    indicative_complaint_reduction: float = Field(
        ..., description="Indicative percentage reduction in complaints"
    )
    operational_capacity_impact: float = Field(
        ..., description="Percentage change in operational capacity"
    )
    benefit_by_lever: dict[str, float] = Field(
        default_factory=dict,
        description="Revenue benefit attributed to each lever (SAR)"
    )

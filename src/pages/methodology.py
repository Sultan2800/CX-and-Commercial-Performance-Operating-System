"""Methodology page for CX & Commercial Performance Operating System.

Documents data classification, KPI definitions, scoring formulas,
AI boundaries, and known limitations for full transparency.
"""

from __future__ import annotations

import streamlit as st

from src.config import (
    CURRENCY_CODE,
    KPI_TARGETS,
    OPPORTUNITY_SCORE_BANDS,
    OPPORTUNITY_SCORE_REFERENCE_GAPS,
    OPPORTUNITY_SCORE_WEIGHTS,
    RAG_THRESHOLDS,
    SCENARIO_BASE_VALUES,
)
from src.ui.layout import render_page_header


def render_methodology() -> None:
    """Render the Methodology page."""

    render_page_header(
        "Methodology & Governance",
        "Full documentation of data sources, formulas, boundaries and limitations",
    )

    st.markdown(
        "> **Analytics measures what happened. AI helps identify patterns and form "
        "testable operational hypotheses. Managers retain decision ownership.**"
    )

    st.divider()

    # ------------------------------------------------------------------
    # Data Classification
    # ------------------------------------------------------------------
    st.subheader("Data Classification")

    st.markdown("""
    All data within this system is classified as follows:

    | Classification | Description | Examples |
    |---------------|-------------|----------|
    | **Synthetic** | Generated for demonstration purposes; does not represent real operations | All current data in this prototype |
    | **Operational** | Real data from business systems (when connected) | Footfall counts, queue times, sales figures |
    | **Feedback** | Guest-submitted text and ratings | Survey responses, app reviews, contact centre notes |
    | **Derived** | Calculated from operational/feedback data | KPI scores, opportunity scores, trend calculations |
    | **AI-Generated** | Produced by language model analysis | Classifications, findings, summaries |

    All AI-generated content is clearly labelled and requires human review before action.
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Synthetic Data Disclosure
    # ------------------------------------------------------------------
    st.subheader("Synthetic Data Disclosure")

    st.warning("""
    **This prototype operates entirely on synthetic data.**

    - Guest feedback text is generated, not from real guests
    - Operational metrics are simulated with realistic distributions
    - Trend patterns are constructed to demonstrate system capabilities
    - No real business decisions should be made from this data

    When connected to real data sources, this disclosure will be updated to
    reflect the actual data provenance and any remaining synthetic elements.
    """)

    st.divider()

    # ------------------------------------------------------------------
    # KPI Definitions
    # ------------------------------------------------------------------
    st.subheader("KPI Definitions")

    st.markdown(f"""
    | KPI | Definition | Formula | Target |
    |-----|-----------|---------|--------|
    | **CSAT** | Customer Satisfaction Score | (Satisfied responses / Total responses) x 100 | {KPI_TARGETS.csat_target}% |
    | **NPS** | Net Promoter Score | %Promoters (9-10) - %Detractors (0-6) | {KPI_TARGETS.nps_target} |
    | **Revenue per Guest** | Average spend per visiting guest | Total revenue / Total guests | {CURRENCY_CODE} {KPI_TARGETS.revenue_per_guest_target:.2f} |
    | **B2C Conversion Rate** | Online visitors who complete a purchase | Transactions / Unique site visitors x 100 | {KPI_TARGETS.conversion_rate_target}% |
    | **Upsell Attach Rate** | Guests purchasing an upgrade/add-on | Upsell transactions / Total guests x 100 | {KPI_TARGETS.upsell_attach_rate_target}% |
    | **Digital Engagement** | Guests interacting via digital channels | Digital interactions / Total guests x 100 | {KPI_TARGETS.digital_engagement_target}% |
    | **Complaint SLA (24h)** | Complaints resolved within 24 hours | Resolved in 24h / Total complaints x 100 | {KPI_TARGETS.complaint_resolution_in_24h_target}% |
    | **Queue Time** | Average time in queue before service | Sum(queue times) / Queue count | {KPI_TARGETS.queue_time_minutes_target} min |
    | **Training Compliance** | Staff completing required training | Trained staff / Total staff x 100 | {KPI_TARGETS.training_compliance_target}% |
    | **Operational Readiness** | Facilities meeting readiness checks | Passing checks / Total checks x 100 | {KPI_TARGETS.operational_readiness_target}% |
    | **Repeat Visit Intent** | Guests indicating intent to return | Positive intent / Surveyed guests x 100 | {KPI_TARGETS.repeat_visit_intent_target}% |
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Target Definitions
    # ------------------------------------------------------------------
    st.subheader("Target Definitions")

    st.markdown("""
    Targets are set based on:
    - Industry benchmarks for leisure/entertainment sector
    - Historical performance baselines (where available)
    - Strategic objectives for the planning period

    **RAG Status Thresholds:**

    | Status | Condition |
    |--------|-----------|
    | **Green** | At or above target |
    | **Amber** | Within {amber}pp below target |
    | **Red** | More than {red}pp below target |

    These thresholds apply uniformly to percentage-based KPIs.
    For queue time (where lower is better), the logic is inverted.
    """.format(
        amber=RAG_THRESHOLDS.amber_threshold,
        red=RAG_THRESHOLDS.red_threshold,
    ))

    st.divider()

    # ------------------------------------------------------------------
    # Opportunity Score
    # ------------------------------------------------------------------
    st.subheader("Opportunity Score Formula")

    w = OPPORTUNITY_SCORE_WEIGHTS
    ref = OPPORTUNITY_SCORE_REFERENCE_GAPS
    st.markdown(f"""
    The Opportunity Score quantifies where the greatest improvement potential exists.
    It combines multiple gap measures into a single composite score (0-100).

    **Formula:**

    ```
    Opportunity Score = (
        {w.cx_gap} x CX Gap Component
      + {w.revenue_gap} x Revenue Gap Component
      + {w.complaint_recurrence} x Complaint Recurrence Component
      + {w.operational_compliance_gap} x Operational Compliance Gap Component
      + {w.guest_volume_exposure} x Guest Volume Exposure Component
    )
    ```

    Each component is a gap expressed as a percentage of a **reference gap** -
    the gap size that scores 100. Values are clamped to 0-100 before weighting,
    so no single component can dominate the composite.

    **Component definitions:**

    | Component | Weight | Gap measured | Reference gap (scores 100) |
    |-----------|--------|--------------|----------------------------|
    | CX Gap | {w.cx_gap} | CSAT target - actual CSAT | {ref.csat_gap_pp:g}pp |
    | Revenue Gap | {w.revenue_gap} | RPG target - actual RPG | {CURRENCY_CODE} {ref.revenue_gap_amount:g} |
    | Complaint Recurrence | {w.complaint_recurrence} | Repeat complaint rate | {ref.complaint_recurrence_rate * 100:g}% |
    | Operational Compliance Gap | {w.operational_compliance_gap} | Readiness target - actual | {ref.compliance_gap_pp:g}pp |
    | Guest Volume Exposure | {w.guest_volume_exposure} | Asset share of portfolio guests | {ref.volume_exposure_rate * 100:g}% |

    Reference gaps are calibrated to gaps that actually occur in operation. If
    they are set far wider than observed performance, every component collapses
    toward zero and the Critical / High / Medium bands become unreachable -
    which silently disables prioritisation rather than failing visibly.

    **Priority Bands:**

    | Band | Score Range |
    |------|-------------|
    | Critical | >= {OPPORTUNITY_SCORE_BANDS.critical_min} |
    | High | >= {OPPORTUNITY_SCORE_BANDS.high_min} |
    | Medium | >= {OPPORTUNITY_SCORE_BANDS.medium_min} |
    | Low | < {OPPORTUNITY_SCORE_BANDS.medium_min} |

    A single implementation in `src/opportunity_score.py` computes this score
    for every page, so what an executive sees always matches what is documented
    here.
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Scenario Assumptions
    # ------------------------------------------------------------------
    st.subheader("Scenario Assumptions & Formulas")

    st.markdown(f"""
    The Scenario Lab uses deterministic calculations with fixed coefficients.
    No AI or machine learning is involved.

    **Baseline values used in calculations:**

    | Parameter | Value |
    |-----------|-------|
    | Monthly guests | {SCENARIO_BASE_VALUES.monthly_guests:,} |
    | Revenue per guest | {CURRENCY_CODE} {SCENARIO_BASE_VALUES.revenue_per_guest:.2f} |
    | Upsell attach rate | {SCENARIO_BASE_VALUES.upsell_attach_rate * 100:.0f}% |
    | Digital share | {SCENARIO_BASE_VALUES.digital_share * 100:.0f}% |
    | Complaint rate | {SCENARIO_BASE_VALUES.complaint_rate * 100:.1f}% |
    | Average queue time | {SCENARIO_BASE_VALUES.avg_queue_minutes:.0f} min |
    | Training compliance | {SCENARIO_BASE_VALUES.training_compliance * 100:.0f}% |
    | Current NPS | {SCENARIO_BASE_VALUES.nps_current:.0f} |

    **Key assumptions:**

    | Lever | Coefficient | Rationale |
    |-------|------------|-----------|
    | Queue -> Conversion | 0.3pp per 10% queue reduction | Operational correlation estimate |
    | Queue -> NPS | 0.8 pts per 10% improvement | Guest satisfaction driver |
    | Conversion -> Revenue | 15% of total revenue attributable | Channel attribution estimate |
    | Upsell -> Revenue | {CURRENCY_CODE} 8 per incremental attach | Average upsell basket value |
    | Digital -> Cost | {CURRENCY_CODE} 0.50 saved per shifted guest | Channel cost differential |
    | Complaint resolution -> Retention | 30% re-retention rate at {CURRENCY_CODE} 45 LTV | Retention economics |
    | Training -> CSAT | 0.5pp per 5pp compliance gain | Staff capability correlation |

    These coefficients are illustrative. In production they would be calibrated
    from observed data and periodically revalidated.
    """)

    st.divider()

    # ------------------------------------------------------------------
    # AI Analysis Boundaries
    # ------------------------------------------------------------------
    st.subheader("AI Analysis Boundaries")

    st.markdown("""
    The system uses AI (currently OpenAI GPT models) for feedback classification
    and pattern identification. The following boundaries apply:

    **What AI does:**
    - Classifies individual feedback records by theme, sentiment, and urgency
    - Identifies recurring patterns across multiple feedback items
    - Generates hypotheses about root causes
    - Suggests potential actions for human evaluation

    **What AI does NOT do:**
    - Make operational decisions
    - Approve or reject actions
    - Access external systems or data beyond what is provided
    - Identify individuals from feedback text
    - Generate financial commitments

    **Controls:**
    - Maximum 50 records per analysis run
    - Maximum 3 AI runs per session
    - Access code required for live analysis
    - All findings require explicit human review
    - AI-generated content is always labelled
    - Prompt injection mitigations in system instructions
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Human Review Requirements
    # ------------------------------------------------------------------
    st.subheader("Human Review Requirements")

    st.markdown("""
    The following actions MUST involve human review and cannot be automated:

    | Action | Required Review |
    |--------|----------------|
    | Creating an action from AI finding | Manager must review and approve |
    | Changing action status to "Assigned" | Owner must accept assignment |
    | Marking action as "Implemented" | Evidence of implementation required |
    | Marking "Outcome Verified" | Measured outcome data required |
    | Any spending commitment | Finance approval outside this system |
    | Staffing changes | HR process outside this system |
    | Guest communications | Comms team approval required |

    The system supports and tracks these workflows but does not replace them.
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Evidence Traceability
    # ------------------------------------------------------------------
    st.subheader("Evidence Traceability")

    st.markdown("""
    Every AI finding includes:
    - **Evidence IDs**: Direct references to source feedback records
    - **Confidence score**: Model's self-assessed certainty (0-1)
    - **Limitations statement**: Known caveats for the finding
    - **Theme classification**: Constrained to predefined taxonomy

    This enables:
    - Verification of findings against source data
    - Audit trail from action back to evidence
    - Challenge and override by domain experts
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Cost Controls
    # ------------------------------------------------------------------
    st.subheader("Cost Controls")

    st.markdown("""
    AI API usage is controlled through multiple mechanisms:

    | Control | Implementation |
    |---------|---------------|
    | Feature flag | `ENABLE_LIVE_AI` must be true |
    | Access code | `AI_ACCESS_CODE` must be provided |
    | Record limit | Maximum 50 records per call |
    | Session limit | Maximum 3 calls per browser session |
    | No auto-trigger | Explicit button press required |
    | Result caching | Results stored in session_state to avoid re-runs |

    Estimated cost per analysis run (at current pricing): approximately USD 0.02-0.08
    depending on record count and text length.
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Known Limitations
    # ------------------------------------------------------------------
    st.subheader("Known Limitations")

    st.markdown("""
    1. **Synthetic data**: All current data is generated. Patterns may not reflect
       real operational dynamics.

    2. **Correlation not causation**: KPI relationships shown are correlational.
       The system does not establish causal links.

    3. **Static coefficients**: Scenario calculations use fixed multipliers that
       may not reflect real-world non-linear relationships.

    4. **AI hallucination risk**: Language models may generate plausible but
       incorrect classifications or findings. Human verification is essential.

    5. **Single-language**: Currently supports English-language feedback only.

    6. **Point-in-time**: Analysis reflects the loaded dataset. Real-time
       streaming is not implemented.

    7. **No predictive modelling**: The system analyses historical and current
       data. Forward projections (scenario lab) are deterministic estimates,
       not statistical forecasts.

    8. **Privacy**: The system does not perform PII detection on feedback text.
       Data owners must ensure appropriate anonymisation before loading.

    9. **No integration**: This prototype does not connect to live business
       systems. Data is loaded from static files or CSV upload.

    10. **Browser session state**: All session data (AI results, status changes)
        is lost when the browser tab is closed.
    """)

    st.divider()

    # ------------------------------------------------------------------
    # Closing Statement
    # ------------------------------------------------------------------
    st.info(
        "Analytics measures what happened. AI helps identify patterns and form "
        "testable operational hypotheses. Managers retain decision ownership."
    )

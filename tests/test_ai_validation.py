"""Tests for AI response validation and post-processing.

These call ``src.ai_validation`` directly. The previous version reimplemented
simplified copies of the validators in the test file, so the shipped guards
against hallucinated IDs were never actually exercised.
"""

from src.ai_prompts import MAX_FINDINGS
from src.ai_validation import (
    aggregate_sentiments,
    aggregate_themes,
    validate_classifications,
    validate_findings,
)

ORIGINAL_IDS = {"FB-001", "FB-002", "FB-003"}


def _classification(feedback_id: str, theme: str = "queue_management", **kw) -> dict:
    base = {
        "feedback_id": feedback_id,
        "theme": theme,
        "journey_stage": "Entry",
        "sentiment": "negative",
        "severity": "high",
        "commercial_relevance": "high",
        "operational_relevance": "high",
        "short_rationale": "Long waits reported at entry.",
    }
    base.update(kw)
    return base


# ---------------------------------------------------------------------------
# Classification validation
# ---------------------------------------------------------------------------

def test_valid_classifications_are_preserved():
    result = validate_classifications(
        [_classification("FB-001"), _classification("FB-002")], ORIGINAL_IDS
    )
    assert len(result) == 2


def test_hallucinated_feedback_id_is_dropped():
    """The model must not be able to invent records that were never sent."""
    result = validate_classifications(
        [_classification("FB-001"), _classification("FB-999")], ORIGINAL_IDS
    )
    assert [c["feedback_id"] for c in result] == ["FB-001"]


def test_missing_feedback_id_is_dropped():
    item = _classification("FB-001")
    del item["feedback_id"]
    assert validate_classifications([item], ORIGINAL_IDS) == []


def test_empty_classification_list_is_handled():
    assert validate_classifications([], ORIGINAL_IDS) == []


# ---------------------------------------------------------------------------
# Finding validation
# ---------------------------------------------------------------------------

def test_findings_keep_only_known_evidence_ids():
    findings = [{"title": "Queue issue", "evidence_ids": ["FB-001", "FB-999", "FB-002"]}]
    result = validate_findings(findings, ORIGINAL_IDS)
    assert result
    assert set(result[0]["evidence_ids"]) <= ORIGINAL_IDS
    assert "FB-999" not in result[0]["evidence_ids"]


def test_findings_are_capped_at_the_configured_maximum():
    findings = [
        {"title": f"Finding {i}", "evidence_ids": ["FB-001"]}
        for i in range(MAX_FINDINGS + 5)
    ]
    assert len(validate_findings(findings, ORIGINAL_IDS)) <= MAX_FINDINGS


def test_empty_finding_list_is_handled():
    assert validate_findings([], ORIGINAL_IDS) == []


# ---------------------------------------------------------------------------
# Deterministic aggregation
# ---------------------------------------------------------------------------

def test_aggregate_themes_counts_and_percentages():
    classifications = [
        _classification("FB-001", theme="queue_management"),
        _classification("FB-002", theme="queue_management"),
        _classification("FB-003", theme="staff_service"),
    ]
    result = aggregate_themes(classifications)
    assert result["queue_management"]["count"] == 2
    assert result["queue_management"]["percentage"] == 66.7
    assert result["staff_service"]["count"] == 1


def test_aggregate_themes_handles_empty_input():
    assert aggregate_themes([]) == {}


def test_aggregate_themes_percentages_sum_to_100():
    classifications = [
        _classification("FB-001", theme="a"),
        _classification("FB-002", theme="b"),
        _classification("FB-003", theme="c"),
    ]
    total = sum(v["percentage"] for v in aggregate_themes(classifications).values())
    assert abs(total - 100.0) < 0.5


def test_aggregate_sentiments_counts():
    classifications = [
        _classification("FB-001", sentiment="negative"),
        _classification("FB-002", sentiment="negative"),
        _classification("FB-003", sentiment="positive"),
    ]
    result = aggregate_sentiments(classifications)
    assert result["negative"]["count"] == 2
    assert result["positive"]["count"] == 1


def test_aggregate_sentiments_handles_empty_input():
    assert aggregate_sentiments([]) == {}


# ---------------------------------------------------------------------------
# Response model resilience
#
# Length caps on model output are presentational. Enforcing them strictly made
# one over-long field discard the entire analysis: a real 50-record run
# returned 5 evidence ids where the model allowed 3, and every classification
# and finding was thrown away.
# ---------------------------------------------------------------------------

def test_over_long_evidence_list_is_trimmed_not_rejected():
    from src.ai_service import MAX_EVIDENCE_IDS, Finding

    finding = Finding(
        title="Queue issue",
        description="Long waits at entry.",
        theme="queue_management",
        sentiment="negative",
        evidence_ids=[f"FB-{i:05d}" for i in range(10)],
        priority="high",
    )
    assert len(finding.evidence_ids) == MAX_EVIDENCE_IDS


def test_over_long_summary_is_trimmed_not_rejected():
    from src.ai_service import MAX_SUMMARY_CHARS, Classification

    c = Classification(
        feedback_id="FB-001",
        sentiment="negative",
        theme="queue_management",
        urgency="high",
        summary="x" * (MAX_SUMMARY_CHARS + 50),
    )
    assert len(c.summary) <= MAX_SUMMARY_CHARS


def test_over_long_title_and_description_are_trimmed():
    from src.ai_service import MAX_DESCRIPTION_CHARS, MAX_TITLE_CHARS, Finding

    finding = Finding(
        title="t" * (MAX_TITLE_CHARS + 40),
        description="d" * (MAX_DESCRIPTION_CHARS + 80),
        theme="queue_management",
        sentiment="negative",
        evidence_ids=["FB-001"],
        priority="high",
    )
    assert len(finding.title) <= MAX_TITLE_CHARS
    assert len(finding.description) <= MAX_DESCRIPTION_CHARS


def test_excess_findings_are_trimmed_not_rejected():
    from src.ai_prompts import MAX_FINDINGS
    from src.ai_service import AIAnalysisResponse

    payload = {
        "classifications": [],
        "findings": [
            {
                "title": f"Finding {i}",
                "description": "Something happened.",
                "theme": "queue_management",
                "sentiment": "negative",
                "evidence_ids": ["FB-001"],
                "priority": "high",
            }
            for i in range(MAX_FINDINGS + 4)
        ],
    }
    response = AIAnalysisResponse.model_validate(payload)
    assert len(response.findings) == MAX_FINDINGS


def test_realistic_overspill_response_still_parses_fully():
    """The exact shape that previously discarded a whole 50-record run."""
    from src.ai_service import AIAnalysisResponse

    payload = {
        "classifications": [
            {
                "feedback_id": "FB-01008",
                "sentiment": "negative",
                "theme": "queue_management",
                "urgency": "high",
                "summary": "s" * 140,
            }
        ],
        "findings": [
            {
                "title": "Entry congestion",
                "description": "Repeated long waits at the entry gates.",
                "theme": "queue_management",
                "sentiment": "negative",
                "evidence_ids": [
                    "FB-01008", "FB-01009", "FB-01012", "FB-01020", "FB-01026",
                ],
                "priority": "high",
            }
        ],
    }
    response = AIAnalysisResponse.model_validate(payload)
    assert len(response.classifications) == 1
    assert len(response.findings) == 1
    assert len(response.findings[0].evidence_ids) == 3


def test_response_schema_constrains_evidence_ids():
    """The schema must carry the cap, or the model is never told about it."""
    from src.ai_service import MAX_EVIDENCE_IDS, _get_response_schema

    schema = _get_response_schema()
    findings = schema["json_schema"]["schema"]["properties"]["findings"]
    evidence = findings["items"]["properties"]["evidence_ids"]
    assert evidence["maxItems"] == MAX_EVIDENCE_IDS

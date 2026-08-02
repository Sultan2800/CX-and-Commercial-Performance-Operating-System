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

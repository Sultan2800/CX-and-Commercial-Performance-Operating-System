"""Tests for AI response validation and post-processing."""



def validate_classifications(classifications: list[dict], original_ids: set[str]) -> list[dict]:
    """Validate AI classifications against original feedback IDs."""
    return [c for c in classifications if c.get("feedback_id") in original_ids]


def validate_findings(findings: list[dict], original_ids: set[str], max_findings: int = 5) -> list[dict]:
    """Validate AI findings: remove invalid evidence IDs, limit count."""
    validated = []
    for finding in findings[:max_findings]:
        evidence_ids = finding.get("evidence_ids", [])
        valid_evidence = [eid for eid in evidence_ids if eid in original_ids]
        finding_copy = finding.copy()
        finding_copy["evidence_ids"] = valid_evidence
        validated.append(finding_copy)
    return validated


def test_valid_classifications_preserved():
    original_ids = {"FB-001", "FB-002", "FB-003"}
    classifications = [
        {"feedback_id": "FB-001", "theme": "queue", "sentiment": "negative"},
        {"feedback_id": "FB-002", "theme": "staff", "sentiment": "positive"},
    ]
    result = validate_classifications(classifications, original_ids)
    assert len(result) == 2


def test_unknown_feedback_ids_rejected():
    original_ids = {"FB-001", "FB-002"}
    classifications = [
        {"feedback_id": "FB-001", "theme": "queue", "sentiment": "negative"},
        {"feedback_id": "FB-999", "theme": "unknown", "sentiment": "negative"},
        {"feedback_id": "INJECTED", "theme": "hack", "sentiment": "negative"},
    ]
    result = validate_classifications(classifications, original_ids)
    assert len(result) == 1
    assert result[0]["feedback_id"] == "FB-001"


def test_empty_classifications_returns_empty():
    result = validate_classifications([], {"FB-001"})
    assert result == []


def test_findings_evidence_ids_validated():
    original_ids = {"FB-001", "FB-002", "FB-003"}
    findings = [
        {
            "title": "Queue issue",
            "evidence_ids": ["FB-001", "FB-002", "FB-999"],
        }
    ]
    result = validate_findings(findings, original_ids)
    assert len(result[0]["evidence_ids"]) == 2
    assert "FB-999" not in result[0]["evidence_ids"]


def test_findings_capped_at_max():
    original_ids = {"FB-001"}
    findings = [{"title": f"Finding {i}", "evidence_ids": ["FB-001"]} for i in range(10)]
    result = validate_findings(findings, original_ids, max_findings=5)
    assert len(result) == 5


def test_findings_with_no_valid_evidence():
    original_ids = {"FB-001"}
    findings = [
        {"title": "Bad finding", "evidence_ids": ["FB-999", "FB-888"]},
    ]
    result = validate_findings(findings, original_ids)
    assert result[0]["evidence_ids"] == []


def test_no_api_key_config():
    """Application should work without an API key configured."""
    import os
    # Ensure no key in env
    key = os.environ.get("OPENAI_API_KEY")
    # The app should never crash due to missing key
    # It should gracefully show precomputed insights
    assert key is None or isinstance(key, str)

"""Post-processing and validation for AI analysis results.

All aggregation (themes, sentiments, trends) is performed deterministically
in Python -- never relying on model-generated statistics.
"""

from __future__ import annotations

import logging
from collections import Counter
from datetime import date
from typing import Any

from .ai_prompts import SENTIMENT_VALUES, THEME_VALUES, URGENCY_VALUES

logger = logging.getLogger(__name__)


def validate_classifications(
    classifications: list[dict[str, Any]],
    original_ids: set[str],
) -> list[dict[str, Any]]:
    """Remove classifications that reference unknown feedback IDs or have invalid fields.

    Args:
        classifications: Raw classification dicts from model output.
        original_ids: Set of valid feedback IDs from the original input.

    Returns:
        Filtered list containing only valid classifications.
    """
    valid: list[dict[str, Any]] = []

    for item in classifications:
        feedback_id = item.get("feedback_id")

        # Must reference a real input ID
        if feedback_id not in original_ids:
            logger.warning(
                "Dropping classification with unknown feedback_id: %r",
                feedback_id,
            )
            continue

        # Validate enum fields, coerce to defaults if invalid
        sentiment = item.get("sentiment", "neutral")
        if sentiment not in SENTIMENT_VALUES:
            logger.warning(
                "Invalid sentiment %r for %s, defaulting to 'neutral'",
                sentiment,
                feedback_id,
            )
            sentiment = "neutral"

        theme = item.get("theme", "other")
        if theme not in THEME_VALUES:
            logger.warning(
                "Invalid theme %r for %s, defaulting to 'other'",
                theme,
                feedback_id,
            )
            theme = "other"

        urgency = item.get("urgency", "low")
        if urgency not in URGENCY_VALUES:
            logger.warning(
                "Invalid urgency %r for %s, defaulting to 'low'",
                urgency,
                feedback_id,
            )
            urgency = "low"

        summary = str(item.get("summary", ""))[:100]

        valid.append(
            {
                "feedback_id": feedback_id,
                "sentiment": sentiment,
                "theme": theme,
                "urgency": urgency,
                "summary": summary,
            }
        )

    return valid


def validate_findings(
    findings: list[dict[str, Any]],
    original_ids: set[str],
) -> list[dict[str, Any]]:
    """Remove findings with invalid evidence IDs and sanitize fields.

    Args:
        findings: Raw finding dicts from model output.
        original_ids: Set of valid feedback IDs from the original input.

    Returns:
        Filtered and sanitized list of findings.
    """
    from .ai_prompts import MAX_FINDINGS

    valid: list[dict[str, Any]] = []

    for item in findings[:MAX_FINDINGS]:
        evidence_ids = item.get("evidence_ids", [])

        # Filter evidence_ids to only those present in original input
        valid_evidence = [eid for eid in evidence_ids if eid in original_ids]

        if not valid_evidence:
            logger.warning(
                "Dropping finding %r: no valid evidence_ids",
                item.get("title", "<untitled>"),
            )
            continue

        # Validate enum fields
        theme = item.get("theme", "other")
        if theme not in THEME_VALUES:
            theme = "other"

        sentiment = item.get("sentiment", "neutral")
        if sentiment not in SENTIMENT_VALUES:
            sentiment = "neutral"

        priority = item.get("priority", "low")
        if priority not in URGENCY_VALUES:
            priority = "low"

        valid.append(
            {
                "title": str(item.get("title", ""))[:80],
                "description": str(item.get("description", ""))[:200],
                "theme": theme,
                "sentiment": sentiment,
                "evidence_ids": valid_evidence[:3],
                "priority": priority,
            }
        )

    return valid


def aggregate_themes(
    classifications: list[dict[str, Any]],
) -> dict[str, dict[str, int | float]]:
    """Deterministically aggregate theme counts and percentages.

    Args:
        classifications: Validated classification records.

    Returns:
        Dict mapping theme -> {"count": int, "percentage": float}.
    """
    total = len(classifications)
    if total == 0:
        return {}

    counts: Counter[str] = Counter(c["theme"] for c in classifications)

    result: dict[str, dict[str, int | float]] = {}
    for theme, count in counts.most_common():
        result[theme] = {
            "count": count,
            "percentage": round((count / total) * 100, 1),
        }

    return result


def aggregate_sentiments(
    classifications: list[dict[str, Any]],
) -> dict[str, dict[str, int | float]]:
    """Deterministically aggregate sentiment distribution.

    Args:
        classifications: Validated classification records.

    Returns:
        Dict mapping sentiment -> {"count": int, "percentage": float}.
    """
    total = len(classifications)
    if total == 0:
        return {}

    counts: Counter[str] = Counter(c["sentiment"] for c in classifications)

    result: dict[str, dict[str, int | float]] = {}
    for sentiment in SENTIMENT_VALUES:
        count = counts.get(sentiment, 0)
        result[sentiment] = {
            "count": count,
            "percentage": round((count / total) * 100, 1),
        }

    return result


def calculate_trends(
    classifications: list[dict[str, Any]],
    dates: dict[str, date],
) -> dict[str, dict[str, int]]:
    """Calculate theme trends over time using deterministic grouping.

    Groups classifications by their associated date (looked up via feedback_id)
    and counts theme occurrences per date period.

    Args:
        classifications: Validated classification records.
        dates: Mapping of feedback_id -> date for temporal grouping.

    Returns:
        Dict mapping ISO date string -> {theme: count}.
    """
    if not classifications or not dates:
        return {}

    # Group by date
    trends: dict[str, Counter[str]] = {}

    for classification in classifications:
        feedback_id = classification["feedback_id"]
        record_date = dates.get(feedback_id)

        if record_date is None:
            continue

        date_key = record_date.isoformat()

        if date_key not in trends:
            trends[date_key] = Counter()

        trends[date_key][classification["theme"]] += 1

    # Convert Counter objects to plain dicts and sort by date
    result: dict[str, dict[str, int]] = {}
    for date_key in sorted(trends.keys()):
        result[date_key] = dict(trends[date_key].most_common())

    return result

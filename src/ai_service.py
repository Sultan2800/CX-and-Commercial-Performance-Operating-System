"""OpenAI integration service for feedback analysis.

Handles communication with the OpenAI API, including structured output,
error handling, input sanitization, and response validation.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import BaseModel, Field, field_validator

from .ai_prompts import (
    MAX_FINDINGS,
    SENTIMENT_VALUES,
    SYSTEM_INSTRUCTION,
    THEME_VALUES,
    URGENCY_VALUES,
    USER_PROMPT_TEMPLATE,
)
from .ai_validation import validate_classifications, validate_findings

logger = logging.getLogger(__name__)

# --- Constants ---
MAX_FEEDBACK_TEXT_LENGTH = 500
MAX_RECORDS = 50
MAX_TOKENS = 4000
CLIENT_TIMEOUT = 30.0
CLIENT_MAX_RETRIES = 2


# --- Pydantic models for structured output ---


MAX_EVIDENCE_IDS = 3
MAX_SUMMARY_CHARS = 100
MAX_TITLE_CHARS = 80
MAX_DESCRIPTION_CHARS = 200


def _cap_text(limit: int):
    """Truncate over-long model text instead of rejecting the response.

    Length caps here are presentational. Enforcing them with `max_length`
    discarded the entire analysis - every classification and every finding -
    because one string ran a few characters long.
    """

    def _validator(value: object) -> object:
        if isinstance(value, str) and len(value) > limit:
            return value[: limit - 1].rstrip() + "…"
        return value

    return _validator


def _cap_list(limit: int):
    """Trim an over-long list rather than failing validation."""

    def _validator(value: object) -> object:
        if isinstance(value, list) and len(value) > limit:
            return value[:limit]
        return value

    return _validator


class Classification(BaseModel):
    """Single feedback classification result."""

    feedback_id: str
    sentiment: str = Field(description=f"One of: {', '.join(SENTIMENT_VALUES)}")
    theme: str = Field(description=f"One of: {', '.join(THEME_VALUES)}")
    urgency: str = Field(description=f"One of: {', '.join(URGENCY_VALUES)}")
    summary: str

    _cap_summary = field_validator("summary", mode="before")(
        _cap_text(MAX_SUMMARY_CHARS)
    )


class Finding(BaseModel):
    """A high-level finding summarizing patterns across feedback."""

    title: str
    description: str
    theme: str = Field(description=f"One of: {', '.join(THEME_VALUES)}")
    sentiment: str = Field(description=f"One of: {', '.join(SENTIMENT_VALUES)}")
    evidence_ids: list[str]
    priority: str = Field(description=f"One of: {', '.join(URGENCY_VALUES)}")

    _cap_title = field_validator("title", mode="before")(_cap_text(MAX_TITLE_CHARS))
    _cap_description = field_validator("description", mode="before")(
        _cap_text(MAX_DESCRIPTION_CHARS)
    )
    _cap_evidence = field_validator("evidence_ids", mode="before")(
        _cap_list(MAX_EVIDENCE_IDS)
    )


class AIAnalysisResponse(BaseModel):
    """Complete structured response from the AI analysis."""

    classifications: list[Classification] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)

    _cap_findings = field_validator("findings", mode="before")(_cap_list(MAX_FINDINGS))


# --- Error types ---


class AIServiceError(Exception):
    """Base exception for AI service errors. Safe to display to users."""

    def __init__(self, message: str, *, recoverable: bool = False) -> None:
        super().__init__(message)
        self.recoverable = recoverable


class AIAuthenticationError(AIServiceError):
    """Raised when API authentication fails."""

    pass


class AIRateLimitError(AIServiceError):
    """Raised when rate limit is exceeded."""

    def __init__(self) -> None:
        super().__init__(
            "Analysis rate limit reached. Please wait a moment and try again.",
            recoverable=True,
        )


class AIConnectionError(AIServiceError):
    """Raised when the API is unreachable."""

    def __init__(self) -> None:
        super().__init__(
            "Unable to connect to the analysis service. Please check your connection.",
            recoverable=True,
        )


class AIBadRequestError(AIServiceError):
    """Raised when the request is malformed."""

    pass


# --- Client management ---


def _create_client() -> Any:
    """Create an OpenAI client with appropriate configuration.

    Returns:
        Configured OpenAI client instance.

    Raises:
        AIAuthenticationError: If API key is not configured.
    """
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise AIServiceError(
            "OpenAI SDK is not installed. Please install it with: pip install openai"
        ) from exc

    # Read through config so secrets.toml and the environment are both
    # honoured. Streamlit currently mirrors secrets into os.environ, but that
    # is deprecated behaviour and must not be the only path to the key.
    from src.config import get_openai_api_key

    api_key = get_openai_api_key()
    if not api_key:
        raise AIAuthenticationError(
            "OpenAI API key is not configured. Set OPENAI_API_KEY in "
            ".streamlit/secrets.toml or as an environment variable."
        )

    client = OpenAI(
        api_key=api_key,
        timeout=CLIENT_TIMEOUT,
        max_retries=CLIENT_MAX_RETRIES,
    )

    return client


# --- Input sanitization ---


def _sanitize_records(records: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Sanitize and truncate feedback records for safe processing.

    Args:
        records: Raw feedback records with 'id' and 'text' fields.

    Returns:
        Sanitized records with truncated text.

    Raises:
        AIBadRequestError: If input is invalid.
    """
    if not records:
        raise AIBadRequestError("No feedback records provided.")

    if len(records) > MAX_RECORDS:
        logger.warning(
            "Input contains %d records, truncating to %d",
            len(records),
            MAX_RECORDS,
        )
        records = records[:MAX_RECORDS]

    sanitized: list[dict[str, str]] = []

    for i, record in enumerate(records):
        record_id = record.get("id")
        text = record.get("text", "")

        if not record_id:
            logger.warning("Record at index %d has no id, skipping", i)
            continue

        # Ensure id is a string
        record_id = str(record_id)

        # Truncate text to max length
        text = str(text)[:MAX_FEEDBACK_TEXT_LENGTH]

        sanitized.append({"id": record_id, "text": text})

    if not sanitized:
        raise AIBadRequestError(
            "No valid feedback records found. Each record needs an 'id' field."
        )

    return sanitized


# --- Response parsing ---


def _parse_response_content(content: str) -> AIAnalysisResponse:
    """Parse raw JSON response content into a validated AIAnalysisResponse.

    Args:
        content: Raw JSON string from the model.

    Returns:
        Validated AIAnalysisResponse.

    Raises:
        AIServiceError: If parsing fails.
    """
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse model response as JSON: %s", exc)
        raise AIServiceError(
            "The analysis service returned an invalid response. Please try again."
        ) from exc

    try:
        response = AIAnalysisResponse.model_validate(data)
    except Exception as exc:
        logger.error("Failed to validate model response: %s", exc)
        raise AIServiceError(
            "The analysis service returned an unexpected format. Please try again."
        ) from exc

    return response


# --- JSON schema for structured output ---


def _get_response_schema() -> dict[str, Any]:
    """Build the JSON schema for structured output mode.

    Returns:
        JSON schema dict compatible with OpenAI's response_format parameter.
    """
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "feedback_analysis",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "classifications": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "feedback_id": {"type": "string"},
                                "sentiment": {
                                    "type": "string",
                                    "enum": list(SENTIMENT_VALUES),
                                },
                                "theme": {
                                    "type": "string",
                                    "enum": list(THEME_VALUES),
                                },
                                "urgency": {
                                    "type": "string",
                                    "enum": list(URGENCY_VALUES),
                                },
                                "summary": {"type": "string"},
                            },
                            "required": [
                                "feedback_id",
                                "sentiment",
                                "theme",
                                "urgency",
                                "summary",
                            ],
                            "additionalProperties": False,
                        },
                    },
                    "findings": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "description": {"type": "string"},
                                "theme": {
                                    "type": "string",
                                    "enum": list(THEME_VALUES),
                                },
                                "sentiment": {
                                    "type": "string",
                                    "enum": list(SENTIMENT_VALUES),
                                },
                                "evidence_ids": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "minItems": 1,
                                    "maxItems": MAX_EVIDENCE_IDS,
                                },
                                "priority": {
                                    "type": "string",
                                    "enum": list(URGENCY_VALUES),
                                },
                            },
                            "required": [
                                "title",
                                "description",
                                "theme",
                                "sentiment",
                                "evidence_ids",
                                "priority",
                            ],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["classifications", "findings"],
                "additionalProperties": False,
            },
        },
    }


# --- API call strategies ---


def _try_responses_api(
    client: Any,
    model: str,
    user_message: str,
) -> AIAnalysisResponse | None:
    """Attempt to use the Responses API (client.responses.create).

    Returns None if the Responses API is not available.
    """
    try:
        if not hasattr(client, "responses"):
            return None

        response = client.responses.create(
            model=model,
            instructions=SYSTEM_INSTRUCTION,
            input=user_message,
            max_output_tokens=MAX_TOKENS,
            text={
                "format": _get_response_schema(),
            },
            # Explicitly disable tools/web access
            tools=[],
        )

        # Extract text content from response
        content = ""
        if hasattr(response, "output_text"):
            content = response.output_text
        elif hasattr(response, "output"):
            for item in response.output:
                if hasattr(item, "text"):
                    content = item.text
                    break

        if not content:
            logger.error("Responses API returned empty content")
            return None

        return _parse_response_content(content)

    except AttributeError:
        # Responses API not available
        logger.debug("Responses API not available, will fall back to chat completions")
        return None
    except Exception as exc:
        # If it's an OpenAI-specific error, let it propagate for proper handling
        logger.debug("Responses API call failed: %s, falling back", exc)
        return None


def _call_chat_completions(
    client: Any,
    model: str,
    user_message: str,
) -> AIAnalysisResponse:
    """Use the Chat Completions API with structured output (response_format).

    Args:
        client: Configured OpenAI client.
        model: Model identifier.
        user_message: Formatted user prompt.

    Returns:
        Parsed and validated AIAnalysisResponse.
    """
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_INSTRUCTION},
            {"role": "user", "content": user_message},
        ],
        response_format=_get_response_schema(),
        max_tokens=MAX_TOKENS,
        temperature=0.1,
        # No tools, no web search
    )

    content = response.choices[0].message.content

    if not content:
        raise AIServiceError(
            "The analysis service returned an empty response. Please try again.",
            recoverable=True,
        )

    return _parse_response_content(content)


# --- Main public function ---


def analyze_feedback(
    records: list[dict[str, Any]],
    model: str,
) -> AIAnalysisResponse:
    """Analyze customer feedback records using AI classification.

    Sends feedback to the configured OpenAI model for classification and
    pattern analysis. All feedback text is truncated and treated as untrusted.

    Args:
        records: List of feedback dicts, each with 'id' and 'text' keys.
        model: OpenAI model identifier (e.g., "gpt-4o", "gpt-4o-mini").

    Returns:
        AIAnalysisResponse with validated classifications and findings.

    Raises:
        AIServiceError: Base class for all service errors (safe for UI display).
        AIAuthenticationError: API key missing or invalid.
        AIRateLimitError: Rate limit exceeded.
        AIConnectionError: Network connectivity issue.
        AIBadRequestError: Invalid input data.
    """
    # Import OpenAI error types
    try:
        from openai import (
            APIConnectionError,
            AuthenticationError,
            BadRequestError,
            RateLimitError,
        )
    except ImportError as exc:
        raise AIServiceError(
            "OpenAI SDK is not installed. Please install it with: pip install openai"
        ) from exc

    # Sanitize input
    sanitized_records = _sanitize_records(records)
    original_ids = {r["id"] for r in sanitized_records}

    # Build the user prompt
    records_json = json.dumps(sanitized_records, ensure_ascii=False, indent=2)
    user_message = USER_PROMPT_TEMPLATE.format(
        count=len(sanitized_records),
        records_json=records_json,
    )

    # Create client
    client = _create_client()

    # Make the API call
    try:
        # Try Responses API first, fall back to Chat Completions
        response = _try_responses_api(client, model, user_message)

        if response is None:
            response = _call_chat_completions(client, model, user_message)

    except AuthenticationError as exc:
        logger.error("OpenAI authentication failed: %s", exc)
        raise AIAuthenticationError(
            "API authentication failed. Please verify your OpenAI API key."
        ) from exc
    except RateLimitError as exc:
        logger.warning("OpenAI rate limit hit: %s", exc)
        raise AIRateLimitError() from exc
    except APIConnectionError as exc:
        logger.error("OpenAI connection error: %s", exc)
        raise AIConnectionError() from exc
    except BadRequestError as exc:
        logger.error("OpenAI bad request: %s", exc)
        raise AIBadRequestError(
            "The analysis request was rejected. This may be due to content "
            "filtering. Please review your feedback data and try again."
        ) from exc
    except AIServiceError:
        # Re-raise our own errors
        raise
    except Exception as exc:
        # Catch-all: never expose raw exception details to the UI
        logger.exception("Unexpected error during AI analysis")
        raise AIServiceError(
            "An unexpected error occurred during analysis. Please try again later.",
            recoverable=True,
        ) from exc

    # Post-process: validate against original IDs
    validated_classifications = validate_classifications(
        [c.model_dump() for c in response.classifications],
        original_ids,
    )
    validated_findings = validate_findings(
        [f.model_dump() for f in response.findings],
        original_ids,
    )

    # Rebuild response with validated data
    return AIAnalysisResponse(
        classifications=[
            Classification.model_validate(c) for c in validated_classifications
        ],
        findings=[Finding.model_validate(f) for f in validated_findings],
    )

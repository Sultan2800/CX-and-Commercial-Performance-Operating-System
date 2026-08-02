"""Data loading utilities for CX & Commercial Performance Operating System.

Loads CSV and JSON data files with caching, validation, and error handling.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from src.config import ASSET_NAMES, CHANNELS, JOURNEY_STAGES

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

_DATA_DIR: Path = Path(__file__).resolve().parent.parent / "data"


def _resolve_path(filename: str) -> Path:
    """Resolve a filename relative to the project data directory."""
    return _DATA_DIR / filename


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _validate_asset_daily_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Validate required columns and types for asset_daily_metrics."""
    required_columns = {"date", "asset"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(
            f"asset_daily_metrics.csv is missing required columns: {missing}"
        )

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    rows_before = len(df)
    df = df.dropna(subset=["date"])
    rows_dropped = rows_before - len(df)
    if rows_dropped > 0:
        logger.warning(
            "Dropped %d rows with unparseable dates from asset_daily_metrics", rows_dropped
        )

    invalid_assets = set(df["asset"].unique()) - set(ASSET_NAMES)
    if invalid_assets:
        logger.warning("Unexpected asset names in metrics: %s", invalid_assets)

    return df


def _validate_guest_feedback(df: pd.DataFrame) -> pd.DataFrame:
    """Validate required columns and types for guest_feedback."""
    required_columns = {"feedback_id", "date", "asset", "channel", "rating", "text"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(
            f"guest_feedback.csv is missing required columns: {missing}"
        )

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date", "feedback_id"])

    # Coerce rating to numeric, drop invalid
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df = df.dropna(subset=["rating"])
    df["rating"] = df["rating"].astype(int)

    # Clamp ratings to valid 1-5 range
    df = df[(df["rating"] >= 1) & (df["rating"] <= 5)]

    invalid_channels = set(df["channel"].unique()) - set(CHANNELS)
    if invalid_channels:
        logger.warning("Unexpected channels in feedback: %s", invalid_channels)

    invalid_stages = set(
        df["journey_stage"].dropna().unique()
    ) - set(JOURNEY_STAGES) if "journey_stage" in df.columns else set()
    if invalid_stages:
        logger.warning("Unexpected journey stages in feedback: %s", invalid_stages)

    return df


def _validate_actions(df: pd.DataFrame) -> pd.DataFrame:
    """Validate required columns and types for actions."""
    required_columns = {"action_id", "issue", "asset", "owner", "priority", "status"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f"actions.csv is missing required columns: {missing}")

    if "due_date" in df.columns:
        df["due_date"] = pd.to_datetime(df["due_date"], errors="coerce")

    return df


# ---------------------------------------------------------------------------
# Loaders (cached)
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Loading asset metrics...")
def load_asset_daily_metrics() -> pd.DataFrame:
    """Load and validate asset_daily_metrics.csv.

    Returns:
        DataFrame with columns including date, asset, and various metric columns.

    Raises:
        FileNotFoundError: If the data file is missing.
        ValueError: If required columns are absent.
    """
    path = _resolve_path("asset_daily_metrics.csv")
    if not path.exists():
        raise FileNotFoundError(
            f"Data file not found: {path}. "
            "Ensure asset_daily_metrics.csv is in the data/ directory."
        )

    df = pd.read_csv(path)
    df = _validate_asset_daily_metrics(df)
    logger.info("Loaded asset_daily_metrics: %d rows, %d columns", len(df), len(df.columns))
    return df


@st.cache_data(show_spinner="Loading guest feedback...")
def load_guest_feedback() -> pd.DataFrame:
    """Load and validate guest_feedback.csv.

    Returns:
        DataFrame with feedback records.

    Raises:
        FileNotFoundError: If the data file is missing.
        ValueError: If required columns are absent.
    """
    path = _resolve_path("guest_feedback.csv")
    if not path.exists():
        raise FileNotFoundError(
            f"Data file not found: {path}. "
            "Ensure guest_feedback.csv is in the data/ directory."
        )

    df = pd.read_csv(path)
    df = _validate_guest_feedback(df)
    logger.info("Loaded guest_feedback: %d rows", len(df))
    return df


@st.cache_data(show_spinner="Loading actions...")
def load_actions() -> pd.DataFrame:
    """Load and validate actions.csv.

    Returns:
        DataFrame with action records.

    Raises:
        FileNotFoundError: If the data file is missing.
        ValueError: If required columns are absent.
    """
    path = _resolve_path("actions.csv")
    if not path.exists():
        raise FileNotFoundError(
            f"Data file not found: {path}. "
            "Ensure actions.csv is in the data/ directory."
        )

    df = pd.read_csv(path)
    df = _validate_actions(df)
    logger.info("Loaded actions: %d rows", len(df))
    return df


@st.cache_data(show_spinner="Loading AI insights...")
def load_precomputed_ai_insights() -> dict[str, Any]:
    """Load precomputed_ai_insights.json.

    Returns:
        Dictionary containing pre-computed AI analysis results
        with keys 'classifications' and 'findings'.

    Raises:
        FileNotFoundError: If the JSON file is missing.
        ValueError: If the JSON structure is invalid.
    """
    path = _resolve_path("precomputed_ai_insights.json")
    if not path.exists():
        raise FileNotFoundError(
            f"Data file not found: {path}. "
            "Ensure precomputed_ai_insights.json is in the data/ directory."
        )

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError(
            "precomputed_ai_insights.json must contain a JSON object at the top level"
        )

    expected_keys = {"classifications", "findings"}
    missing_keys = expected_keys - set(data.keys())
    if missing_keys:
        logger.warning(
            "precomputed_ai_insights.json is missing expected keys: %s", missing_keys
        )

    classifications = data.get("classifications", [])
    findings = data.get("findings", [])

    if not isinstance(classifications, list):
        raise ValueError("'classifications' must be a list")
    if not isinstance(findings, list):
        raise ValueError("'findings' must be a list")

    logger.info(
        "Loaded AI insights: %d classifications, %d findings",
        len(classifications),
        len(findings),
    )
    return data

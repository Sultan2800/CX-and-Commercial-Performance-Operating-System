"""Tests for data validation logic."""

import pandas as pd

REQUIRED_FEEDBACK_COLUMNS = ["feedback_id", "date", "asset", "channel", "rating", "text"]


def validate_feedback_upload(df: pd.DataFrame) -> list[str]:
    """Simplified upload validation for testing."""
    errors = []

    missing = [c for c in REQUIRED_FEEDBACK_COLUMNS if c not in df.columns]
    if missing:
        errors.append(f"Missing columns: {missing}")
        return errors

    if len(df) == 0:
        errors.append("Empty dataframe")
        return errors

    for col in REQUIRED_FEEDBACK_COLUMNS:
        null_count = df[col].isna().sum()
        if null_count > 0:
            errors.append(f"Column '{col}' has {null_count} null values")

    if "feedback_id" in df.columns:
        dup_count = df["feedback_id"].duplicated().sum()
        if dup_count > 0:
            errors.append(f"Duplicate feedback_ids: {dup_count}")

    if "date" in df.columns:
        try:
            pd.to_datetime(df["date"])
        except Exception:
            errors.append("Unparseable dates")

    if "text" in df.columns:
        max_len = df["text"].astype(str).str.len().max()
        if max_len > 5000:
            errors.append(f"Text too long: {max_len}")

    return errors


def test_valid_feedback_passes():
    df = pd.DataFrame({
        "feedback_id": ["FB-001", "FB-002"],
        "date": ["2025-12-01", "2025-12-02"],
        "asset": ["Park A", "Park B"],
        "channel": ["Survey", "App"],
        "rating": [4, 3],
        "text": ["Great visit", "Average day"],
    })
    errors = validate_feedback_upload(df)
    assert len(errors) == 0


def test_missing_columns_detected():
    df = pd.DataFrame({"feedback_id": ["FB-001"], "date": ["2025-12-01"]})
    errors = validate_feedback_upload(df)
    assert any("Missing columns" in e for e in errors)


def test_empty_dataframe_detected():
    df = pd.DataFrame(columns=REQUIRED_FEEDBACK_COLUMNS)
    errors = validate_feedback_upload(df)
    assert any("Empty" in e for e in errors)


def test_null_values_detected():
    df = pd.DataFrame({
        "feedback_id": ["FB-001", None],
        "date": ["2025-12-01", "2025-12-02"],
        "asset": ["Park A", "Park B"],
        "channel": ["Survey", "App"],
        "rating": [4, 3],
        "text": ["Great", "Fine"],
    })
    errors = validate_feedback_upload(df)
    assert any("null values" in e for e in errors)


def test_duplicate_ids_detected():
    df = pd.DataFrame({
        "feedback_id": ["FB-001", "FB-001", "FB-002"],
        "date": ["2025-12-01", "2025-12-02", "2025-12-03"],
        "asset": ["Park A", "Park B", "Park A"],
        "channel": ["Survey", "App", "Web"],
        "rating": [4, 3, 5],
        "text": ["Good", "Fine", "Great"],
    })
    errors = validate_feedback_upload(df)
    assert any("Duplicate" in e for e in errors)


def test_long_text_detected():
    df = pd.DataFrame({
        "feedback_id": ["FB-001"],
        "date": ["2025-12-01"],
        "asset": ["Park A"],
        "channel": ["Survey"],
        "rating": [4],
        "text": ["x" * 6000],
    })
    errors = validate_feedback_upload(df)
    assert any("too long" in e for e in errors)


def test_unparseable_dates_detected():
    df = pd.DataFrame({
        "feedback_id": ["FB-001"],
        "date": ["not-a-date"],
        "asset": ["Park A"],
        "channel": ["Survey"],
        "rating": [4],
        "text": ["Good"],
    })
    # pd.to_datetime with default will try to parse; "not-a-date" should raise
    errors = validate_feedback_upload(df)
    assert any("date" in e.lower() for e in errors)

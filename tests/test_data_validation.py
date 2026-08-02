"""Tests for data loading and upload validation.

These exercise the real loaders in ``src.data_loader`` and the real upload
validator on the Guest Voice page, and assert that the shipped CSVs are
internally consistent with the configuration the UI reads.
"""

import io

import pandas as pd
import pytest

from src.config import ASSET_NAMES, CHANNELS, KPI_TARGETS
from src.data_loader import (
    load_actions,
    load_asset_daily_metrics,
    load_guest_feedback,
    load_precomputed_ai_insights,
)
from src.pages.guest_voice import REQUIRED_UPLOAD_COLUMNS, _validate_upload


def _csv_upload(text: str, name: str = "feedback.csv") -> io.BytesIO:
    buffer = io.BytesIO(text.encode("utf-8"))
    buffer.name = name
    return buffer


VALID_CSV = (
    "feedback_id,date,asset,channel,rating,text\n"
    "FB-001,2026-01-01,Adventure Park,Website,5,Great day out\n"
    "FB-002,2026-01-02,Aquatic Park,Website,2,Queue was far too long\n"
)


# ---------------------------------------------------------------------------
# Upload validation
# ---------------------------------------------------------------------------

def test_valid_upload_is_accepted():
    df, errors = _validate_upload(_csv_upload(VALID_CSV))
    assert errors == []
    assert df is not None and len(df) == 2
    assert pd.api.types.is_datetime64_any_dtype(df["date"])


def test_upload_rejects_non_csv_extension():
    _, errors = _validate_upload(_csv_upload(VALID_CSV, name="feedback.txt"))
    assert any("CSV" in e for e in errors)


def test_upload_reports_missing_columns():
    _, errors = _validate_upload(_csv_upload("feedback_id,date\nFB-001,2026-01-01\n"))
    assert any("Missing required columns" in e for e in errors)


def test_upload_rejects_empty_file():
    header = ",".join(REQUIRED_UPLOAD_COLUMNS) + "\n"
    _, errors = _validate_upload(_csv_upload(header))
    assert any("no data rows" in e for e in errors)


def test_upload_reports_duplicate_ids():
    duplicated = VALID_CSV + "FB-001,2026-01-03,Sports Arena,Website,4,Repeat id\n"
    _, errors = _validate_upload(_csv_upload(duplicated))
    assert any("duplicate" in e.lower() for e in errors)


def test_upload_reports_null_values():
    with_null = (
        "feedback_id,date,asset,channel,rating,text\n"
        "FB-001,2026-01-01,Adventure Park,Website,5,\n"
    )
    _, errors = _validate_upload(_csv_upload(with_null))
    assert any("empty values" in e for e in errors)


def test_upload_returns_none_dataframe_when_invalid():
    df, errors = _validate_upload(_csv_upload("nope\n1\n"))
    assert df is None
    assert errors


# ---------------------------------------------------------------------------
# Shipped dataset integrity
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def daily():
    return load_asset_daily_metrics()


@pytest.fixture(scope="module")
def feedback():
    return load_guest_feedback()


def test_daily_metrics_load(daily):
    assert not daily.empty
    assert pd.api.types.is_datetime64_any_dtype(daily["date"])


def test_daily_metrics_cover_every_configured_asset(daily):
    assert set(daily["asset"].unique()) == set(ASSET_NAMES)


def test_feedback_channels_are_all_configured(feedback):
    assert set(feedback["channel"].unique()) <= set(CHANNELS)


def test_feedback_ratings_are_in_range(feedback):
    assert feedback["rating"].between(1, 5).all()


def test_feedback_ids_are_unique(feedback):
    assert not feedback["feedback_id"].duplicated().any()


def test_actions_reference_known_assets():
    actions = load_actions()
    assert not actions.empty
    assert set(actions["asset"].unique()) <= set(ASSET_NAMES)


def test_precomputed_insights_have_expected_shape():
    insights = load_precomputed_ai_insights()
    assert insights.get("executive_summary")
    assert isinstance(insights.get("priority_issues"), list)
    assert insights["priority_issues"]


def test_priority_issues_reference_known_assets():
    insights = load_precomputed_ai_insights()
    for issue in insights["priority_issues"]:
        assert issue["asset"] in ASSET_NAMES


# ---------------------------------------------------------------------------
# Targets must sit on the same scale as the data they are compared against
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "column,target",
    [
        ("csat", KPI_TARGETS.csat_target),
        ("nps", KPI_TARGETS.nps_target),
        ("revenue_per_guest", KPI_TARGETS.revenue_per_guest_target),
        ("b2c_conversion", KPI_TARGETS.conversion_rate_target),
        ("upsell_rate", KPI_TARGETS.upsell_attach_rate_target),
        ("queue_time_minutes", KPI_TARGETS.queue_time_minutes_target),
        ("training_compliance", KPI_TARGETS.training_compliance_target),
        ("operational_compliance", KPI_TARGETS.operational_readiness_target),
    ],
)
def test_target_is_on_the_same_scale_as_its_metric(daily, column, target):
    """A target outside the observed range makes its variance meaningless.

    ``conversion_rate_target`` was 4.8 against a metric ranging 51-79, which
    rendered a "+62.2pp vs target" badge in green on the executive dashboard.
    """
    low, high = daily[column].min(), daily[column].max()
    span = high - low
    assert low - span <= target <= high + span, (
        f"{column} target {target} is far outside observed range {low:.1f}-{high:.1f}"
    )

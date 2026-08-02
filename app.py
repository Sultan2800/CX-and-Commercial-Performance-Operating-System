"""CX & Commercial Performance Operating System.

From guest feedback to accountable operational action
and measurable commercial performance.

Entrypoint for Streamlit Community Cloud deployment.
"""

import json
import logging
from pathlib import Path

import pandas as pd
import streamlit as st

# Configure logging (no secrets in logs)
logging.basicConfig(level=logging.INFO, format="%(name)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

# Page config must be first Streamlit call
st.set_page_config(
    page_title="CX & Commercial Performance Operating System",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.config import ASSET_NAMES, CHANNELS  # noqa: E402
from src.pages.action_center import render_action_center  # noqa: E402
from src.pages.asset_deep_dive import render_asset_deep_dive  # noqa: E402
from src.pages.executive_overview import render_executive_overview  # noqa: E402
from src.pages.guest_voice import render_guest_voice  # noqa: E402
from src.pages.methodology import render_methodology  # noqa: E402
from src.pages.scenario_lab import render_scenario_lab  # noqa: E402
from src.ui.styles import get_custom_css  # noqa: E402

# Inject custom CSS
st.markdown(get_custom_css(), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).parent / "data"


@st.cache_data(show_spinner="Loading operational data...")
def load_daily_metrics() -> pd.DataFrame:
    path = DATA_DIR / "asset_daily_metrics.csv"
    if not path.exists():
        st.error(f"Data file not found: {path}")
        return pd.DataFrame()
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df.dropna(subset=["date"])


@st.cache_data(show_spinner="Loading guest feedback...")
def load_feedback() -> pd.DataFrame:
    path = DATA_DIR / "guest_feedback.csv"
    if not path.exists():
        st.error(f"Data file not found: {path}")
        return pd.DataFrame()
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    return df.dropna(subset=["date"])


@st.cache_data(show_spinner="Loading actions...")
def load_actions() -> pd.DataFrame:
    path = DATA_DIR / "actions.csv"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    if "due_date" in df.columns:
        df["due_date"] = pd.to_datetime(df["due_date"], errors="coerce")
    return df


@st.cache_data(show_spinner="Loading insights...")
def load_insights() -> dict:
    path = DATA_DIR / "precomputed_ai_insights.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# Load data
daily_df = load_daily_metrics()
feedback_df = load_feedback()
actions_df = load_actions()
insights = load_insights()

# ---------------------------------------------------------------------------
# Sidebar navigation and filters
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown(
        """
        <div style="padding: 0.5rem 0 1rem 0;">
            <h2 style="color: #f1f5f9; font-size: 1.1rem; margin-bottom: 0.2rem;">
                CX Operating System
            </h2>
            <span class="badge-synthetic">Synthetic operational data</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    page = st.radio(
        "Navigation",
        options=[
            "Executive Overview",
            "Asset Deep Dive",
            "Guest Voice & AI",
            "Actions & Accountability",
            "Scenario Lab",
            "Methodology & Governance",
        ],
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("### Filters")

    # Date filter
    if not daily_df.empty and "date" in daily_df.columns:
        min_date = daily_df["date"].min().date()
        max_date = daily_df["date"].max().date()
        date_range = st.date_input(
            "Date range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="global_date_range",
        )
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_date, end_date = date_range
        else:
            start_date, end_date = min_date, max_date
    else:
        start_date, end_date = None, None

    # Asset filter
    available_assets = sorted(daily_df["asset"].unique().tolist()) if not daily_df.empty else ASSET_NAMES
    selected_assets = st.multiselect("Assets", available_assets, default=available_assets, key="global_assets")

    # Channel filter
    available_channels = sorted(feedback_df["channel"].unique().tolist()) if not feedback_df.empty and "channel" in feedback_df.columns else CHANNELS
    selected_channels = st.multiselect("Channels", available_channels, default=available_channels, key="global_channels")

    # Data freshness
    if not daily_df.empty:
        last_date = daily_df["date"].max().strftime("%d %b %Y")
        st.markdown(f"<p style='color:#94a3b8; font-size:0.7rem;'>Data through: {last_date}</p>", unsafe_allow_html=True)

# Build filters dict
filters = {
    "date_range": (start_date, end_date) if start_date else None,
    "assets": selected_assets,
    "channels": selected_channels,
}

# ---------------------------------------------------------------------------
# Page routing
# ---------------------------------------------------------------------------

if page == "Executive Overview":
    render_executive_overview(daily_df, feedback_df, actions_df, insights, filters)

elif page == "Asset Deep Dive":
    render_asset_deep_dive(daily_df, feedback_df, actions_df, filters)

elif page == "Guest Voice & AI":
    render_guest_voice(feedback_df, filters, insights)

elif page == "Actions & Accountability":
    render_action_center(actions_df, daily_df, filters)

elif page == "Scenario Lab":
    render_scenario_lab(daily_df, filters)

elif page == "Methodology & Governance":
    render_methodology()

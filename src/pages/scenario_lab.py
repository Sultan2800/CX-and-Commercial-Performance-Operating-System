"""Scenario Lab page for CX & Commercial Performance Operating System.

Provides a deterministic scenario simulation engine with input sliders
for operational levers and projected impact calculations. No AI involved.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pandas as pd
import streamlit as st

from src.config import (
    ASSET_NAMES,
    CURRENCY_CODE,
    SCENARIO_BASE_VALUES,
    ScenarioBaseValues,
    format_currency,
)
from src.ui import charts
from src.ui.layout import render_page_header

# ---------------------------------------------------------------------------
# Scenario Engine (deterministic, no AI)
# ---------------------------------------------------------------------------

def _derive_base_values(
    daily_df: pd.DataFrame,
    asset: str,
    filters: dict[str, Any] | None = None,
) -> ScenarioBaseValues:
    """Build scenario baselines from the data actually in view.

    The hardcoded defaults in config describe a portfolio that does not match
    the loaded dataset, so the selected asset previously had no effect on any
    projection. Falls back to the configured defaults when data is missing.
    """
    if daily_df is None or daily_df.empty:
        return SCENARIO_BASE_VALUES

    df = daily_df.copy()
    filters = filters or {}
    if filters.get("date_range") and "date" in df.columns:
        start, end = filters["date_range"]
        df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]
    if asset != "All Assets" and "asset" in df.columns:
        df = df[df["asset"] == asset]

    if df.empty:
        return SCENARIO_BASE_VALUES

    n_days = max(int(df["date"].nunique()), 1)
    total_guests = float(df["guest_volume"].sum())
    monthly_guests = int(round(total_guests / n_days * 30))

    complaints = float(df["complaint_count"].sum()) if "complaint_count" in df.columns else 0.0
    complaint_rate = complaints / total_guests if total_guests > 0 else SCENARIO_BASE_VALUES.complaint_rate

    return replace(
        SCENARIO_BASE_VALUES,
        monthly_guests=monthly_guests,
        revenue_per_guest=round(float(df["revenue_per_guest"].mean()), 2),
        upsell_attach_rate=round(float(df["upsell_rate"].mean()) / 100, 4),
        digital_share=round(float(df["digital_sales_share"].mean()) / 100, 4),
        complaint_rate=round(complaint_rate, 4),
        avg_queue_minutes=round(float(df["queue_time_minutes"].mean()), 1),
        training_compliance=round(float(df["training_compliance"].mean()) / 100, 4),
        nps_current=round(float(df["nps"].mean()), 1),
    )


def _calculate_scenario(
    queue_time_change_pct: float,
    conversion_change_pct: float,
    upsell_change_pct: float,
    digital_share_change_pct: float,
    complaint_resolution_change_pct: float,
    training_compliance_change_pct: float,
    base: ScenarioBaseValues | None = None,
) -> dict[str, Any]:
    """Calculate deterministic scenario outcomes.

    All inputs are percentage changes from baseline.
    Returns projected impacts with benefit attribution by lever.

    Assumptions (documented on page):
    - Queue time reduction improves conversion by 0.3pp per 10% queue reduction
    - Conversion uplift directly increases revenue proportionally
    - Upsell rate increases revenue by avg upsell value (SAR 8) per incremental attach
    - Digital share increase reduces cost-to-serve by SAR 0.50 per shifted guest
    - Complaint resolution improvement reduces churn (1pp improvement = 0.1pp NPS gain)
    - Training compliance correlates with 0.5pp CSAT per 5pp compliance gain
    """
    base = base or SCENARIO_BASE_VALUES

    # --- Revenue impact from conversion change ---
    conversion_multiplier = 1 + (conversion_change_pct / 100)
    current_conversion_revenue = base.monthly_guests * base.revenue_per_guest
    conversion_uplift = current_conversion_revenue * (conversion_multiplier - 1) * 0.15
    # 15% of revenue is attributable to conversion pathway

    # --- Revenue impact from upsell change ---
    avg_upsell_value = 8.0  # SAR per incremental upsell
    new_upsell_rate = base.upsell_attach_rate * (1 + upsell_change_pct / 100)
    incremental_upsells = base.monthly_guests * (new_upsell_rate - base.upsell_attach_rate)
    upsell_uplift = incremental_upsells * avg_upsell_value

    # --- Revenue impact from digital share ---
    cost_saving_per_guest = 0.50  # SAR
    new_digital_share = base.digital_share * (1 + digital_share_change_pct / 100)
    incremental_digital = base.monthly_guests * (new_digital_share - base.digital_share)
    digital_uplift = incremental_digital * cost_saving_per_guest

    # --- Queue time impact on conversion (indirect revenue) ---
    # 10% queue reduction -> 0.3pp conversion improvement -> revenue gain
    queue_conversion_boost = (queue_time_change_pct / -10) * 0.003  # negative queue = improvement
    queue_revenue_uplift = base.monthly_guests * base.revenue_per_guest * queue_conversion_boost * 0.15

    # --- Complaint resolution impact ---
    # Assume 3.5% complaint rate, better resolution retains guests
    complaint_retained_value = 45.0  # SAR lifetime value per retained guest
    current_complaints = base.monthly_guests * base.complaint_rate
    resolution_improvement = complaint_resolution_change_pct / 100
    retained_guests = current_complaints * resolution_improvement * 0.3  # 30% of improved resolution = retained
    complaint_uplift = retained_guests * complaint_retained_value / 12  # monthly share

    # --- Training compliance impact (indirect via CSAT -> loyalty) ---
    # 5pp training compliance gain -> 0.5pp CSAT -> small revenue retention
    csat_gain_from_training = (training_compliance_change_pct / 5) * 0.5
    training_revenue_impact = base.monthly_guests * 0.002 * csat_gain_from_training  # SAR 0.002 per guest per CSAT pp

    # --- Totals ---
    total_revenue_uplift = (
        conversion_uplift + upsell_uplift + digital_uplift
        + queue_revenue_uplift + complaint_uplift + training_revenue_impact
    )

    projected_rpg = base.revenue_per_guest + (total_revenue_uplift / base.monthly_guests)

    # NPS movement estimate
    nps_from_queue = (queue_time_change_pct / -10) * 0.8  # better queue = NPS gain
    nps_from_complaints = (complaint_resolution_change_pct / 10) * 1.2
    nps_from_training = (training_compliance_change_pct / 5) * 0.3
    indicative_nps = nps_from_queue + nps_from_complaints + nps_from_training

    # Complaint reduction estimate
    complaint_reduction = complaint_resolution_change_pct * 0.4  # 40% effectiveness

    # Operational capacity
    # Queue reduction frees capacity, training increases throughput
    capacity_from_queue = (queue_time_change_pct / -10) * 2.0  # % capacity freed
    capacity_from_digital = (digital_share_change_pct / 10) * 1.5
    operational_capacity = capacity_from_queue + capacity_from_digital

    benefit_by_lever = {
        "Conversion": conversion_uplift,
        "Upsell": upsell_uplift,
        "Digital Share": digital_uplift,
        "Queue Optimisation": queue_revenue_uplift,
        "Complaint Resolution": complaint_uplift,
        "Training Compliance": training_revenue_impact,
    }

    return {
        "projected_monthly_revenue_uplift": total_revenue_uplift,
        "projected_revenue_per_guest": projected_rpg,
        "indicative_nps_movement": indicative_nps,
        "indicative_complaint_reduction": complaint_reduction,
        "operational_capacity_impact": operational_capacity,
        "benefit_by_lever": benefit_by_lever,
    }


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_scenario_lab(
    daily_df: pd.DataFrame,
    filters: dict[str, Any],
) -> None:
    """Render the Scenario Lab page."""

    render_page_header(
        "Scenario Lab",
        "Deterministic what-if modelling of operational levers - no AI involved",
    )

    st.markdown(
        "> **Illustrative scenario estimate.** "
        "Results are directional indicators, not predictions. "
        "All calculations use documented formulas with fixed coefficients."
    )

    # ------------------------------------------------------------------
    # Asset Selector - drives the baseline the scenario is applied to
    # ------------------------------------------------------------------
    available = [a for a in ASSET_NAMES if a in (filters.get("assets") or ASSET_NAMES)]
    selected_asset = st.selectbox(
        "Baseline asset",
        options=["All Assets"] + available,
        index=0,
        key="scenario_asset_selector",
        help="Scenario baselines are recalculated from this asset's actual data.",
    )

    base = _derive_base_values(daily_df, selected_asset, filters)

    baseline_cols = st.columns(4)
    baseline_cols[0].metric("Baseline monthly guests", f"{base.monthly_guests:,}")
    baseline_cols[1].metric(
        "Baseline revenue/guest", format_currency(base.revenue_per_guest, 2)
    )
    baseline_cols[2].metric("Baseline upsell attach", f"{base.upsell_attach_rate * 100:.1f}%")
    baseline_cols[3].metric("Baseline NPS", f"{base.nps_current:.0f}")
    st.caption(
        f"Derived from the loaded data for **{selected_asset}** within the "
        "sidebar date range."
    )

    st.divider()

    # ------------------------------------------------------------------
    # Input Sliders
    # ------------------------------------------------------------------
    st.subheader("Scenario Levers")

    slider_cols = st.columns(2)

    with slider_cols[0]:
        queue_time_change = st.slider(
            "Queue Time Change",
            min_value=-50, max_value=50, value=0, step=5,
            format="%d%%",
            help="Negative = improvement (shorter queues)",
            key="scenario_queue_time",
        )

        conversion_change = st.slider(
            "B2C Conversion Change",
            min_value=-20, max_value=30, value=0, step=2,
            format="%d%%",
            key="scenario_conversion",
        )

        upsell_change = st.slider(
            "Upsell Rate Change",
            min_value=-20, max_value=30, value=0, step=2,
            format="%d%%",
            key="scenario_upsell",
        )

    with slider_cols[1]:
        digital_share_change = st.slider(
            "Digital Sales Share Change",
            min_value=-20, max_value=30, value=0, step=2,
            format="%d%%",
            key="scenario_digital",
        )

        complaint_resolution_change = st.slider(
            "Complaint Resolution Rate Change",
            min_value=-30, max_value=30, value=0, step=5,
            format="%d%%",
            key="scenario_complaints",
        )

        training_compliance_change = st.slider(
            "Training Compliance Change",
            min_value=-20, max_value=20, value=0, step=2,
            format="%d%%",
            key="scenario_training",
        )

    st.divider()

    # ------------------------------------------------------------------
    # Calculate & Reset Buttons
    # ------------------------------------------------------------------
    btn_cols = st.columns([2, 1, 4])

    with btn_cols[0]:
        calculate_pressed = st.button(
            "Calculate Scenario",
            type="primary",
            key="scenario_calculate_btn",
        )

    with btn_cols[1]:
        reset_pressed = st.button(
            "Reset",
            key="scenario_reset_btn",
        )

    if reset_pressed:
        # Clear scenario results
        st.session_state.pop("scenario_results", None)
        st.rerun()

    # ------------------------------------------------------------------
    # Results
    # ------------------------------------------------------------------
    if calculate_pressed:
        results = _calculate_scenario(
            queue_time_change_pct=queue_time_change,
            conversion_change_pct=conversion_change,
            upsell_change_pct=upsell_change,
            digital_share_change_pct=digital_share_change,
            complaint_resolution_change_pct=complaint_resolution_change,
            training_compliance_change_pct=training_compliance_change,
            base=base,
        )
        results["asset"] = selected_asset
        results["baseline_revenue_per_guest"] = base.revenue_per_guest
        st.session_state["scenario_results"] = results

    results = st.session_state.get("scenario_results", None)

    if results:
        st.subheader("Projected Impact")

        result_cols = st.columns(3)

        with result_cols[0]:
            uplift = results["projected_monthly_revenue_uplift"]
            st.metric(
                "Projected Monthly Revenue Uplift",
                format_currency(uplift),
                delta=f"{uplift:+,.0f}",
            )

        with result_cols[1]:
            rpg = results["projected_revenue_per_guest"]
            baseline_rpg = results.get(
                "baseline_revenue_per_guest", SCENARIO_BASE_VALUES.revenue_per_guest
            )
            st.metric(
                "Projected Revenue per Guest",
                format_currency(rpg, 2),
                delta=f"{rpg - baseline_rpg:+.2f}",
            )

        with result_cols[2]:
            nps = results["indicative_nps_movement"]
            st.metric(
                "Indicative NPS Movement",
                f"{nps:+.1f} pts",
            )

        result_cols2 = st.columns(3)

        with result_cols2[0]:
            complaint_red = results["indicative_complaint_reduction"]
            st.metric(
                "Indicative Complaint Reduction",
                f"{complaint_red:+.1f}%",
            )

        with result_cols2[1]:
            capacity = results["operational_capacity_impact"]
            st.metric(
                "Operational Capacity Impact",
                f"{capacity:+.1f}%",
            )

        with result_cols2[2]:
            st.metric("Baseline Asset", results.get("asset", selected_asset))

        st.divider()

        # Benefit by Lever waterfall chart
        st.subheader("Benefit by Lever")

        benefit_data = results["benefit_by_lever"]
        charts.show(charts.chart_waterfall(benefit_data, currency=CURRENCY_CODE))

        total_benefit = sum(benefit_data.values())
        st.markdown(
            f"**Total projected monthly benefit: "
            f"{format_currency(total_benefit)}**"
        )

    st.divider()

    # ------------------------------------------------------------------
    # Documented Assumptions
    # ------------------------------------------------------------------
    st.subheader("Scenario Assumptions")

    c = CURRENCY_CODE + " "
    st.markdown(f"""
    The following assumptions underpin all scenario calculations. They are
    illustrative and based on synthetic coefficient estimates:

    | Lever | Assumption |
    |-------|-----------|
    | Queue Time | 10% queue reduction improves conversion by 0.3pp; contributes 0.8 NPS pts per 10% improvement |
    | B2C Conversion | Revenue attributable to conversion pathway estimated at 15% of total |
    | Upsell Rate | Average incremental upsell value: {c}8 per attach |
    | Digital Share | Cost-to-serve reduction: {c}0.50 per guest shifted to digital |
    | Complaint Resolution | 30% of guests with improved resolution are retained; {c}45 lifetime value; 1pp resolution = 0.12 NPS pts |
    | Training Compliance | 5pp compliance gain correlates with 0.5pp CSAT improvement |

    **Baseline values for {selected_asset}** (derived from the loaded data, not hardcoded):

    | Baseline | Value |
    |----------|-------|
    | Monthly guests | {base.monthly_guests:,} |
    | Revenue per guest | {c}{base.revenue_per_guest:.2f} |
    | Upsell attach rate | {base.upsell_attach_rate * 100:.1f}% |
    | Digital share | {base.digital_share * 100:.1f}% |
    | Complaint rate | {base.complaint_rate * 100:.2f}% |
    | Average queue time | {base.avg_queue_minutes:.1f} min |
    | Training compliance | {base.training_compliance * 100:.1f}% |
    | NPS | {base.nps_current:.0f} |
    """)

    st.warning(
        "These are synthetic assumptions for demonstration purposes. "
        "In a production environment, coefficients would be calibrated from "
        "historical data and subject to regular validation."
    )

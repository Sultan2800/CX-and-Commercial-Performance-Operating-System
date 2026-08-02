"""Generate deterministic synthetic data for the CX Operating System.

Uses a fixed random seed (42) for reproducibility.
All data is fictional - no real people, companies, or venues.
"""

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

DATA_DIR = Path(__file__).parent.parent / "data"

ASSETS = [
    "Adventure Park",
    "Aquatic Park",
    "Sports Arena",
    "Entertainment District",
    "Motorsport Venue",
]

CHANNELS = [
    "Post-visit survey",
    "Mobile application",
    "Website",
    "Frontline report",
    "Contact center",
    "Social feedback",
]

JOURNEY_STAGES = [
    "Discovery",
    "Ticket search",
    "Checkout",
    "Arrival",
    "Entry",
    "In-asset experience",
    "Food and retail",
    "Upgrade and upsell",
    "Exit",
    "Post-visit support",
]

THEMES = [
    "queue_management",
    "ticket_scanning",
    "staff_service",
    "cleanliness",
    "value_for_money",
    "food_quality",
    "ride_experience",
    "digital_experience",
    "safety",
    "accessibility",
    "entertainment_quality",
    "facility_maintenance",
]

OWNERS = [
    "Head of Operations",
    "CX Manager",
    "Digital Lead",
    "Training Manager",
    "Commercial Director",
    "Facilities Manager",
]


def generate_daily_metrics() -> pd.DataFrame:
    """Generate 12 weeks of daily metrics for all assets."""
    start_date = pd.Timestamp("2025-11-01")
    dates = pd.date_range(start_date, periods=84, freq="D")
    rows = []

    for date in dates:
        day_idx = (date - start_date).days
        is_weekend = date.dayofweek >= 5
        week_num = day_idx // 7

        for asset in ASSETS:
            base = _asset_base_metrics(asset)
            # Apply time-based trends
            trend = _asset_trend(asset, week_num, day_idx)
            # Apply day-of-week effects
            dow_factor = 1.2 if is_weekend else 1.0
            noise = rng.normal(0, 1)

            guest_volume = int(base["guest_volume"] * dow_factor * trend["volume_mult"] + noise * 200)
            guest_volume = max(500, guest_volume)

            csat = base["csat"] + trend["csat_delta"] + noise * 1.5
            csat = np.clip(csat, 55, 98)

            nps = base["nps"] + trend["nps_delta"] + noise * 2
            nps = np.clip(nps, 5, 65)

            conversion = base["b2c_conversion"] + trend["conv_delta"] + rng.normal(0, 1.5)
            conversion = np.clip(conversion, 40, 85)

            upsell = base["upsell_rate"] + trend["upsell_delta"] + rng.normal(0, 1)
            upsell = np.clip(upsell, 12, 40)

            digital = base["digital_sales_share"] + trend["digital_delta"] + rng.normal(0, 1.2)
            digital = np.clip(digital, 35, 80)

            rev_per_guest = base["revenue_per_guest"] + trend["rev_delta"] + rng.normal(0, 2)
            rev_per_guest = np.clip(rev_per_guest, 40, 110)

            queue = base["queue_time"] + trend["queue_delta"] + rng.normal(0, 1.5)
            queue = np.clip(queue, 3, 35)

            complaints = int(base["complaint_count"] * trend["complaint_mult"] + rng.normal(0, 2))
            complaints = max(0, complaints)

            complaint_sla = base["complaint_sla"] + trend["sla_delta"] + rng.normal(0, 2)
            complaint_sla = np.clip(complaint_sla, 55, 99)

            ops_compliance = base["operational_compliance"] + trend["ops_delta"] + rng.normal(0, 1.5)
            ops_compliance = np.clip(ops_compliance, 60, 99)

            training = base["training_compliance"] + trend["training_delta"] + rng.normal(0, 1)
            training = np.clip(training, 65, 99)

            fcr = base["fcr"] + trend["fcr_delta"] + rng.normal(0, 2)
            fcr = np.clip(fcr, 60, 96)

            repeat_complaint = base["repeat_complaint_rate"] + trend["repeat_delta"] + rng.normal(0, 1)
            repeat_complaint = np.clip(repeat_complaint, 3, 30)

            rows.append({
                "date": date.strftime("%Y-%m-%d"),
                "asset": asset,
                "guest_volume": guest_volume,
                "csat": round(csat, 1),
                "nps": round(nps, 0),
                "b2c_conversion": round(conversion, 1),
                "upsell_rate": round(upsell, 1),
                "digital_sales_share": round(digital, 1),
                "revenue_per_guest": round(rev_per_guest, 2),
                "queue_time_minutes": round(queue, 1),
                "complaint_count": complaints,
                "complaint_sla_compliance": round(complaint_sla, 1),
                "operational_compliance": round(ops_compliance, 1),
                "training_compliance": round(training, 1),
                "first_contact_resolution": round(fcr, 1),
                "repeat_complaint_rate": round(repeat_complaint, 1),
            })

    return pd.DataFrame(rows)


def _asset_base_metrics(asset: str) -> dict:
    """Return base metric values for each asset."""
    profiles = {
        "Adventure Park": {
            "guest_volume": 4500, "csat": 82, "nps": 42, "b2c_conversion": 72,
            "upsell_rate": 30, "digital_sales_share": 65, "revenue_per_guest": 78,
            "queue_time": 10, "complaint_count": 8, "complaint_sla": 91,
            "operational_compliance": 93, "training_compliance": 92, "fcr": 87,
            "repeat_complaint_rate": 8,
        },
        "Aquatic Park": {
            "guest_volume": 3800, "csat": 72, "nps": 30, "b2c_conversion": 58,
            "upsell_rate": 20, "digital_sales_share": 52, "revenue_per_guest": 58,
            "queue_time": 14, "complaint_count": 15, "complaint_sla": 78,
            "operational_compliance": 79, "training_compliance": 80, "fcr": 72,
            "repeat_complaint_rate": 18,
        },
        "Sports Arena": {
            "guest_volume": 3200, "csat": 80, "nps": 40, "b2c_conversion": 68,
            "upsell_rate": 26, "digital_sales_share": 60, "revenue_per_guest": 72,
            "queue_time": 9, "complaint_count": 6, "complaint_sla": 88,
            "operational_compliance": 90, "training_compliance": 91, "fcr": 85,
            "repeat_complaint_rate": 9,
        },
        "Entertainment District": {
            "guest_volume": 5200, "csat": 84, "nps": 44, "b2c_conversion": 74,
            "upsell_rate": 32, "digital_sales_share": 68, "revenue_per_guest": 82,
            "queue_time": 8, "complaint_count": 7, "complaint_sla": 92,
            "operational_compliance": 94, "training_compliance": 93, "fcr": 88,
            "repeat_complaint_rate": 7,
        },
        "Motorsport Venue": {
            "guest_volume": 2800, "csat": 78, "nps": 36, "b2c_conversion": 64,
            "upsell_rate": 24, "digital_sales_share": 55, "revenue_per_guest": 85,
            "queue_time": 11, "complaint_count": 9, "complaint_sla": 85,
            "operational_compliance": 88, "training_compliance": 87, "fcr": 82,
            "repeat_complaint_rate": 11,
        },
    }
    return profiles[asset]


def _asset_trend(asset: str, week: int, day: int) -> dict:
    """Return trend adjustments by asset over time."""
    if asset == "Aquatic Park":
        # Deliberate deterioration
        return {
            "volume_mult": 1.0 + week * 0.01,
            "csat_delta": -week * 0.8,
            "nps_delta": -week * 1.0,
            "conv_delta": -week * 0.3,
            "upsell_delta": -week * 0.2,
            "digital_delta": -week * 0.1,
            "rev_delta": -week * 0.5,
            "queue_delta": week * 1.0,
            "complaint_mult": 1.0 + week * 0.08,
            "sla_delta": -week * 1.2,
            "ops_delta": -week * 0.6,
            "training_delta": -week * 0.3,
            "fcr_delta": -week * 0.5,
            "repeat_delta": week * 0.6,
        }
    elif asset == "Entertainment District":
        # Slight improvement
        return {
            "volume_mult": 1.0 + week * 0.005,
            "csat_delta": week * 0.2,
            "nps_delta": week * 0.15,
            "conv_delta": week * 0.1,
            "upsell_delta": week * 0.1,
            "digital_delta": week * 0.15,
            "rev_delta": week * 0.2,
            "queue_delta": -week * 0.1,
            "complaint_mult": 1.0 - week * 0.01,
            "sla_delta": week * 0.2,
            "ops_delta": week * 0.1,
            "training_delta": week * 0.1,
            "fcr_delta": week * 0.1,
            "repeat_delta": -week * 0.1,
        }
    elif asset == "Motorsport Venue":
        # Weekend spikes with some volatility
        return {
            "volume_mult": 1.0,
            "csat_delta": rng.normal(0, 1),
            "nps_delta": rng.normal(0, 1.5),
            "conv_delta": rng.normal(0, 1),
            "upsell_delta": rng.normal(0, 0.5),
            "digital_delta": 0,
            "rev_delta": rng.normal(0, 2),
            "queue_delta": rng.normal(0, 1),
            "complaint_mult": 1.0,
            "sla_delta": rng.normal(0, 1),
            "ops_delta": rng.normal(0, 1),
            "training_delta": 0,
            "fcr_delta": 0,
            "repeat_delta": rng.normal(0, 0.5),
        }
    else:
        # Stable with minor noise
        return {
            "volume_mult": 1.0,
            "csat_delta": rng.normal(0, 0.5),
            "nps_delta": rng.normal(0, 0.5),
            "conv_delta": rng.normal(0, 0.3),
            "upsell_delta": rng.normal(0, 0.3),
            "digital_delta": rng.normal(0, 0.2),
            "rev_delta": rng.normal(0, 0.5),
            "queue_delta": rng.normal(0, 0.3),
            "complaint_mult": 1.0,
            "sla_delta": rng.normal(0, 0.5),
            "ops_delta": rng.normal(0, 0.3),
            "training_delta": rng.normal(0, 0.3),
            "fcr_delta": rng.normal(0, 0.3),
            "repeat_delta": rng.normal(0, 0.2),
        }


# Feedback text templates
POSITIVE_TEXTS = [
    "Really enjoyed our visit today. The {feature} was excellent.",
    "Great experience overall. Staff were helpful and {feature} was well managed.",
    "Would definitely come back. The {feature} exceeded expectations.",
    "Fantastic day out. Everything was clean and {feature} was brilliant.",
    "Love the {feature}. Made the whole visit worthwhile.",
    "Impressive {feature}. Much better than I expected.",
    "The family had an amazing time. {feature} was the highlight.",
    "Smooth experience from start to finish. {feature} stood out.",
    "Five stars for {feature}. Keep up the good work.",
    "Pleasantly surprised by {feature}. Will recommend to friends.",
]

NEUTRAL_TEXTS = [
    "Average experience. The {feature} was okay but nothing special.",
    "It was fine. {feature} could be improved but acceptable.",
    "Not bad, not great. {feature} met basic expectations.",
    "Decent visit. {feature} was standard for this type of venue.",
    "Reasonable overall. {feature} needs a bit of attention.",
]

NEGATIVE_TEXTS = [
    "Disappointed with {feature}. Expected much better.",
    "The {feature} let the whole visit down. Frustrating experience.",
    "{feature} was poor. Waited too long and felt ignored.",
    "Would not recommend based on {feature}. Below standard.",
    "Unhappy with {feature}. Management needs to address this.",
    "{feature} ruined our day. Very poor planning.",
    "Shocking {feature}. Never experienced anything like it.",
    "Terrible {feature}. Staff seemed overwhelmed and unhelpful.",
]

# Aquatic Park specific negative texts (queue and scanning focused)
AQUATIC_QUEUE_TEXTS = [
    "Waited over 25 minutes just to get through the gate. Unacceptable for the price we paid.",
    "The entry queue was absolutely ridiculous. Children were getting restless and upset.",
    "Queue management is non-existent here. No staff directing, no communication on wait times.",
    "Spent more time queuing than actually enjoying the park. Entry took forever.",
    "The queue snaked around three times. At least 20 minute wait with no shade.",
    "Entry process needs a complete overhaul. Far too slow for the volume of guests.",
    "Arrived at opening time and still waited 15 minutes to get in. Poor flow management.",
    "Queue was backed up to the car park. No fast-track option, no apology, nothing.",
    "The sheer length of the queue put us off before we even got inside.",
    "Took nearly half an hour from joining the queue to entering. Kids were crying.",
]

AQUATIC_SCANNING_TEXTS = [
    "Ticket scanner kept failing. Had to restart the whole process three times.",
    "The scanning equipment is clearly broken. Staff had to manually enter every ticket.",
    "QR code wouldn't scan. Tried four different staff members before it worked.",
    "Ticket scanning was painfully slow. The machines need replacing urgently.",
    "Scanner rejected my valid ticket twice. Very stressful with kids waiting.",
    "Entry scanners are unreliable. Watched multiple families have issues before us.",
    "Electronic gates crashed while I was going through. Had to wait for a reset.",
    "Scanning technology is outdated and unreliable. Causing massive bottlenecks.",
    "My mobile ticket wouldn't scan despite working fine at other venues.",
    "Staff struggled with the scanner for five minutes before letting us through manually.",
]

AQUATIC_CHECKOUT_TEXTS = [
    "Website kept crashing during payment. Took three attempts to book.",
    "Checkout process froze twice. Nearly gave up and went elsewhere.",
    "Payment page timed out after I entered all my details. Had to start over.",
    "The booking system is slow and unreliable. Needs significant investment.",
    "Couldn't complete my booking on mobile. Desktop worked but only just.",
    "Error messages during checkout with no explanation. Very frustrating.",
    "Lost my basket twice during checkout. The website is not fit for purpose.",
]

AQUATIC_STAFF_TEXTS = [
    "Nobody seemed to care about the queue length. Staff were just standing around.",
    "Asked for help with the scanner and was told to wait. No urgency from anyone.",
    "Staff at entry looked bored while guests were visibly frustrated.",
    "No proactive communication from staff about wait times or issues.",
    "Entry team seemed understaffed and overwhelmed. No manager visible.",
]

FEATURE_OPTIONS = {
    "queue_management": ["queue times", "waiting experience", "flow management", "queue organization"],
    "ticket_scanning": ["ticket scanning", "entry technology", "gate scanning", "digital ticket process"],
    "staff_service": ["staff service", "team helpfulness", "staff attitude", "customer service"],
    "cleanliness": ["cleanliness", "tidiness", "hygiene standards", "facility cleanliness"],
    "value_for_money": ["value for money", "pricing", "what you get for the price", "cost"],
    "food_quality": ["food quality", "dining options", "restaurant experience", "food and drink"],
    "ride_experience": ["ride experience", "attractions", "main activities", "entertainment offerings"],
    "digital_experience": ["digital experience", "app functionality", "online booking", "website experience"],
    "safety": ["safety measures", "safety standards", "security presence", "safety protocols"],
    "accessibility": ["accessibility", "disabled access", "inclusive facilities", "accessibility features"],
    "entertainment_quality": ["entertainment quality", "shows", "performances", "live entertainment"],
    "facility_maintenance": ["facility condition", "maintenance standards", "equipment condition", "infrastructure"],
}


def generate_feedback() -> pd.DataFrame:
    """Generate 400+ synthetic feedback records."""
    rows = []
    feedback_id_counter = 1000
    start_date = pd.Timestamp("2025-11-01")

    for day_offset in range(84):
        date = start_date + pd.Timedelta(days=day_offset)
        week = day_offset // 7

        # Generate feedback per asset per day
        for asset in ASSETS:
            if asset == "Aquatic Park":
                daily_count = rng.integers(3, 7)
            elif asset in ["Adventure Park", "Entertainment District"]:
                daily_count = rng.integers(2, 5)
            else:
                daily_count = rng.integers(1, 4)

            for _ in range(daily_count):
                feedback_id_counter += 1
                fid = f"FB-{feedback_id_counter:05d}"
                channel = rng.choice(CHANNELS)

                if asset == "Aquatic Park":
                    # Heavily weighted toward negative, especially queue/scanning
                    sentiment, rating, theme, journey_stage, text = _aquatic_feedback(week, date)
                else:
                    sentiment, rating, theme, journey_stage, text = _normal_feedback(asset)

                rows.append({
                    "feedback_id": fid,
                    "date": date.strftime("%Y-%m-%d"),
                    "asset": asset,
                    "channel": channel,
                    "rating": rating,
                    "text": text,
                    "journey_stage": journey_stage,
                    "sentiment": sentiment,
                    "theme": theme,
                })

    return pd.DataFrame(rows)


def _aquatic_feedback(week: int, date) -> tuple:
    """Generate feedback for Aquatic Park with deteriorating trend."""
    # As weeks progress, more negative feedback
    negative_prob = min(0.75, 0.45 + week * 0.03)

    roll = rng.random()
    if roll < negative_prob:
        # Negative feedback, weighted toward queue/scanning
        theme_roll = rng.random()
        if theme_roll < 0.35:
            theme = "queue_management"
            journey_stage = rng.choice(["Entry", "Arrival"])
            text = rng.choice(AQUATIC_QUEUE_TEXTS)
            rating = rng.integers(1, 3)
            sentiment = "very_negative" if rating == 1 else "negative"
        elif theme_roll < 0.60:
            theme = "ticket_scanning"
            journey_stage = "Entry"
            text = rng.choice(AQUATIC_SCANNING_TEXTS)
            rating = rng.integers(1, 3)
            sentiment = "negative"
        elif theme_roll < 0.75:
            theme = "digital_experience"
            journey_stage = rng.choice(["Checkout", "Ticket search"])
            text = rng.choice(AQUATIC_CHECKOUT_TEXTS)
            rating = rng.integers(2, 4)
            sentiment = "negative"
        elif theme_roll < 0.85:
            theme = "staff_service"
            journey_stage = rng.choice(["Entry", "In-asset experience"])
            text = rng.choice(AQUATIC_STAFF_TEXTS)
            rating = rng.integers(2, 3)
            sentiment = "negative"
        else:
            theme = rng.choice(["value_for_money", "facility_maintenance", "food_quality"])
            journey_stage = rng.choice(JOURNEY_STAGES)
            feature = rng.choice(FEATURE_OPTIONS[theme])
            text = rng.choice(NEGATIVE_TEXTS).format(feature=feature)
            rating = rng.integers(2, 4)
            sentiment = "negative"
    elif roll < negative_prob + 0.15:
        # Neutral
        theme = rng.choice(THEMES)
        journey_stage = rng.choice(JOURNEY_STAGES)
        feature = rng.choice(FEATURE_OPTIONS[theme])
        text = rng.choice(NEUTRAL_TEXTS).format(feature=feature)
        rating = 3
        sentiment = "neutral"
    else:
        # Positive (less common for Aquatic Park)
        theme = rng.choice(["ride_experience", "entertainment_quality", "staff_service"])
        journey_stage = rng.choice(["In-asset experience", "Food and retail"])
        feature = rng.choice(FEATURE_OPTIONS[theme])
        text = rng.choice(POSITIVE_TEXTS).format(feature=feature)
        rating = rng.integers(4, 6)
        sentiment = "positive"

    return sentiment, int(rating), theme, journey_stage, text


def _normal_feedback(asset: str) -> tuple:
    """Generate feedback for non-Aquatic assets."""
    # Mostly positive/neutral
    roll = rng.random()
    if roll < 0.55:
        sentiment = "positive"
        rating = int(rng.integers(4, 6))
        theme = rng.choice(THEMES)
        journey_stage = rng.choice(JOURNEY_STAGES)
        feature = rng.choice(FEATURE_OPTIONS[theme])
        text = rng.choice(POSITIVE_TEXTS).format(feature=feature)
    elif roll < 0.80:
        sentiment = "neutral"
        rating = 3
        theme = rng.choice(THEMES)
        journey_stage = rng.choice(JOURNEY_STAGES)
        feature = rng.choice(FEATURE_OPTIONS[theme])
        text = rng.choice(NEUTRAL_TEXTS).format(feature=feature)
    else:
        sentiment = "negative"
        rating = int(rng.integers(1, 3))
        theme = rng.choice(THEMES)
        journey_stage = rng.choice(JOURNEY_STAGES)
        feature = rng.choice(FEATURE_OPTIONS[theme])
        text = rng.choice(NEGATIVE_TEXTS).format(feature=feature)

    return sentiment, rating, theme, journey_stage, text


def generate_actions() -> pd.DataFrame:
    """Generate 22 synthetic actions."""
    actions = [
        {"action_id": "ACT-001", "issue": "Implement queue time display boards at entry", "asset": "Aquatic Park", "source": "AI Finding: Queue deterioration", "owner": "Head of Operations", "priority": "Critical", "status": "Overdue", "due_date": "2026-01-10", "days_open": 35, "expected_impact": "Reduce perceived wait time by 20%", "benefit_value": 85000, "kpi_affected": "CSAT, NPS", "review_status": "Approved"},
        {"action_id": "ACT-002", "issue": "Replace ticket scanning hardware at main gate", "asset": "Aquatic Park", "source": "AI Finding: Scanning failures", "owner": "Digital Lead", "priority": "Critical", "status": "In Progress", "due_date": "2026-01-20", "days_open": 28, "expected_impact": "Reduce entry time by 40%", "benefit_value": 120000, "kpi_affected": "Queue Time, CSAT", "review_status": "Approved"},
        {"action_id": "ACT-003", "issue": "Deploy additional entry staff during peak hours", "asset": "Aquatic Park", "source": "Operational Review", "owner": "Head of Operations", "priority": "High", "status": "Assigned", "due_date": "2026-01-25", "days_open": 20, "expected_impact": "Reduce queue time by 30%", "benefit_value": 65000, "kpi_affected": "Queue Time", "review_status": "Approved"},
        {"action_id": "ACT-004", "issue": "Rebuild checkout payment flow for mobile", "asset": "Aquatic Park", "source": "AI Finding: Checkout abandonment", "owner": "Digital Lead", "priority": "High", "status": "In Progress", "due_date": "2026-02-01", "days_open": 18, "expected_impact": "Increase conversion by 8pp", "benefit_value": 95000, "kpi_affected": "B2C Conversion", "review_status": "Approved"},
        {"action_id": "ACT-005", "issue": "Launch guest communication on wait times", "asset": "Aquatic Park", "source": "CX Review", "owner": "CX Manager", "priority": "High", "status": "Overdue", "due_date": "2026-01-12", "days_open": 32, "expected_impact": "Improve perceived experience", "benefit_value": 45000, "kpi_affected": "CSAT", "review_status": "Approved"},
        {"action_id": "ACT-006", "issue": "Staff refresher training on queue management", "asset": "Aquatic Park", "source": "Training Audit", "owner": "Training Manager", "priority": "Medium", "status": "Assigned", "due_date": "2026-02-05", "days_open": 14, "expected_impact": "Improve staff responsiveness", "benefit_value": 30000, "kpi_affected": "Training Compliance", "review_status": "Approved"},
        {"action_id": "ACT-007", "issue": "Implement upsell prompts at digital checkout", "asset": "Aquatic Park", "source": "Commercial Review", "owner": "Commercial Director", "priority": "Medium", "status": "Assigned", "due_date": "2026-02-10", "days_open": 10, "expected_impact": "Increase upsell by 5pp", "benefit_value": 55000, "kpi_affected": "Upsell Rate", "review_status": "Approved"},
        {"action_id": "ACT-008", "issue": "Upgrade ride safety inspection schedule", "asset": "Adventure Park", "source": "Safety Audit", "owner": "Head of Operations", "priority": "High", "status": "Implemented", "due_date": "2025-12-15", "days_open": 45, "expected_impact": "Maintain safety compliance", "benefit_value": 25000, "kpi_affected": "Operational Compliance", "review_status": "Verified"},
        {"action_id": "ACT-009", "issue": "Refresh food court menu and pricing", "asset": "Adventure Park", "source": "Guest Feedback", "owner": "Commercial Director", "priority": "Medium", "status": "In Progress", "due_date": "2026-01-30", "days_open": 22, "expected_impact": "Increase F&B revenue by 10%", "benefit_value": 40000, "kpi_affected": "Revenue per Guest", "review_status": "Approved"},
        {"action_id": "ACT-010", "issue": "Install additional shade structures at queue areas", "asset": "Sports Arena", "source": "Guest Feedback", "owner": "Facilities Manager", "priority": "Medium", "status": "Assigned", "due_date": "2026-02-15", "days_open": 8, "expected_impact": "Improve queue comfort", "benefit_value": 20000, "kpi_affected": "CSAT", "review_status": "Approved"},
        {"action_id": "ACT-011", "issue": "Digital signage upgrade for wayfinding", "asset": "Entertainment District", "source": "CX Review", "owner": "Digital Lead", "priority": "Low", "status": "In Progress", "due_date": "2026-02-20", "days_open": 12, "expected_impact": "Reduce guest confusion", "benefit_value": 15000, "kpi_affected": "CSAT", "review_status": "Approved"},
        {"action_id": "ACT-012", "issue": "Launch VIP fast-track entry product", "asset": "Motorsport Venue", "source": "Commercial Strategy", "owner": "Commercial Director", "priority": "Medium", "status": "Assigned", "due_date": "2026-02-25", "days_open": 5, "expected_impact": "New revenue stream", "benefit_value": 70000, "kpi_affected": "Revenue per Guest", "review_status": "Pending"},
        {"action_id": "ACT-013", "issue": "Complaint handling process redesign", "asset": "Aquatic Park", "source": "AI Finding: SLA breaches", "owner": "CX Manager", "priority": "High", "status": "Overdue", "due_date": "2026-01-08", "days_open": 38, "expected_impact": "Improve SLA compliance by 15pp", "benefit_value": 50000, "kpi_affected": "Complaint SLA", "review_status": "Approved"},
        {"action_id": "ACT-014", "issue": "Implement real-time queue monitoring system", "asset": "Aquatic Park", "source": "Technology Review", "owner": "Digital Lead", "priority": "High", "status": "AI Suggested", "due_date": "2026-02-28", "days_open": 3, "expected_impact": "Proactive queue management", "benefit_value": 90000, "kpi_affected": "Queue Time, CSAT", "review_status": "Pending"},
        {"action_id": "ACT-015", "issue": "Staff recognition programme for service excellence", "asset": "Entertainment District", "source": "HR Review", "owner": "Training Manager", "priority": "Low", "status": "Implemented", "due_date": "2025-12-20", "days_open": 40, "expected_impact": "Improve staff engagement", "benefit_value": 10000, "kpi_affected": "Staff Service", "review_status": "Verified"},
        {"action_id": "ACT-016", "issue": "Accessibility audit and improvement plan", "asset": "Sports Arena", "source": "Compliance Review", "owner": "Facilities Manager", "priority": "Medium", "status": "In Progress", "due_date": "2026-02-10", "days_open": 15, "expected_impact": "Meet accessibility standards", "benefit_value": 20000, "kpi_affected": "Accessibility", "review_status": "Approved"},
        {"action_id": "ACT-017", "issue": "Seasonal pricing optimization", "asset": "Motorsport Venue", "source": "Revenue Analysis", "owner": "Commercial Director", "priority": "Medium", "status": "Manager Reviewed", "due_date": "2026-02-15", "days_open": 7, "expected_impact": "Optimize yield by 8%", "benefit_value": 60000, "kpi_affected": "Revenue per Guest", "review_status": "Pending"},
        {"action_id": "ACT-018", "issue": "Deep clean and maintenance blitz", "asset": "Aquatic Park", "source": "Facility Audit", "owner": "Facilities Manager", "priority": "Medium", "status": "Assigned", "due_date": "2026-01-28", "days_open": 16, "expected_impact": "Improve cleanliness scores", "benefit_value": 25000, "kpi_affected": "CSAT", "review_status": "Approved"},
        {"action_id": "ACT-019", "issue": "Mobile app push notifications for queue updates", "asset": "Adventure Park", "source": "Digital Strategy", "owner": "Digital Lead", "priority": "Low", "status": "Assigned", "due_date": "2026-03-01", "days_open": 4, "expected_impact": "Improve guest communication", "benefit_value": 18000, "kpi_affected": "Digital Engagement", "review_status": "Pending"},
        {"action_id": "ACT-020", "issue": "Review and update emergency procedures", "asset": "Motorsport Venue", "source": "Safety Audit", "owner": "Head of Operations", "priority": "High", "status": "Implemented", "due_date": "2025-12-10", "days_open": 50, "expected_impact": "Compliance requirement", "benefit_value": 15000, "kpi_affected": "Operational Compliance", "review_status": "Verified"},
        {"action_id": "ACT-021", "issue": "Guest feedback response time improvement", "asset": "Sports Arena", "source": "CX Review", "owner": "CX Manager", "priority": "Medium", "status": "In Progress", "due_date": "2026-02-05", "days_open": 11, "expected_impact": "Improve FCR by 5pp", "benefit_value": 22000, "kpi_affected": "First Contact Resolution", "review_status": "Approved"},
        {"action_id": "ACT-022", "issue": "Parking flow optimization for peak days", "asset": "Entertainment District", "source": "Operational Review", "owner": "Head of Operations", "priority": "Low", "status": "Manager Reviewed", "due_date": "2026-03-01", "days_open": 3, "expected_impact": "Reduce arrival friction", "benefit_value": 12000, "kpi_affected": "CSAT", "review_status": "Pending"},
    ]
    return pd.DataFrame(actions)


def generate_precomputed_insights() -> dict:
    """Generate precomputed AI-style insights."""
    return {
        "executive_summary": (
            "Aquatic Park requires immediate executive attention. Over the past 12 weeks, "
            "entry queue times have deteriorated from an average of 14 minutes to over 24 minutes, "
            "driving CSAT below 63 and NPS below 20. Ticket scanning failures are compounding "
            "the queue issue, with multiple guest reports of equipment malfunction. "
            "B2C conversion has dropped to 55%, suggesting the poor experience reputation "
            "is affecting pre-visit purchase decisions. Three overdue actions remain unresolved. "
            "Revenue per guest is $12 below target, representing approximately $180,000 monthly "
            "opportunity cost at current volumes."
        ),
        "generated_date": "2026-01-23",
        "model_used": "precomputed",
        "priority_issues": [
            {
                "title": "Critical Queue Deterioration at Aquatic Park",
                "asset": "Aquatic Park",
                "theme": "queue_management",
                "journey_stage": "Entry",
                "severity": "critical",
                "priority": "P1",
                "root_cause_hypothesis": "Combination of failing scanning hardware, insufficient staffing during peak hours, and lack of queue management technology is creating a compounding bottleneck at entry points.",
                "customer_impact": "Guests reporting 20-30 minute waits, children distressed, negative word-of-mouth spreading",
                "commercial_impact": "CSAT down 10 points, NPS down 12 points, estimated $85,000/month revenue at risk from reduced repeat visits",
                "recommended_action": "Emergency deployment of additional entry staff and immediate scanner hardware replacement",
                "suggested_owner": "Head of Operations",
                "evidence_ids": ["FB-01005", "FB-01012", "FB-01024", "FB-01038", "FB-01055"],
                "confidence": "high",
                "limitations": "Root cause is a hypothesis based on pattern analysis. Actual equipment diagnostics required.",
                "description": "Queue times at Aquatic Park have increased by 75% over 12 weeks, now averaging 24+ minutes. Multiple feedback reports cite both queue length and scanning equipment failures as primary frustrations.",
            },
            {
                "title": "Ticket Scanning System Failures",
                "asset": "Aquatic Park",
                "theme": "ticket_scanning",
                "journey_stage": "Entry",
                "severity": "high",
                "priority": "P1",
                "root_cause_hypothesis": "Scanning hardware is outdated and struggling with newer mobile ticket formats. Software may need firmware update or hardware replacement.",
                "customer_impact": "Multiple scan attempts per guest, manual overrides creating further delays, guest frustration compounding queue issues",
                "commercial_impact": "Direct contributor to queue time increase, estimated 40% of queue delay attributable to scanning failures",
                "recommended_action": "Replace scanning hardware at all entry points and implement backup manual verification process",
                "suggested_owner": "Digital Lead",
                "evidence_ids": ["FB-01008", "FB-01019", "FB-01031", "FB-01045"],
                "confidence": "high",
                "limitations": "Equipment failure rate estimated from guest reports, not technical diagnostics.",
                "description": "Guest feedback consistently reports ticket scanning equipment failing, requiring multiple attempts or manual intervention. This is a primary contributor to entry queue times.",
            },
            {
                "title": "Checkout Conversion Drop on Mobile",
                "asset": "Aquatic Park",
                "theme": "digital_experience",
                "journey_stage": "Checkout",
                "severity": "high",
                "priority": "P2",
                "root_cause_hypothesis": "Mobile checkout flow has performance issues causing timeouts and lost baskets. Payment integration may be unreliable under load.",
                "customer_impact": "Guests abandoning purchase, seeking alternative venues, negative reviews about booking process",
                "commercial_impact": "B2C conversion at 55% vs 70% target, estimated $95,000/month in lost bookings",
                "recommended_action": "Rebuild mobile checkout payment flow with focus on performance and reliability",
                "suggested_owner": "Digital Lead",
                "evidence_ids": ["FB-01015", "FB-01028", "FB-01042"],
                "confidence": "medium",
                "limitations": "Conversion drop may also be influenced by reputation effects from poor on-site experience, not solely checkout UX.",
                "description": "Multiple reports of mobile checkout failures including payment timeouts, lost baskets, and error messages. Conversion has dropped 15pp below target.",
            },
            {
                "title": "Staff Responsiveness Declining at Entry",
                "asset": "Aquatic Park",
                "theme": "staff_service",
                "journey_stage": "Entry",
                "severity": "medium",
                "priority": "P2",
                "root_cause_hypothesis": "Staff may be demoralized by persistent queue issues they cannot resolve, or training gaps exist in proactive guest communication during delays.",
                "customer_impact": "Guests feel ignored during frustrating wait, compounding negative experience",
                "commercial_impact": "Contributing to NPS decline and negative reviews",
                "recommended_action": "Targeted training on queue communication and proactive guest engagement during delays",
                "suggested_owner": "Training Manager",
                "evidence_ids": ["FB-01022", "FB-01036", "FB-01050"],
                "confidence": "medium",
                "limitations": "Staff behavior reports are subjective. Staffing levels and morale not directly measured in feedback data.",
                "description": "Guests report staff appearing disengaged during queue periods, with no proactive communication about wait times or issues.",
            },
            {
                "title": "Complaint SLA Compliance Below Target",
                "asset": "Aquatic Park",
                "theme": "queue_management",
                "journey_stage": "Post-visit support",
                "severity": "medium",
                "priority": "P2",
                "root_cause_hypothesis": "Volume of complaints has increased significantly while resolution capacity has remained static, creating SLA breaches.",
                "customer_impact": "Guests waiting longer for complaint resolution, repeat complaints increasing",
                "commercial_impact": "Repeat complaint rate at 18% vs 10% target, each unresolved complaint risks permanent customer loss",
                "recommended_action": "Redesign complaint handling process and increase resolution capacity",
                "suggested_owner": "CX Manager",
                "evidence_ids": ["FB-01033", "FB-01048"],
                "confidence": "medium",
                "limitations": "SLA compliance measured from structured data. Root cause hypothesis requires process audit to confirm.",
                "description": "Complaint SLA compliance has dropped below 70% as complaint volumes have increased without proportional increase in resolution capacity.",
            },
        ],
        "classifications_sample": [
            {"feedback_id": "FB-01005", "theme": "queue_management", "sentiment": "very_negative", "severity": "critical"},
            {"feedback_id": "FB-01008", "theme": "ticket_scanning", "sentiment": "negative", "severity": "high"},
            {"feedback_id": "FB-01012", "theme": "queue_management", "sentiment": "very_negative", "severity": "critical"},
            {"feedback_id": "FB-01015", "theme": "digital_experience", "sentiment": "negative", "severity": "high"},
            {"feedback_id": "FB-01019", "theme": "ticket_scanning", "sentiment": "negative", "severity": "high"},
            {"feedback_id": "FB-01022", "theme": "staff_service", "sentiment": "negative", "severity": "medium"},
            {"feedback_id": "FB-01024", "theme": "queue_management", "sentiment": "very_negative", "severity": "critical"},
            {"feedback_id": "FB-01028", "theme": "digital_experience", "sentiment": "negative", "severity": "high"},
            {"feedback_id": "FB-01031", "theme": "ticket_scanning", "sentiment": "negative", "severity": "high"},
            {"feedback_id": "FB-01033", "theme": "queue_management", "sentiment": "negative", "severity": "medium"},
        ],
    }


def main():
    """Generate all synthetic datasets."""
    os.makedirs(DATA_DIR, exist_ok=True)

    print("Generating daily metrics...")
    metrics_df = generate_daily_metrics()
    metrics_df.to_csv(DATA_DIR / "asset_daily_metrics.csv", index=False)
    print(f"  Created {len(metrics_df)} rows across {metrics_df['asset'].nunique()} assets")

    print("Generating guest feedback...")
    feedback_df = generate_feedback()
    feedback_df.to_csv(DATA_DIR / "guest_feedback.csv", index=False)
    print(f"  Created {len(feedback_df)} feedback records")

    print("Generating actions...")
    actions_df = generate_actions()
    actions_df.to_csv(DATA_DIR / "actions.csv", index=False)
    print(f"  Created {len(actions_df)} actions")

    print("Generating precomputed AI insights...")
    insights = generate_precomputed_insights()
    with open(DATA_DIR / "precomputed_ai_insights.json", "w") as f:
        json.dump(insights, f, indent=2)
    print("  Created precomputed insights")

    print("\nDone. All files written to data/")
    print(f"  Aquatic Park feedback: {len(feedback_df[feedback_df['asset'] == 'Aquatic Park'])} records")
    print(f"  Negative sentiment: {len(feedback_df[feedback_df['sentiment'].isin(['negative', 'very_negative'])])} records")


if __name__ == "__main__":
    main()

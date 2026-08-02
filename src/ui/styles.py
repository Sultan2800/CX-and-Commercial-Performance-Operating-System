"""Premium executive design styles for the CX Operating System."""

NAVY_DARK = "#0a1628"
NAVY_MID = "#111d35"
NAVY_LIGHT = "#1a2742"
WHITE = "#ffffff"
GRAY_50 = "#f8f9fa"
GRAY_100 = "#f1f5f9"
GRAY_200 = "#e2e8f0"
GRAY_400 = "#94a3b8"
GRAY_600 = "#475569"
TEAL = "#0d9488"
TEAL_LIGHT = "#14b8a6"
GREEN = "#10b981"
AMBER = "#f59e0b"
RED = "#ef4444"


def get_custom_css() -> str:
    return f"""
    <style>
        .main .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 1rem;
            max-width: 1400px;
        }}

        .kpi-card {{
            background: {NAVY_MID};
            border: 1px solid {NAVY_LIGHT};
            border-radius: 12px;
            padding: 1.2rem 1.5rem;
            margin-bottom: 0.8rem;
        }}

        .kpi-card .kpi-title {{
            color: {GRAY_400};
            font-size: 0.78rem;
            font-weight: 500;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 0.3rem;
        }}

        .kpi-card .kpi-value {{
            color: {WHITE};
            font-size: 1.8rem;
            font-weight: 700;
            line-height: 1.2;
        }}

        .kpi-card .kpi-target {{
            color: {GRAY_400};
            font-size: 0.75rem;
            margin-top: 0.2rem;
        }}

        .kpi-card .kpi-delta {{
            font-size: 0.8rem;
            font-weight: 600;
            margin-top: 0.2rem;
        }}

        .kpi-delta.positive {{ color: {GREEN}; }}
        .kpi-delta.negative {{ color: {RED}; }}
        .kpi-delta.neutral {{ color: {GRAY_400}; }}

        .status-green {{ color: {GREEN}; }}
        .status-amber {{ color: {AMBER}; }}
        .status-red {{ color: {RED}; }}

        .badge-synthetic {{
            display: inline-block;
            background: {NAVY_LIGHT};
            color: {GRAY_400};
            font-size: 0.7rem;
            padding: 0.2rem 0.6rem;
            border-radius: 4px;
            border: 1px solid {GRAY_600};
            letter-spacing: 0.03em;
        }}

        .insight-card {{
            background: {NAVY_MID};
            border: 1px solid {TEAL};
            border-radius: 12px;
            padding: 1.5rem;
            margin: 1rem 0;
        }}

        .insight-card .insight-title {{
            color: {TEAL_LIGHT};
            font-size: 0.85rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 0.5rem;
        }}

        .insight-card .insight-body {{
            color: {GRAY_100};
            font-size: 0.9rem;
            line-height: 1.6;
        }}

        .section-header {{
            color: {WHITE};
            font-size: 1.2rem;
            font-weight: 600;
            margin-top: 1.5rem;
            margin-bottom: 0.8rem;
            padding-bottom: 0.4rem;
            border-bottom: 1px solid {NAVY_LIGHT};
        }}

        .priority-badge {{
            display: inline-block;
            padding: 0.15rem 0.5rem;
            border-radius: 4px;
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
        }}

        .priority-critical {{ background: {RED}22; color: {RED}; border: 1px solid {RED}44; }}
        .priority-high {{ background: {AMBER}22; color: {AMBER}; border: 1px solid {AMBER}44; }}
        .priority-medium {{ background: {TEAL}22; color: {TEAL_LIGHT}; border: 1px solid {TEAL}44; }}
        .priority-low {{ background: {GRAY_600}22; color: {GRAY_400}; border: 1px solid {GRAY_600}44; }}

        div[data-testid="stSidebar"] {{
            background: {NAVY_MID};
        }}

        div[data-testid="stSidebar"] .stSelectbox label,
        div[data-testid="stSidebar"] .stMultiSelect label {{
            color: {GRAY_200};
            font-size: 0.8rem;
            font-weight: 500;
        }}

        .app-header {{
            margin-bottom: 1rem;
        }}

        .app-header h1 {{
            color: {WHITE};
            font-size: 1.6rem;
            font-weight: 700;
            margin-bottom: 0.2rem;
        }}

        .app-header .subtitle {{
            color: {GRAY_400};
            font-size: 0.85rem;
            font-style: italic;
        }}

        .data-freshness {{
            color: {GRAY_400};
            font-size: 0.72rem;
            text-align: right;
        }}

        .metric-table {{
            width: 100%;
            border-collapse: collapse;
        }}

        .metric-table th {{
            color: {GRAY_400};
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            padding: 0.6rem 0.8rem;
            border-bottom: 1px solid {NAVY_LIGHT};
            text-align: left;
        }}

        .metric-table td {{
            color: {GRAY_100};
            font-size: 0.82rem;
            padding: 0.6rem 0.8rem;
            border-bottom: 1px solid {NAVY_LIGHT}44;
        }}

        .scenario-label {{
            background: {NAVY_LIGHT};
            color: {AMBER};
            font-size: 0.72rem;
            padding: 0.3rem 0.7rem;
            border-radius: 4px;
            border: 1px solid {AMBER}44;
            display: inline-block;
            margin: 0.5rem 0;
        }}
    </style>
    """

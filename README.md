# CX & Commercial Performance Operating System

A production-quality executive operating system connecting customer experience, commercial performance, operational accountability, and AI-powered insight generation.

**From guest feedback to accountable operational action and measurable commercial performance.**

## Core Capabilities

- **Executive Overview** - Portfolio KPIs, asset performance matrix, opportunity scoring, priority issues
- **Asset Deep Dive** - Individual asset analysis with trends, funnels, compliance, and actions
- **Guest Voice & AI** - Feedback analysis, theme identification, sentiment distribution, protected live AI classification
- **Actions & Accountability** - Full action lifecycle from AI suggestion through outcome verification
- **Scenario Lab** - Deterministic commercial scenario simulator with documented assumptions
- **Methodology & Governance** - Transparent documentation of all formulas, boundaries, and limitations

## Architecture

```
app.py                          # Streamlit entrypoint
src/
    config.py                   # Configuration, targets, weights
    models.py                   # Pydantic data models
    data_loader.py              # Cached data loading with validation
    metrics.py                  # KPI calculations
    opportunity_score.py        # Transparent 0-100 scoring
    scenario_engine.py          # Deterministic scenario simulation
    ai_service.py               # OpenAI integration with safeguards
    ai_prompts.py               # AI prompt templates
    ai_validation.py            # Post-AI validation and aggregation
    ui/
        styles.py               # Executive design system
        layout.py               # Layout helpers
        components.py           # Reusable UI components
        charts.py               # Plotly chart library
    pages/
        executive_overview.py   # Portfolio dashboard
        asset_deep_dive.py      # Asset analysis
        guest_voice.py          # Feedback and AI analysis
        action_center.py        # Action management
        scenario_lab.py         # Scenario modelling
        methodology.py          # Documentation and governance
data/
    asset_daily_metrics.csv     # 12 weeks x 5 assets
    guest_feedback.csv          # 1200+ feedback records
    actions.csv                 # 22 operational actions
    precomputed_ai_insights.json # Pre-generated AI findings
scripts/
    generate_synthetic_data.py  # Deterministic data generation (seed=42)
tests/                          # Pytest suite (45 tests)
```

## Local Setup

### Prerequisites

- Python 3.12+
- pip

### Windows PowerShell

```powershell
# Clone repository
git clone https://github.com/Sultan2800/CX-and-Commercial-Performance-Operating-System.git
cd CX-and-Commercial-Performance-Operating-System

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Generate synthetic data (already committed, but reproducible)
python scripts/generate_synthetic_data.py

# Run the application
streamlit run app.py
```

### Run Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
ruff check .
```

## Streamlit Community Cloud Deployment

### Settings

- **Repository:** Sultan2800/CX-and-Commercial-Performance-Operating-System
- **Branch:** main
- **Main file path:** app.py

### Required Secrets

Configure in Streamlit Community Cloud > App Settings > Secrets:

```toml
OPENAI_API_KEY = "replace-with-your-real-key"
OPENAI_MODEL = "gpt-5.6-luna"
ENABLE_LIVE_AI = true
AI_ACCESS_CODE = "replace-with-a-strong-private-code"
```

Secrets must be configured inside Streamlit Community Cloud settings. They must never be committed to the repository.

## AI Security and Cost Controls

The application implements comprehensive protections for public deployment:

1. **Fully functional without OpenAI** - All dashboards work using precomputed synthetic insights
2. **Live AI disabled by default** - Requires explicit `ENABLE_LIVE_AI = true`
3. **Access code gate** - Password-protected with `AI_ACCESS_CODE`
4. **Session rate limiting** - Maximum 3 live AI runs per session
5. **Record limits** - Maximum 50 records per analysis
6. **Text truncation** - Feedback text truncated to 500 characters
7. **Explicit invocation** - Requires button press; never auto-triggers
8. **Result caching** - Prevents accidental duplicate API calls
9. **Prompt injection defense** - System instruction explicitly treats feedback as untrusted data
10. **Structured output** - Pydantic validation of all AI responses
11. **Evidence validation** - Unknown feedback IDs rejected post-analysis
12. **Conservative token limits** - Output capped at 4000 tokens
13. **No tools/search** - AI cannot browse, search, or access external resources

## Synthetic Data

All data in this application is **synthetic operational data** generated with a fixed random seed (42) for reproducibility. No real people, companies, venues, or customer information is represented.

The data contains a deliberate executive storyline: Aquatic Park is the highest-priority asset with deteriorating queue times, scanning failures, declining CSAT/NPS, and weak commercial performance.

## Known Limitations

- Synthetic data only - not connected to real operational systems
- Scenario engine uses linear sensitivity assumptions without interaction effects
- AI classifications require manual validation before operational use
- Actions are session-scoped (no persistent database)
- Opportunity Score weights are illustrative defaults
- Single-model AI analysis (no ensemble or multi-model verification)

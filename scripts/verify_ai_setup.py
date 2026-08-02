"""Verify the live AI configuration without going through the UI.

Run this after putting a real key in `.streamlit/secrets.toml`:

    python scripts/verify_ai_setup.py

It checks configuration, authenticates against the API, then runs one small
real analysis through the same code path the app uses. The API key is never
printed. Stage 3 costs a fraction of a cent on gpt-4o-mini.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import (  # noqa: E402
    get_ai_access_code,
    get_enable_live_ai,
    get_openai_api_key,
    get_openai_model,
)

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"

SAMPLE_RECORDS = [
    {
        "id": "FB-TEST-1",
        "text": "Waited over forty minutes at the entry gate and the ticket "
                "scanner failed twice. Staff were apologetic but overwhelmed.",
    },
    {
        "id": "FB-TEST-2",
        "text": "The new water slide was excellent and the queue moved quickly. "
                "Food prices felt high for the portion size.",
    },
]


def stage_1_config() -> bool:
    print("\n--- Stage 1: configuration ---")
    ok = True

    key = get_openai_api_key()
    if not key:
        print(f"{FAIL} OPENAI_API_KEY not found.")
        print("      Add it to .streamlit/secrets.toml")
        return False
    if key.strip() in ("", "PASTE-YOUR-KEY-HERE", "sk-replace-with-your-real-key"):
        print(f"{FAIL} OPENAI_API_KEY is still the placeholder.")
        print("      Open .streamlit/secrets.toml and paste your real key.")
        return False
    if not key.startswith("sk-"):
        print(f"{WARN} Key does not start with 'sk-'. Check you copied all of it.")
    print(f"{PASS} API key found (length {len(key)}, starts '{key[:3]}').")

    model = get_openai_model()
    print(f"{PASS} Model: {model}")

    if not get_enable_live_ai():
        print(f"{FAIL} ENABLE_LIVE_AI is not true. The app will not call the API.")
        print("      Set: ENABLE_LIVE_AI = true    (no quotes, lowercase)")
        ok = False
    else:
        print(f"{PASS} ENABLE_LIVE_AI is true.")

    if get_ai_access_code():
        print(f"{PASS} AI_ACCESS_CODE is set (a gate will be shown).")
    else:
        print(f"{WARN} AI_ACCESS_CODE is not set - fine locally, but on a public")
        print("      deployment any visitor could spend your API credit.")

    return ok


def stage_2_auth() -> bool:
    print("\n--- Stage 2: authentication ---")
    try:
        from openai import OpenAI
    except ImportError:
        print(f"{FAIL} openai package not installed. Run: pip install -r requirements.txt")
        return False

    try:
        client = OpenAI(api_key=get_openai_api_key(), timeout=30.0)
        models = {m.id for m in client.models.list()}
    except Exception as exc:
        print(f"{FAIL} Could not authenticate: {type(exc).__name__}")
        print(f"      {str(exc)[:300]}")
        print("      A 401 means the key is wrong or revoked.")
        return False

    print(f"{PASS} Authenticated. {len(models)} models available to this key.")

    configured = get_openai_model()
    if configured in models:
        print(f"{PASS} Configured model '{configured}' is available.")
    else:
        print(f"{FAIL} Configured model '{configured}' is NOT available to this key.")
        suggestions = sorted(m for m in models if m.startswith("gpt-4o"))[:5]
        if suggestions:
            print(f"      Try one of: {', '.join(suggestions)}")
        return False
    return True


def stage_3_analysis() -> bool:
    print("\n--- Stage 3: real analysis through the app's code path ---")
    from src.ai_service import AIServiceError, analyze_feedback

    try:
        response = analyze_feedback(SAMPLE_RECORDS, model=get_openai_model())
    except AIServiceError as exc:
        print(f"{FAIL} {type(exc).__name__}: {exc}")
        return False
    except Exception as exc:
        print(f"{FAIL} Unexpected {type(exc).__name__}: {str(exc)[:300]}")
        return False

    n_class = len(response.classifications)
    n_find = len(response.findings)
    print(f"{PASS} Call succeeded: {n_class} classifications, {n_find} findings.")

    if n_class == 0:
        print(f"{WARN} No classifications survived validation. Check the model output schema.")
        return False

    # ai_service.Classification uses plain str fields (not enums) and names
    # the priority field `urgency`.
    for c in response.classifications:
        print(f"      {c.feedback_id}: theme={c.theme}, sentiment={c.sentiment}, "
              f"urgency={c.urgency}")
        print(f"        summary: {c.summary}")
    for f in response.findings:
        print(f"      finding [{f.priority}] {f.title}")
        print(f"        {f.description}")
        print(f"        evidence: {', '.join(f.evidence_ids) or 'none'}")

    return True


def main() -> int:
    print("=" * 62)
    print("Live AI setup verification")
    print("=" * 62)

    if not stage_1_config():
        print("\nRESULT: configuration incomplete. Fix the above and re-run.")
        return 1
    if not stage_2_auth():
        print("\nRESULT: the key could not be used. Nothing was charged.")
        return 1
    if not stage_3_analysis():
        print("\nRESULT: authenticated, but the analysis call did not succeed.")
        return 1

    print("\n" + "=" * 62)
    print("RESULT: live AI is working. Open Guest Voice & AI in the app.")
    print("=" * 62)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

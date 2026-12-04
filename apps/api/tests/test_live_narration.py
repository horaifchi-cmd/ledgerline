"""One real, billed model call. Skipped unless AI_API_KEY is set.

    ENV_FILE=.env python -m pytest -q tests/test_live_narration.py
"""

from __future__ import annotations

from dataclasses import replace
import os

import pytest

from app.config import load_settings
from app.narration import generate_narrative
from app.tools.measure_narration import demo_report

pytestmark = pytest.mark.skipif(
    len(os.environ.get("AI_API_KEY", "").strip()) < 20, reason="AI_API_KEY is not set"
)


def test_live_model_narrates_a_demo_analysis_and_passes_the_validator() -> None:
    live = replace(load_settings(), ai_provider=os.environ.get("LIVE_AI_PROVIDER", "anthropic"))
    assert live.ai_configured, "set AI_MODEL as well as AI_API_KEY"
    result = generate_narrative(demo_report("AAPL", "deep"), settings=live)
    assert result.status == "ok", result.narrative
